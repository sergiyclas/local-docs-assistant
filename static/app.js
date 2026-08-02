const conversation = document.getElementById("conversation");
const emptyState = document.getElementById("empty-state");
const form = document.getElementById("chat-form");
const promptInput = document.getElementById("prompt");
const sendButton = document.getElementById("send");
const modelSelect = document.getElementById("model");
const fileInput = document.getElementById("file");
const dropzone = document.getElementById("dropzone");
const uploadStatus = document.getElementById("upload-status");
const documentList = document.getElementById("documents");
const deleteAllButton = document.getElementById("delete-all");
const privacyBar = document.querySelector(".privacy-bar");
const externalCount = document.getElementById("external-count");
const localCount = document.getElementById("local-count");
const privacyNote = document.getElementById("privacy-note");

function hideEmptyState() {
  if (emptyState) emptyState.remove();
}

function addMessage(role, text) {
  hideEmptyState();
  const msg = document.createElement("div");
  msg.className = `msg ${role}`;

  const bubble = document.createElement("div");
  bubble.className = "bubble";
  bubble.textContent = text;
  msg.appendChild(bubble);

  conversation.appendChild(msg);
  conversation.scrollTop = conversation.scrollHeight;
  return msg;
}

function addSources(msg, sources, meta) {
  if (meta) {
    const line = document.createElement("div");
    line.className = "answer-meta";
    line.textContent = meta;
    msg.appendChild(line);
  }
  if (!sources || sources.length === 0) return;

  const wrapper = document.createElement("div");
  wrapper.className = "sources";

  const label = document.createElement("div");
  label.className = "sources-label";
  label.textContent = `Sources (${sources.length})`;
  wrapper.appendChild(label);

  const list = document.createElement("div");
  list.className = "source-list";

  for (const source of sources) {
    const item = document.createElement("div");
    item.className = "source";

    const name = document.createElement("div");
    name.className = "source-name";
    name.textContent = source.page ? `${source.filename} · p. ${source.page}` : source.filename;

    const snippet = document.createElement("div");
    snippet.className = "source-snippet";
    snippet.textContent = source.snippet;

    item.append(name, snippet);
    list.appendChild(item);
  }

  wrapper.appendChild(list);
  msg.appendChild(wrapper);
  conversation.scrollTop = conversation.scrollHeight;
}

function showTyping() {
  hideEmptyState();
  const msg = document.createElement("div");
  msg.className = "msg bot";
  msg.innerHTML = '<div class="bubble typing"><span></span><span></span><span></span></div>';
  conversation.appendChild(msg);
  conversation.scrollTop = conversation.scrollHeight;
  return msg;
}

function showError(text) {
  const error = document.createElement("div");
  error.className = "error";
  error.textContent = text;
  conversation.appendChild(error);
  conversation.scrollTop = conversation.scrollHeight;
}

async function detail(response) {
  try {
    const data = await response.json();
    return data.detail || `Request failed with status ${response.status}`;
  } catch {
    return `Request failed with status ${response.status}`;
  }
}

/** Split a raw SSE stream into {event, data} objects as the bytes arrive. */
async function* readEvents(response) {
  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });

    let boundary;
    while ((boundary = buffer.indexOf("\n\n")) !== -1) {
      const block = buffer.slice(0, boundary);
      buffer = buffer.slice(boundary + 2);

      const event = { name: "message", data: "" };
      for (const line of block.split("\n")) {
        if (line.startsWith("event: ")) event.name = line.slice(7);
        else if (line.startsWith("data: ")) event.data += line.slice(6);
      }
      if (event.data) yield { name: event.name, data: JSON.parse(event.data) };
    }
  }
}

async function ask(question) {
  addMessage("user", question);
  const typing = showTyping();
  sendButton.disabled = true;

  let msg = null;
  let bubble = null;

  try {
    const response = await fetch("/api/ask/stream", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ question, model: modelSelect.value || null }),
    });
    if (!response.ok) throw new Error(await detail(response));

    for await (const event of readEvents(response)) {
      if (event.name === "error") throw new Error(event.data.detail);

      if (event.name === "token") {
        if (!msg) {
          typing.remove();
          msg = addMessage("bot", "");
          bubble = msg.querySelector(".bubble");
        }
        bubble.textContent += event.data.text;
        conversation.scrollTop = conversation.scrollHeight;
      }

      if (event.name === "done" && msg) {
        addSources(msg, event.data.sources, `${event.data.model} · ${(event.data.elapsed_ms / 1000).toFixed(1)} s`);
      }
    }
  } catch (err) {
    showError(err.message);
  } finally {
    if (!msg) typing.remove();
    sendButton.disabled = false;
    promptInput.focus();
    refreshPrivacy();
  }
}

