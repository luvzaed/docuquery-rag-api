"use strict";
const $ = (id) => document.getElementById(id);
const el = (tag, cls, text) => {
  const node = document.createElement(tag);
  if (cls) node.className = cls;
  if (text !== undefined) node.textContent = text;
  return node;
};
function icon(name) {
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("class", "icon");
  svg.setAttribute("aria-hidden", "true");
  const use = document.createElementNS(svg.namespaceURI, "use");
  use.setAttribute("href", "#i-" + name);
  svg.append(use);
  return svg;
}

let apiKey = "";
let chats = [];
let activeChat = null;
let view = "chat";
let generation = null;
let upload = null;
let pendingAction = null;
let keyCheck = null;
let libraryLoad = null;
let libraryOffset = 0;
const pageSize = 25;
const mobile = matchMedia("(max-width:720px)");

function announce(message) { $("announce").textContent = message; }
function notice(message, error = false) {
  $("upload-info").textContent = message;
  $("upload-info").classList.toggle("error", error);
  $("upload-info").hidden = !message;
  if (message && view === "library") $("library-status").textContent = message;
}
function menu(open) {
  const showing = open && mobile.matches;
  $("rail").classList.toggle("open", showing);
  $("scrim").hidden = !showing;
  $("menu").setAttribute("aria-expanded", String(showing));
  $("main").inert = showing;
  if (showing) $("close-menu").focus();
  else if (mobile.matches && $("rail").contains(document.activeElement)) $("menu").focus();
}
$("menu").onclick = () => menu(true);
$("close-menu").onclick = $("scrim").onclick = () => menu(false);
mobile.addEventListener("change", () => menu(false));
document.addEventListener("keydown", (e) => {
  if (!$("rail").classList.contains("open")) return;
  if (e.key === "Escape") menu(false);
  if (e.key === "Tab") {
    const items = [...$("rail").querySelectorAll("a[href],button:not(:disabled)")].filter(n => n.offsetWidth);
    if (e.shiftKey && document.activeElement === items[0]) { e.preventDefault(); items.at(-1).focus(); }
    if (!e.shiftKey && document.activeElement === items.at(-1)) { e.preventDefault(); items[0].focus(); }
  }
});

function showView(next) {
  view = next;
  menu(false);
  $("chat-view").hidden = next !== "chat";
  $("library-view").hidden = next !== "library";
  $("view-name").textContent = next === "chat" ? "Document chat" : "Source library";
  for (const name of ["chat", "library"]) {
    const nav = $("nav-" + name);
    nav.classList.toggle("active", next === name);
    if (next === name) nav.setAttribute("aria-current", "page"); else nav.removeAttribute("aria-current");
  }
  if (next === "library") loadLibrary(true);
  else drawChat();
}
$("nav-chat").onclick = () => showView("chat");
$("nav-library").onclick = () => showView("library");

function keyDialog(action = null) {
  if (typeof action === "function" && apiKey) { action(); return; }
  pendingAction = action;
  const connected = Boolean(apiKey);
  $("dialog-title").textContent = connected ? "Workspace connection" : "Connect to DocuQuery";
  $("dialog-copy").textContent = connected ? "Disconnecting clears the key and chat history from this tab. Your indexed documents stay in the source library." : "Enter the API key from your project’s .env file. It stays in this tab until you reload or disconnect.";
  $("key-fields").hidden = connected;
  $("key").value = "";
  $("key-error").textContent = "";
  $("key-submit").textContent = connected ? "Disconnect" : "Connect";
  $("key-submit").disabled = false;
  $("access").showModal();
  (connected ? $("key-submit") : $("key")).focus();
}
function setKey(key) {
  apiKey = key;
  $("connection").classList.toggle("connected", !!key);
  $("connection").replaceChildren(icon(key ? "lock" : "key"), el("span", "", key ? "Connected" : "Connect"));
}
function disconnect() {
  generation?.abort(); upload?.abort(); libraryLoad?.abort();
  generation = upload = libraryLoad = null;
  setKey(""); chats = []; activeChat = null;
  $("library-list").replaceChildren(); $("question").value = "";
  notice(""); drawHistory(); showView("chat"); controls();
}
$("connection").onclick = () => keyDialog();
$("access").querySelector("[data-close]").onclick = () => $("access").close();
$("access").addEventListener("close", () => {
  keyCheck?.abort(); keyCheck = null; pendingAction = null; $("key").value = "";
});
async function requireOK(response) {
  if (response.ok) return;
  let detail;
  try { detail = (await response.json()).detail; } catch { /* Non-JSON upstream error. */ }
  let message = typeof detail === "string" ? detail : Array.isArray(detail) ? detail.map(x => x.msg).join(" ") : "Request failed (" + response.status + ").";
  if (response.status === 401) message = "The API key was rejected. Check API_KEY in your local .env and reconnect.";
  const error = new Error(message); error.status = response.status; throw error;
}
function readable(err) { return err instanceof TypeError ? "Could not reach DocuQuery. Check that the API is running and try again." : err.message; }
function api(path, options = {}, key = apiKey) {
  return fetch(path, {...options, cache:"no-store", headers:{"X-API-Key":key, ...options.headers}});
}
$("key-form").onsubmit = async (event) => {
  event.preventDefault();
  if (apiKey) { $("access").close(); disconnect(); return; }
  const key = $("key").value.trim();
  if (!key) { $("key-error").textContent = "Enter your API key."; return; }
  const check = keyCheck = new AbortController();
  $("key-submit").disabled = true; $("key-submit").textContent = "Connecting…";
  try {
    const response = await api("/documents/?limit=1", {signal:check.signal}, key);
    await requireOK(response);
    if (check.signal.aborted || !$("access").open) return;
    setKey(key);
    const follow = pendingAction;
    $("access").close();
    announce("Workspace connected.");
    if (follow) follow(); else if (view === "library") loadLibrary(true);
  } catch (err) {
    if (!check.signal.aborted) $("key-error").textContent = readable(err);
  } finally {
    if (keyCheck === check) {
      keyCheck = null; $("key-submit").disabled = false; $("key-submit").textContent = "Connect";
    }
  }
};

