const API = "http://127.0.0.1:5000";

const incognito = chrome.extension.inIncognitoContext;
const agentKey = incognito ? "agentId_incognito" : "agentId_normal";
const resultKey = incognito ? "lastBridgeResult_incognito" : "lastBridgeResult_normal";
const timeKey = incognito ? "lastBridgeTime_incognito" : "lastBridgeTime_normal";

async function heartbeat(host) {
  const saved = await chrome.storage.local.get([agentKey]);
  const agentId = saved[agentKey];
  if (!agentId || !host) return;

  try {
    const response = await fetch(`${API}/api/agents/heartbeat`, {
      method: "POST",
      headers: {"Content-Type": "application/json"},
      body: JSON.stringify({agent: agentId, host})
    });
    const result = await response.json();

    await chrome.storage.local.set({
      [resultKey]: result,
      [timeKey]: Date.now()
    });
  } catch (error) {
    await chrome.storage.local.set({
      [resultKey]: {
        success: false,
        error: "Servidor local no disponible"
      },
      [timeKey]: Date.now()
    });
  }
}

async function findChatGPTTab() {
  const tabs = await chrome.tabs.query({
    url: ["https://chatgpt.com/*", "https://chat.openai.com/*"]
  });

  if (tabs.length && tabs[0].url) {
    const url = new URL(tabs[0].url);
    await heartbeat(url.hostname);
  }
}

chrome.runtime.onMessage.addListener((message) => {
  if (message && message.type === "CHATGPT_PAGE_READY") {
    heartbeat(message.host);
  }
});

chrome.alarms.create("team-link-check", {periodInMinutes: 0.5});

chrome.alarms.onAlarm.addListener((alarm) => {
  if (alarm.name === "team-link-check") findChatGPTTab();
});

chrome.runtime.onInstalled.addListener(findChatGPTTab);
chrome.runtime.onStartup.addListener(findChatGPTTab);
