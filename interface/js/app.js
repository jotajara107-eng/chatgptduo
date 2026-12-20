const $ = (selector) => document.querySelector(selector);

let activeConversationId = null;
let teamState = null;
let allTasks = [];
let activeTaskFilter = "all";

const agentNames = {
  chatgpt_1: "ChatGPT 1 · Arquitecto",
  chatgpt_2: "ChatGPT 2 · Analista",
};

const statusNames = {
  pending: "Pendiente",
  in_progress: "En curso",
  completed: "Completada",
  failed: "Fallida",
};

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
  $("#captain-feedback").textContent =
    `Capitán seleccionado: ${captain.name} · ${captain.role}`;
}

async function loadTeam() {
  const [health, team] = await Promise.all([
    api("/api/health"),
    api("/api/team"),
  ]);
  $("#server-status").textContent = `Servidor ${health.status}`;
  renderTeam(team);
}

function renderMessages(messages) {
  const container = $("#messages");
  container.replaceChildren();

  if (!messages.length) {
    const empty = document.createElement("div");
    empty.className = "empty-state";
    const title = document.createElement("h3");
    title.textContent = "Empieza una tarea";
    const description = document.createElement("p");
    description.textContent = "Los mensajes se guardarán en el historial local.";
    empty.append(title, description);
    container.append(empty);
    return;
  }

  for (const message of messages) {
    const item = document.createElement("article");
    item.className = `message ${message.speaker === "user" ? "user" : ""}`;

    const speaker = document.createElement("div");
    speaker.className = "speaker";
    speaker.textContent = ({
      user: "TÚ",
      chatgpt_1: "CHATGPT 1 · ARQUITECTO",
      chatgpt_2: "CHATGPT 2 · ANALISTA",
      system: "SISTEMA",
    })[message.speaker] || message.speaker;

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

function showTaskFeedback(message, isError = false) {
  const feedback = $("#task-feedback");
  feedback.textContent = message;
  feedback.classList.toggle("error", isError);
}

function makeTaskButton(label, className, handler) {
  const button = document.createElement("button");
  button.type = "button";
  button.className = className;
  button.textContent = label;
  button.addEventListener("click", handler);
  return button;
}

function renderTasks() {
  const container = $("#task-list");
  container.replaceChildren();

  const tasks = activeTaskFilter === "all"
    ? allTasks
    : allTasks.filter(task => task.status === activeTaskFilter);

  if (!activeConversationId) {
    const empty = document.createElement("div");
    empty.className = "task-empty";
    empty.textContent = "Crea o selecciona una conversación para gestionar tareas.";
    container.append(empty);
    return;
  }

  if (!tasks.length) {
    const empty = document.createElement("div");
    empty.className = "task-empty";
    empty.textContent = activeTaskFilter === "all"
      ? "Todavía no hay tareas en esta conversación."
      : "No hay tareas con este estado.";
    container.append(empty);
    return;
  }

  for (const task of tasks) {
    const card = document.createElement("article");
    card.className = "task-card";

    const top = document.createElement("div");
    top.className = "task-card-top";

    const heading = document.createElement("strong");
    heading.textContent = `Tarea #${task.id}`;

    const status = document.createElement("span");
    status.className = `task-status status-${task.status}`;
    status.textContent = statusNames[task.status] || task.status;

    top.append(heading, status);

    const assigned = document.createElement("div");
    assigned.className = "task-assigned";
    assigned.textContent = `Asignada a: ${agentNames[task.assigned_to] || task.assigned_to}`;

    const instruction = document.createElement("p");
    instruction.className = "task-instruction";
    instruction.textContent = task.instruction;

    card.append(top, assigned, instruction);

    if (task.status === "pending") {
      const actions = document.createElement("div");
      actions.className = "task-actions";
      actions.append(makeTaskButton(
        "Reclamar como agente asignado",
        "task-action primary-action",
        () => claimTask(task.id, task.assigned_to)
      ));
      card.append(actions);
    }

    if (task.status === "in_progress") {
      const actions = document.createElement("div");
      actions.className = "task-actions";
      actions.append(
        makeTaskButton(
          "Registrar respuesta",
          "task-action primary-action",
          () => completeTask(task.id, task.assigned_to)
        ),
        makeTaskButton(
          "Marcar fallida",
          "task-action danger-action",
          () => failTask(task.id, task.assigned_to)
        )
      );
      card.append(actions);
    }

    if (task.result || task.error) {
      const details = document.createElement("details");
      details.className = "task-details";
      const summary = document.createElement("summary");
      summary.textContent = task.result ? "Ver respuesta registrada" : "Ver motivo del fallo";
      const body = document.createElement("p");
      body.textContent = task.result || task.error;
      details.append(summary, body);
      card.append(details);
    }

    const date = document.createElement("small");
    date.className = "task-date";
    date.textContent = `Creada: ${task.created_at || "fecha no disponible"}`;
    card.append(date);

    container.append(card);
  }
}

async function loadTasks() {
  if (!activeConversationId) {
    allTasks = [];
    renderTasks();
    return;
  }

  const data = await api(`/api/conversations/${activeConversationId}/tasks`);
  allTasks = data.tasks || [];
  renderTasks();
}

async function openConversation(id) {
  const data = await api(`/api/conversations/${id}`);
  activeConversationId = id;
  $("#conversation-title").textContent = data.conversation.title;
  $("#mode").value = data.conversation.mode;
  renderMessages(data.conversation.messages);
  await Promise.all([loadHistory(), loadTasks()]);
}

async function createConversation() {
  const data = await api("/api/conversations", {
    method: "POST",
    body: JSON.stringify({
      title: "Nueva conversación",
      captain: $("#captain").value,
      mode: $("#mode").value,
    }),
  });
  await openConversation(data.conversation.id);
}

async function claimTask(taskId, agent) {
  try {
    await api(`/api/tasks/${taskId}/claim`, {
      method: "POST",
      body: JSON.stringify({ agent }),
    });
    showTaskFeedback(`Tarea #${taskId} reclamada por ${agentNames[agent]}.`);
    await loadTasks();
  } catch (error) {
    showTaskFeedback(error.message, true);
  }
}

async function completeTask(taskId, agent) {
  const result = window.prompt(
    "Pega la respuesta real del agente. No se enviará ni generará automáticamente:"
  );
  if (result === null) return;
  if (!result.trim()) {
    showTaskFeedback("La respuesta no puede estar vacía.", true);
    return;
  }

  try {
    await api(`/api/tasks/${taskId}/complete`, {
      method: "POST",
      body: JSON.stringify({ agent, result }),
    });
    showTaskFeedback(`Respuesta registrada en la tarea #${taskId}.`);
    await loadTasks();
  } catch (error) {
    showTaskFeedback(error.message, true);
  }
}

async function failTask(taskId, agent) {
  const errorMessage = window.prompt("Indica el motivo por el que la tarea no pudo completarse:");
  if (errorMessage === null) return;
  if (!errorMessage.trim()) {
    showTaskFeedback("Debes indicar el motivo del fallo.", true);
    return;
  }

  try {
    await api(`/api/tasks/${taskId}/fail`, {
      method: "POST",
      body: JSON.stringify({ agent, error: errorMessage }),
    });
    showTaskFeedback(`Tarea #${taskId} marcada como fallida.`);
    await loadTasks();
  } catch (error) {
    showTaskFeedback(error.message, true);
  }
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

$("#new-chat").addEventListener("click", async () => {
  try {
    await createConversation();
  } catch (error) {
    $("#captain-feedback").textContent = error.message;
  }
});

$("#composer").addEventListener("submit", async (event) => {
  event.preventDefault();
  const input = $("#message-input");
  const content = input.value.trim();
  if (!content) return;

  try {
    if (!activeConversationId) await createConversation();
    await api(`/api/conversations/${activeConversationId}/messages`, {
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

$("#task-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const instruction = $("#task-instruction").value.trim();
  if (!instruction) return;

  const button = $("#create-task-button");
  button.disabled = true;

  try {
    if (!activeConversationId) await createConversation();

    const data = await api(`/api/conversations/${activeConversationId}/tasks`, {
      method: "POST",
      body: JSON.stringify({
        assigned_to: $("#task-agent").value,
        instruction,
      }),
    });

    $("#task-instruction").value = "";
    activeTaskFilter = "all";
    document.querySelectorAll("[data-filter]").forEach(item => {
      item.classList.toggle("active", item.dataset.filter === "all");
    });

    showTaskFeedback(`Tarea #${data.task.id} creada correctamente.`);
    await loadTasks();
  } catch (error) {
    showTaskFeedback(`No se pudo crear la tarea: ${error.message}`, true);
  } finally {
    button.disabled = false;
  }
});

document.querySelectorAll("[data-filter]").forEach(button => {
  button.addEventListener("click", () => {
    activeTaskFilter = button.dataset.filter;
    document.querySelectorAll("[data-filter]").forEach(item => {
      item.classList.toggle("active", item === button);
    });
    renderTasks();
  });
});

$("#refresh-tasks").addEventListener("click", async () => {
  try {
    await loadTasks();
    showTaskFeedback("Lista de tareas actualizada.");
  } catch (error) {
    showTaskFeedback(error.message, true);
  }
});

(async function init() {
  try {
    await loadTeam();
    await loadHistory();
    renderTasks();
  } catch (error) {
    $("#server-status").textContent = "Servidor no disponible";
    $("#captain-feedback").textContent = error.message;
  }
})();