function excerpt(chunk) {
  const box = el("details", "excerpt");
  const summary = el("summary", "", chunk.title + " · Chunk " + chunk.id);
  box.append(summary, el("p", "", chunk.content)); return box;
}
async function loadLibrary(reset) {
  if (reset) {
    libraryLoad?.abort(); libraryLoad = null; libraryOffset = 0;
    $("library-list").replaceChildren(); $("more").hidden = true;
    $("more").textContent = "Load more";
  }
  if (!apiKey) { $("library-status").textContent = "Connect to browse your indexed documents."; return; }
  const load = libraryLoad = new AbortController();
  $("more").disabled = true; $("library-status").textContent = "Loading excerpts…";
  try {
    const r = await api("/documents/?limit=" + pageSize + "&offset=" + libraryOffset, {signal:load.signal});
    await requireOK(r);
    const rows = await r.json();
    if (load.signal.aborted) return;
    $("library-list").append(...rows.map(excerpt)); libraryOffset += rows.length;
    $("more").hidden = rows.length < pageSize;
    $("library-status").textContent = libraryOffset ? libraryOffset + (libraryOffset === 1 ? " excerpt shown" : " excerpts shown") : "Your library is empty. Upload a PDF, text, or Markdown file to get started.";
  } catch (err) {
    if (!load.signal.aborted) { $("library-status").textContent = readable(err); $("more").textContent = "Try again"; $("more").hidden = false; }
  } finally { if (libraryLoad === load) { libraryLoad = null; $("more").disabled = false; } }
}
$("more").onclick = () => { $("more").textContent = "Load more"; loadLibrary(false); };

function controls() {
  const busy = Boolean(generation);
  $("send").replaceChildren(icon(busy ? "stop" : "up"));
  $("send").setAttribute("aria-label", busy ? "Stop answer" : "Send question");
  $("send").title = busy ? "Stop answer" : "Send question";
  $("send").disabled = !busy && ($("question").value.trim().length < 2 || Boolean(upload));
  $("new-chat").disabled = busy;
  for (const b of document.querySelectorAll("[data-upload]")) b.disabled = !!upload || busy;
  for (const b of $("history").querySelectorAll("button")) b.disabled = busy;
}
function drawHistory() {
  $("history").replaceChildren(); $("history-empty").hidden = chats.length > 0;
  for (const chat of chats) {
    const b = el("button", "history-row" + (chat === activeChat ? " selected" : ""), chat.turns[0].question);
    b.title = chat.turns[0].question; b.disabled = !!generation;
    b.onclick = () => { activeChat = chat; $("question").value = ""; showView("chat"); drawHistory(); controls(); };
    $("history").append(b);
  }
}
function makeTurn(turn) {
  const item = el("article", "turn");
  item.append(el("p", "user-text", turn.question), el("div", "answer-label", "DocuQuery"));
  const body = el("div", "answer"); const status = el("p", "turn-status");
  const refs = el("div", "sources");
  item.append(body, status, refs); turn.dom = {body,status,refs}; updateTurn(turn); return item;
}
function updateTurn(turn) {
  const {body,status,refs} = turn.dom;
  body.textContent = turn.text || (turn.pending ? "Searching your documents…" : "");
  body.classList.toggle("pending", !turn.text && turn.pending);
  status.textContent = turn.status || ""; status.hidden = !turn.status;
  status.classList.toggle("error", !!turn.error);
  if (!turn.pending && !refs.hasChildNodes()) {
    const cited = turn.citations || [];
    const citedIds = new Set(cited.map(c => c.id));
    const others = (turn.chunks || []).filter(c => !citedIds.has(c.id));
    for (const [name, group] of [["Cited sources",cited],["Retrieved excerpts",others]]) {
      if (!group.length) continue;
      const d = el("details"); d.append(el("summary","",name + " (" + group.length + ")"), ...group.map(excerpt)); refs.append(d);
    }
  }
}
function bottom() { $("chat-scroll").scrollTop = $("chat-scroll").scrollHeight; }
function drawChat() {
  const turns = activeChat?.turns || [];
  $("welcome").hidden = turns.length > 0; $("thread").hidden = !turns.length;
  $("thread").replaceChildren(...turns.map(makeTurn)); bottom();
}
$("new-chat").onclick = () => {
  activeChat = null; $("question").value = ""; notice(""); showView("chat"); drawHistory(); controls(); $("question").focus();
};
for (const b of document.querySelectorAll("[data-prompt]")) {
  b.onclick = () => {
    const q = $("question");
    q.value = b.lastElementChild.textContent;
    q.focus();
    q.setSelectionRange(q.value.length, q.value.length);
    controls();
  };
}
for (const b of document.querySelectorAll("[data-upload]")) b.onclick = () => $("file-input").click();
$("file-input").onchange = () => {
  const file = $("file-input").files[0]; $("file-input").value = "";
  if (!file) return;
  if (!/\.(pdf|txt|md)$/i.test(file.name) || !file.size || file.size > 10 * 1024 * 1024) {
    notice("Choose a nonempty PDF, TXT, or Markdown file up to 10 MiB.", true); return;
  }
  keyDialog(() => ingest(file));
};
async function ingest(file) {
  const job = upload = new AbortController(); controls();
  notice("Indexing " + file.name + "…");
  try {
    const data = new FormData(); data.append("file",file);
    const r = await api("/documents/upload",{method:"POST",body:data,signal:job.signal});
    await requireOK(r); const result = await r.json();
    if (job.signal.aborted) return;
    notice(result.filename + " indexed · " + result.chunks_stored + (result.chunks_stored === 1 ? " excerpt" : " excerpts"));
    if (view === "library") await loadLibrary(true);
  } catch (err) { if (!job.signal.aborted) notice(readable(err), true); }
  finally { if (upload === job) { upload = null; controls(); } }
}

