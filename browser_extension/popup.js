const agent = document.getElementById("agent");
const statusBox = document.getElementById("status");

const incognito = chrome.extension.inIncognitoContext;
const agentKey = incognito ? "agentId_incognito" : "agentId_normal";
const resultKey = incognito ? "lastBridgeResult_incognito" : "lastBridgeResult_normal";

async function refresh() {
  const saved = await chrome.storage.local.get([agentKey, resultKey]);

  if (saved[agentKey]) agent.value = saved[agentKey];

  const result = saved[resultKey];
  statusBox.textContent = result
    ? (result.success
        ? `Perfil ${result.agent}: comunicación local correcta.`
        : result.error)
    : "Aún no se ha recibido una señal.";
}

document.getElementById("save").addEventListener("click", async () => {
  await chrome.storage.local.set({[agentKey]: agent.value});
  statusBox.textContent =
    "Perfil guardado. Abre o recarga una pestaña de ChatGPT.";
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

  const host = new URL(tabs[0].url).hostname;
  const saved = await chrome.storage.local.get([agentKey]);

  if (!saved[agentKey]) {
    statusBox.textContent = "Selecciona y guarda primero el perfil.";
    return;
  }

  try {
    const response = await fetch("http://127.0.0.1:5000/api/agents/heartbeat", {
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

refresh();
