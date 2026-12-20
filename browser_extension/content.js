chrome.runtime.sendMessage({
  type: "CHATGPT_PAGE_READY",
  host: window.location.hostname
});
