const $ = (selector) => document.querySelector(selector);
let activeConversationId = null;
let teamState = null;

async function api(path, options = {}) {
  const response = await fetch(path, {
    headers: { "Content-Type": "application/json", ...(options.headers || {}) },
    ...options,
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `Error HTTP ${response.status}`);
  return data;
}

function renderTeam(team) {
  teamState = team;
  $("#captain").value = team.captain;
  for (const id of Object.keys(team.agents)) {
    const card = $(`#card-${id}`);
    const label = $(`#label-${id}`);
    const isCaptain = team.captain === id;
    card.classList.toggle("is-captain", isCaptain);
    label.textContent = isCaptain ? "★ CAPITÁN ACTUAL" : "AGENTE";
  }
  const captain = team.agents[team.captain];
  $("#captain-feedback").textContent = `Capitán seleccionado: ${captain.name} · ${captain.role}`;
}

async function loadTeam() {
  const [health, team] = await Promise.all([api("/api/health"), api("/api/team")]);
  $("#server-status").textContent = `Servidor ${health.status}`;
  renderTeam(team);
}

function renderMessages(messages) {
  const container = $("#messages");
  container.replaceChildren();
  if (!messages.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    empty.innerHTML = '<div class="empty-icon">✦</div><h3>Empieza una tarea</h3><p>Escribe una instrucción. Los mensajes se guardarán en el historial local.</p>';
    container.append(empty);
    return;
  }
  for (const message of messages) {
    const item = document.createElement("article");
    item.className = `message ${message.speaker === "user" ? "user" : ""}`;
    const speaker = document.createElement("div");
    speaker.className = "speaker";
    speaker.textContent = ({ user: "TÚ", chatgpt_1: "CHATGPT 1 · ARQUITECTO", chatgpt_2: "CHATGPT 2 · ANALISTA", system: "SISTEMA" })[message.speaker] || message.speaker;
    const content = document.createElement("div");
    content.textContent = message.content;
    item.append(speaker, content);
    container.append(item);
  }
  container.scrollTop = container.scrollHeight;
}

async function loadHistory() {
  const data = await api("/api/conversations");
  const nav = $("#history");
  nav.replaceChildren();
  for (const conversation of data.conversations) {
    const button = document.createElement("button");
    button.textContent = conversation.title;
    button.classList.toggle("active", conversation.id === activeConversationId);
    button.addEventListener("click", () => openConversation(conversation.id));
    nav.append(button);
  }
}

async function openConversation(id) {
  const data = await api(`/api/conversations/${id}`);
  activeConversationId = id;
  $("#conversation-title").textContent = data.conversation.title;
  $("#mode").value = data.conversation.mode;
  renderMessages(data.conversation.messages);
  await loadHistory();
}

async function createConversation() {
  const captain = $("#captain").value;
  const mode = $("#mode").value;
  const data = await api("/api/conversations", {
    method: "POST",
    body: JSON.stringify({ title: "Nueva conversación", captain, mode }),
  });
  await openConversation(data.conversation.id);
}

$("#captain").addEventListener("change", async (event) => {
  try {
    const data = await api("/api/captain", {
      method: "POST",
      body: JSON.stringify({ agent: event.target.value }),
    });
    renderTeam(data);
  } catch (error) {
    $("#captain-feedback").textContent = error.message;
    if (teamState) renderTeam(teamState);
  }
});

$("#new-chat").addEventListener("click", createConversation);

$("#composer").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#message-input");
  const content = input.value.trim();
  if (!content) return;
  try {
    if (!activeConversationId) await createConversation();
    const data = await api(`/api/conversations/${activeConversationId}/messages`, {
      method: "POST",
      body: JSON.stringify({ speaker: "user", content }),
    });
    input.value = "";
    const current = await api(`/api/conversations/${activeConversationId}`);
    renderMessages(current.conversation.messages);
    await loadHistory();
  } catch (error) {
    $("#captain-feedback").textContent = `No se pudo guardar el mensaje: ${error.message}`;
  }
});

(async function init() {
  try {
    await loadTeam();
    await loadHistory();
  } catch (error) {
    $("#server-status").textContent = "Servidor no disponible";
    $("#captain-feedback").textContent = error.message;
  }
})();