async function readEvents(response, onEvent) {
  if (!response.body || !response.headers.get("content-type")?.includes("text/event-stream")) throw Error("Unexpected response from the chat service.");
  const reader = response.body.getReader(); const decoder = new TextDecoder();
  let buffer = "";
  try {
    while (true) {
      const {value,done} = await reader.read();
      buffer += decoder.decode(value, {stream:!done});
      let boundary;
      while ((boundary = /\r?\n\r?\n/.exec(buffer))) {
        const frame = buffer.slice(0,boundary.index);
        buffer = buffer.slice(boundary.index + boundary[0].length);
        const lines = frame.split(/\r?\n/);
        const event = lines.find(l => l.startsWith("event:"))?.slice(6).trim();
        const data = lines.filter(l => l.startsWith("data:")).map(l => l.slice(5).trimStart()).join("\n");
        if (event && data) onEvent(event, JSON.parse(data));
        if (event === "done") return;
      }
      if (done) throw Error("The connection closed before the answer finished. Please try again.");
    }
  } finally { reader.releaseLock(); }
}
async function ask(question) {
  const job = generation = new AbortController();
  if (!activeChat) { activeChat = {turns:[]}; chats.unshift(activeChat); }
  const turn = {question,text:"",pending:true};
  activeChat.turns.push(turn); $("question").value = ""; notice(""); drawChat(); drawHistory(); controls();
  let failure = "";
  try {
    const r = await api("/rag/stream",{method:"POST", headers:{"Content-Type":"application/json"},body:JSON.stringify({query:question,limit:3}),signal:job.signal});
    await requireOK(r);
    await readEvents(r,(type,data) => {
      const scroll = $("chat-scroll");
      const following = scroll.scrollHeight - scroll.scrollTop - scroll.clientHeight < 85;
      if (type === "sources") turn.chunks = data.chunks;
      if (type === "token") { turn.text += data.text; updateTurn(turn); }
      if (type === "citations") turn.citations = data.citations;
      if (type === "error") failure = data.message || "Generation failed.";
      if (type === "done" && (!data.ok || failure)) throw Error(failure || "Generation failed.");
      if (following) bottom();
    });
    if (!turn.text.trim()) throw Error("The model returned an empty answer. Try rephrasing your question.");
  } catch (err) {
    turn.status = job.signal.aborted ? "Answer stopped." : readable(err);
    turn.error = !job.signal.aborted;
  } finally {
    if (generation === job) {
      generation = null; turn.pending = false; updateTurn(turn); controls();
      announce(turn.status || "Answer complete. Source excerpts follow the answer.");
    }
  }
}
$("question").oninput = controls;
$("question").onkeydown = (e) => {
  if (e.key === "Enter" && !e.shiftKey && !e.isComposing && !mobile.matches) {
    e.preventDefault(); if (!generation) $("ask-form").requestSubmit();
  }
};
$("ask-form").onsubmit = (e) => {
  e.preventDefault(); if (generation) { generation.abort(); return; }
  const question = $("question").value.trim();
  if (question.length < 2 || upload) return;
  keyDialog(() => ask(question));
};
controls();