async function loadModels() {
  try {
    const response = await fetch("/api/models");
    if (!response.ok) throw new Error(await detail(response));

    const data = await response.json();
    modelSelect.innerHTML = "";
    for (const name of data.models) {
      const option = document.createElement("option");
      option.value = name;
      option.textContent = name;
      option.selected = name === data.default;
      modelSelect.appendChild(option);
    }
  } catch {
    modelSelect.innerHTML = '<option value="">Ollama unreachable</option>';
  }
}

async function loadDocuments() {
  const response = await fetch("/api/documents");
  if (!response.ok) return;

  const documents = await response.json();
  documentList.innerHTML = "";

  if (documents.length === 0) {
    const empty = document.createElement("li");
    empty.className = "library-empty";
    empty.textContent = "No documents indexed yet.";
    documentList.appendChild(empty);
    return;
  }

  for (const document_ of documents) {
    const item = document.createElement("li");
    item.className = "document";

    const details = document.createElement("div");
    details.className = "document-details";

    const name = document.createElement("div");
    name.className = "document-name";
    name.textContent = document_.filename;

    const meta = document.createElement("div");
    meta.className = "document-meta";
    const pages = document_.pages ? ` · ${document_.pages} pages` : "";
    meta.textContent = `${document_.chunks} chunks${pages}`;

    const remove = document.createElement("button");
    remove.className = "document-delete";
    remove.title = `Remove ${document_.filename}`;
    remove.textContent = "×";
    remove.addEventListener("click", () => removeDocument(document_.filename));

    details.append(name, meta);
    item.append(details, remove);
    documentList.appendChild(item);
  }
}

async function removeDocument(filename) {
  const response = await fetch(`/api/documents/${encodeURIComponent(filename)}`, { method: "DELETE" });
  if (!response.ok) {
    setUploadStatus(await detail(response), true);
    return;
  }
  setUploadStatus(`${filename} removed`);
  await loadDocuments();
  refreshPrivacy();
}

function setUploadStatus(text, isError = false) {
  uploadStatus.textContent = text;
  uploadStatus.classList.toggle("error", isError);
  uploadStatus.hidden = !text;
}

async function upload(file) {
  if (!file) return;
  setUploadStatus(`Indexing ${file.name}…`);

  const body = new FormData();
  body.append("file", file);

  try {
    const response = await fetch("/api/documents", { method: "POST", body });
    if (!response.ok) throw new Error(await detail(response));

    const data = await response.json();
    setUploadStatus(
      data.already_indexed
        ? `${data.filename} is already indexed`
        : `${data.filename}: ${data.chunks} chunks indexed`
    );
    await loadDocuments();
  } catch (err) {
    setUploadStatus(err.message, true);
  } finally {
    fileInput.value = "";
    refreshPrivacy();
  }
}

async function refreshPrivacy() {
  const response = await fetch("/api/privacy");
  if (!response.ok) return;

  const data = await response.json();
  externalCount.textContent = data.external_requests;
  localCount.textContent = data.local_requests;
  privacyBar.classList.toggle("leaking", data.external_requests > 0);
  privacyNote.textContent = data.external_hosts.length
    ? `contacted: ${data.external_hosts.join(", ")}`
    : "every outbound socket of this process is counted";
}

form.addEventListener("submit", (event) => {
  event.preventDefault();
  const question = promptInput.value.trim();
  if (!question) return;
  promptInput.value = "";
  ask(question);
});

document.addEventListener("click", (event) => {
  if (event.target.classList.contains("chip")) ask(event.target.textContent);
});

fileInput.addEventListener("change", () => upload(fileInput.files[0]));

for (const type of ["dragenter", "dragover"]) {
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.add("dragging");
  });
}
for (const type of ["dragleave", "drop"]) {
  dropzone.addEventListener(type, (event) => {
    event.preventDefault();
    dropzone.classList.remove("dragging");
  });
}
dropzone.addEventListener("drop", (event) => upload(event.dataTransfer.files[0]));

deleteAllButton.addEventListener("click", async () => {
  await fetch("/api/documents", { method: "DELETE" });
  await loadDocuments();
  refreshPrivacy();
});

loadModels();
loadDocuments();
refreshPrivacy();
setInterval(refreshPrivacy, 5000);
