const API = "http://127.0.0.1:5000";

const agent = document.getElementById("agent");
const statusBox = document.getElementById("status");
const tasksBox = document.getElementById("tasks");

const incognito = chrome.extension.inIncognitoContext;
const agentKey = incognito ? "agentId_incognito" : "agentId_normal";
const resultKey = incognito ? "lastBridgeResult_incognito" : "lastBridgeResult_normal";

const agentNames = {
  chatgpt_1: "ChatGPT 1 · Arquitecto",
  chatgpt_2: "ChatGPT 2 · Analista"
};

async function refresh() {
  const saved = await chrome.storage.local.get([agentKey, resultKey]);

  if (saved[agentKey]) agent.value = saved[agentKey];

  const result = saved[resultKey];
  statusBox.textContent = result
    ? (result.success
        ? `Perfil ${result.agent}: comunicación local correcta.`
        : result.error)
    : "Aún no se ha recibido una señal.";

  await refreshTasks();
}

async function getTasks(status) {
  const response = await fetch(
    `${API}/api/agents/${agent.value}/tasks?status=${status}`
  );
  const data = await response.json();

  if (!response.ok) {
    throw new Error(data.error || "No se pudieron consultar las tareas");
  }

  return data.tasks || [];
}

async function prepareTask(task, button) {
  button.disabled = true;

  try {
    const tabs = await chrome.tabs.query({
      active: true,
      currentWindow: true,
      url: ["https://chatgpt.com/*", "https://chat.openai.com/*"]
    });

    if (!tabs.length || !tabs[0].id) {
      throw new Error("Abre ChatGPT en esta ventana de Chrome.");
    }

    const response = await chrome.tabs.sendMessage(tabs[0].id, {
      type: "PREPARE_CHATGPT_TASK",
      instruction: task.instruction
    });

    if (!response || !response.success) {
      throw new Error(response?.error || "No se pudo preparar la instrucción.");
    }

    statusBox.textContent =
      `Tarea #${task.id}: texto preparado. Revísalo y pulsa Enviar en ChatGPT.`;
  } catch (error) {
    statusBox.textContent = error.message ||
      "No se pudo comunicar con la pestaña. Recarga ChatGPT.";
  } finally {
    button.disabled = false;
  }
}

async function refreshTasks() {
  tasksBox.replaceChildren();

  const loading = document.createElement("p");
  loading.className = "muted";
  loading.textContent = "Consultando tareas...";
  tasksBox.append(loading);

  try {
    const [pending, active] = await Promise.all([
      getTasks("pending"),
      getTasks("in_progress")
    ]);

    tasksBox.replaceChildren();

    const tasks = [
      ...pending.map(task => ({...task, queueStatus: "pending"})),
      ...active.map(task => ({...task, queueStatus: "in_progress"}))
    ];

    if (!tasks.length) {
      const empty = document.createElement("p");
      empty.className = "muted";
      empty.textContent = "No tienes tareas pendientes ni reclamadas.";
      tasksBox.append(empty);
      return;
    }

    for (const task of tasks) {
      const card = document.createElement("article");
      card.className = "task";

      const title = document.createElement("strong");
      title.textContent = `Tarea #${task.id}`;

      const owner = document.createElement("div");
      owner.className = "muted";
      owner.textContent =
        `${agentNames[task.assigned_to] || task.assigned_to} · ` +
        (task.queueStatus === "pending" ? "Pendiente" : "Reclamada");

      const instruction = document.createElement("p");
      instruction.textContent = task.instruction;

      card.append(title, owner, instruction);

      if (task.queueStatus === "pending") {
        const claim = document.createElement("button");
        claim.textContent = "Reclamar esta tarea";

        claim.addEventListener("click", async () => {
          claim.disabled = true;

          try {
            const response = await fetch(`${API}/api/tasks/${task.id}/claim`, {
              method: "POST",
              headers: {"Content-Type": "application/json"},
              body: JSON.stringify({agent: agent.value})
            });

            const payload = await response.json();
            if (!response.ok) {
              throw new Error(payload.error || "No se pudo reclamar");
            }

            statusBox.textContent = `Tarea #${task.id} reclamada.`;
            await refreshTasks();
          } catch (error) {
            statusBox.textContent = error.message;
            claim.disabled = false;
          }
        });

        card.append(claim);
      } else if (task.claimed_by === agent.value) {
        const prepare = document.createElement("button");
        prepare.textContent = "Preparar en ChatGPT";
        prepare.addEventListener("click", () => prepareTask(task, prepare));
        card.append(prepare);
      }

      tasksBox.append(card);
    }
  } catch (error) {
    tasksBox.replaceChildren();
    const message = document.createElement("p");
    message.className = "muted";
    message.textContent = error.message;
    tasksBox.append(message);
  }
}

document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.local.set({[agentKey]: agent.value});
  statusBox.textContent =
    "Perfil guardado. Abre o recarga una pestaña de ChatGPT.";
  await refreshTasks();
});

document.getElementById("check").addEventListener("click", async () => {
  const tabs = await chrome.tabs.query({
    url: ["https://chatgpt.com/*", "https://chat.openai.com/*"]
  });

  if (!tabs.length || !tabs[0].url) {
    statusBox.textContent =
      "Abre primero ChatGPT en este perfil de Chrome.";
    return;
  }

  const saved = await chrome.storage.local.get([agentKey]);

  if (!saved[agentKey]) {
    statusBox.textContent = "Selecciona y guarda primero el perfil.";
    return;
  }

  try {
    const host = new URL(tabs[0].url).hostname;
    const response = await fetch(`${API}/api/agents/heartbeat`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({agent: saved[agentKey], host})
    });

    const result = await response.json();
    await chrome.storage.local.set({[resultKey]: result});

    statusBox.textContent = result.success
      ? `Conectado: ${result.agent}`
      : `Error: ${result.error}`;
  } catch {
    statusBox.textContent =
      "No se puede contactar con el servidor local.";
  }
});

document.getElementById("refresh").addEventListener("click", refreshTasks);

refresh();
