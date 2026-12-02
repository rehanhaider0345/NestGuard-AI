// NestGuard background worker: relays page text to the Python backend and returns the verdict.
importScripts("shared.js");

const REQUEST_TIMEOUT_MS = 12000;

chrome.runtime.onMessage.addListener((message, sender, sendResponse) => {
  if (message && message.type === "CHECK_PAGE") {
    handleCheck(message).then(sendResponse);
    return true; // keep the channel open for the async reply
  }
  if (message && message.type === "GET_SETTINGS") {
    chrome.storage.local.get(NG_DEFAULTS).then(sendResponse);
    return true;
  }
});

async function handleCheck(message) {
  const settings = await chrome.storage.local.get(NG_DEFAULTS);
  if (!settings.enabled) return { decision: "safe", skipped: true };

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), REQUEST_TIMEOUT_MS);
  try {
    const res = await fetch(`${ngServer(settings)}/check`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ text: message.text, url: message.url, age: settings.age, live: !!message.live }),
      signal: controller.signal,
    });
    const verdict = await res.json();
    if (!res.ok || !["safe", "warn", "block"].includes(verdict.decision)) {
      throw new Error(`backend returned ${res.status}`);
    }
    setBadge(true);
    return verdict;
  } catch (err) {
    console.warn("NestGuard: check failed:", err);
    setBadge(false);
    if (settings.strictMode && !message.live) {
      return {
        decision: "block",
        category: "unavailable",
        reason: "NestGuard could not check this page. Ask a parent.",
      };
    }
    return { decision: "safe", error: true }; // fail open so browsing still works
  } finally {
    clearTimeout(timer);
  }
}

function setBadge(serverOk) {
  chrome.action.setBadgeText({ text: serverOk ? "" : "!" });
  if (!serverOk) chrome.action.setBadgeBackgroundColor({ color: "#d97706" });
}
