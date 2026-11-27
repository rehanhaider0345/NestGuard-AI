// NestGuard content script: reads the page, asks the background for a verdict, then acts.
(() => {
  const SKIP_HOSTS = new Set(["localhost:5055", "127.0.0.1:5055", "localhost:8501", "127.0.0.1:8501"]);
  if (SKIP_HOSTS.has(location.host)) return;

  const MAX_TEXT = 4000;
  const MAX_WAIT_MS = 15000; // never keep a page hidden longer than this
  const root = document.documentElement;

  // Hide right away; the settings check below reveals the page if hiding is off.
  root.classList.add("nestguard-pending");
  const revealTimer = setTimeout(reveal, MAX_WAIT_MS);

  chrome.runtime.sendMessage({ type: "GET_SETTINGS" }, (settings) => {
    if (chrome.runtime.lastError || !settings || !settings.enabled || !settings.hideUntilChecked) reveal();
  });

  function reveal() {
    root.classList.remove("nestguard-pending");
  }

  function getPageText() {
    const meta = document.querySelector('meta[name="description"]');
    const parts = [document.title, meta ? meta.content : "", document.body ? document.body.innerText : ""];
    return parts.join("\n").replace(/\s+/g, " ").trim().slice(0, MAX_TEXT);
  }

  function checkPage() {
    chrome.runtime.sendMessage(
      { type: "CHECK_PAGE", text: getPageText(), url: location.href },
      (verdict) => {
        clearTimeout(revealTimer);
        if (chrome.runtime.lastError || !verdict) return reveal();
        if (verdict.decision === "block") showOverlay(verdict, "block");
        else if (verdict.decision === "warn") showOverlay(verdict, "warn");
        reveal();
      }
    );
  }

  function stopMedia() {
    document.querySelectorAll("video, audio").forEach((m) => {
      try { m.pause(); m.muted = true; } catch (_) { /* ignore */ }
    });
  }

  // The overlay lives in a closed shadow root so page CSS cannot restyle or hide it.
  function showOverlay(verdict, mode) {
    if (document.getElementById("nestguard-host")) return;
    stopMedia();
    if (mode === "warn") root.classList.add("nestguard-blur");

    const host = document.createElement("div");
    host.id = "nestguard-host";
    const shadow = host.attachShadow({ mode: "closed" });

    const style = document.createElement("style");
    style.textContent = `
      :host { all: initial; }
      .wrap {
        position: fixed; inset: 0; z-index: 2147483647;
        display: flex; align-items: center; justify-content: center;
        font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif;
        background: ${mode === "block" ? "rgba(6, 14, 34, 0.98)" : "rgba(6, 14, 34, 0.55)"};
      }
      .box {
        max-width: 440px; padding: 32px; border-radius: 16px; text-align: center;
        background: #0b1f4d; color: #fff; border: 2px solid #f5a623;
        box-shadow: 0 0 40px rgba(245, 166, 35, 0.35);
      }
      h1 { margin: 0 0 12px; font-size: 26px; color: #f5a623; }
      p { margin: 8px 0; font-size: 16px; line-height: 1.5; }
      .reason { color: #cbd5e1; }
      button {
        margin-top: 18px; padding: 10px 20px; font-size: 15px; cursor: pointer;
        border: 0; border-radius: 8px; background: #f5a623; color: #0b1f4d; font-weight: 600;
      }`;

    const wrap = document.createElement("div");
    wrap.className = "wrap";
    const box = document.createElement("div");
    box.className = "box";

    const title = document.createElement("h1");
    title.textContent = mode === "block" ? "🛡 Page blocked" : "🛡 Careful";
    const msg = document.createElement("p");
    msg.textContent = mode === "block"
      ? "NestGuard AI blocked this page."
      : "This page may not be right for you. Ask a parent before going on.";
    const reason = document.createElement("p");
    reason.className = "reason";
    reason.textContent = verdict.reason || verdict.category || ""; // textContent: never render AI text as HTML

    const back = document.createElement("button");
    back.textContent = "Go back";
    back.addEventListener("click", () => {
      if (history.length > 1) history.back();
      else location.replace("about:blank");
    });

    box.append(title, msg, reason, back);
    wrap.append(box);
    shadow.append(style, wrap);
    root.appendChild(host);
  }

  function start() {
    // Pages that build their content with JavaScript may be nearly empty at first.
    const thin = !document.body || document.body.innerText.trim().length < 200;
    if (thin) setTimeout(checkPage, 1500);
    else checkPage();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", start, { once: true });
  } else {
    start();
  }
})();
