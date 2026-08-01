import socket

import pytest

from app import privacy


@pytest.fixture(autouse=True)
def fresh_stats():
    privacy.reset_stats()
    yield
    privacy.reset_stats()


@pytest.mark.parametrize(
    "host",
    ["127.0.0.1", "localhost", "::1", "192.168.1.10", "10.0.0.5", "172.17.0.2", "ollama", "169.254.1.1"],
)
def test_addresses_inside_the_machine_or_network_are_local(host):
    assert privacy.is_local_address(host) is True


@pytest.mark.parametrize("host", ["8.8.8.8", "api.openai.com", "1.1.1.1", "2606:4700::1111"])
def test_everything_else_is_external(host):
    assert privacy.is_local_address(host) is False


def test_local_connections_do_not_raise_the_external_counter():
    privacy.install_network_monitor()
    connection = socket.socket()
    connection.settimeout(0.2)
    try:
        connection.connect_ex(("127.0.0.1", 9))
    finally:
        connection.close()

    stats = privacy.get_stats()
    assert stats.external_requests == 0
    assert stats.local_requests >= 1


def test_external_hosts_are_recorded_once():
    privacy._record("api.example.com")
    privacy._record("api.example.com")

    stats = privacy.get_stats()
    assert stats.external_requests == 2
    assert stats.external_hosts == ["api.example.com"]


def test_installing_the_monitor_twice_keeps_one_layer_of_patching():
    privacy.install_network_monitor()
    patched = socket.socket.connect
    privacy.install_network_monitor()

    assert socket.socket.connect is patched
