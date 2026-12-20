chrome.runtime.sendMessage({
  type: "CHATGPT_PAGE_READY",
  host: window.location.hostname
});

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (!message || message.type !== "PREPARE_CHATGPT_TASK") return;

  const text = String(message.instruction || "").trim();

  if (!text) {
    sendResponse({success: false, error: "La instrucción está vacía."});
    return;
  }

  const composer = document.querySelector(
    '[data-testid="prompt-textarea"]'
  ) || document.querySelector(
    'textarea[placeholder]'
  ) || document.querySelector(
    '[contenteditable="true"].ProseMirror'
  );

  if (!composer) {
    sendResponse({
      success: false,
      error: "No encuentro el cuadro de escritura. Recarga ChatGPT e inténtalo de nuevo."
    });
    return;
  }

  composer.focus();

  if (composer instanceof HTMLTextAreaElement ||
      composer instanceof HTMLInputElement) {
    const setter = Object.getOwnPropertyDescriptor(
      Object.getPrototypeOf(composer), "value"
    )?.set;

    if (setter) setter.call(composer, text);
    else composer.value = text;

    composer.dispatchEvent(new Event("input", {bubbles: true}));
  } else {
    composer.replaceChildren();
    composer.textContent = text;
    composer.dispatchEvent(new InputEvent("input", {
      bubbles: true,
      inputType: "insertText",
      data: text
    }));
  }

  sendResponse({
    success: true,
    message: "Instrucción preparada. Revisa y envía manualmente."
  });
});
