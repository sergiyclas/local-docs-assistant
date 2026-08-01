"""Process-wide network monitor.

Every outbound socket connection made by this process – by our own code or by any
third-party library – passes through the patched ``socket.socket.connect``. Addresses that
stay inside the machine or the local network are counted as local, everything else is an
external request. The UI shows that number, so "nothing leaves your machine" is a
measurement instead of a promise.
"""

import ipaddress
import socket
import threading
from dataclasses import dataclass, field

_LOCAL_HOSTNAMES = {"localhost", "ollama", "host.docker.internal"}


@dataclass
class NetworkStats:
    local_requests: int = 0
    external_requests: int = 0
    external_hosts: list[str] = field(default_factory=list)


_stats = NetworkStats()
_lock = threading.Lock()
_installed = False


def is_local_address(host: str) -> bool:
    if host in _LOCAL_HOSTNAMES:
        return True
    try:
        address = ipaddress.ip_address(host)
    except ValueError:
        return False
    return address.is_loopback or address.is_private or address.is_link_local


def _record(host: str) -> None:
    with _lock:
        if is_local_address(host):
            _stats.local_requests += 1
            return
        _stats.external_requests += 1
        if host not in _stats.external_hosts:
            _stats.external_hosts.append(host)


def _host_of(address: object) -> str | None:
    if isinstance(address, tuple) and address and isinstance(address[0], str):
        return address[0]
    return None


def install_network_monitor() -> None:
    """Patch the socket layer once, at import time of the application."""
    global _installed
    if _installed:
        return

    original_connect = socket.socket.connect
    original_connect_ex = socket.socket.connect_ex

    def connect(self, address):  # noqa: ANN001, ANN202
        host = _host_of(address)
        if host:
            _record(host)
        return original_connect(self, address)

    def connect_ex(self, address):  # noqa: ANN001, ANN202
        host = _host_of(address)
        if host:
            _record(host)
        return original_connect_ex(self, address)

    socket.socket.connect = connect
    socket.socket.connect_ex = connect_ex
    _installed = True


def get_stats() -> NetworkStats:
    with _lock:
        return NetworkStats(
            local_requests=_stats.local_requests,
            external_requests=_stats.external_requests,
            external_hosts=list(_stats.external_hosts),
        )


def reset_stats() -> None:
    with _lock:
        _stats.local_requests = 0
        _stats.external_requests = 0
        _stats.external_hosts.clear()
