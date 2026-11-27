// NestGuard content script: reads the page, asks the background for a verdict, then acts.
(() => {
  const SKIP_HOSTS = new Set(["localhost:5055", "127.0.0.1:5055", "localhost:8501", "127.0.0.1:8501"]);
  if (SKIP_HOSTS.has(location.host)) return;

  const MAX_TEXT = 4000;
  const MAX_WAIT_MS = 15000; // never keep a page hidden longer than this
  const LOADER_DELAY_MS = 350; // fast (cached) verdicts never flash the loader
  const LOGO_URL = chrome.runtime.getURL("images/logo.svg");
  const root = document.documentElement;

  const CATEGORY_LABELS = {
    adult: "Adult content", gambling: "Gambling", violence: "Violence", "self-harm": "Self-harm",
    drugs: "Drugs", weapons: "Weapons", hate: "Hate speech", scam: "Scam", other: "Unsuitable",
    unavailable: "Check unavailable",
  };

  let loader = null;

  // Hide right away; the settings check below reveals the page if hiding is off.
  root.classList.add("nestguard-pending");
  const loaderTimer = setTimeout(showLoader, LOADER_DELAY_MS);
  const revealTimer = setTimeout(reveal, MAX_WAIT_MS);

  chrome.runtime.sendMessage({ type: "GET_SETTINGS" }, (settings) => {
    if (chrome.runtime.lastError || !settings || !settings.enabled || !settings.hideUntilChecked) reveal();
  });

  function reveal() {
    clearTimeout(loaderTimer);
    root.classList.remove("nestguard-pending");
    if (loader) {
      const el = loader;
      loader = null;
      el.classList.add("out");
      setTimeout(() => el.remove(), 300);
    }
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
        if (verdict.decision === "block" || verdict.decision === "warn") showOverlay(verdict);
        reveal();
      }
    );
  }

  function stopMedia() {
    document.querySelectorAll("video, audio").forEach((m) => {
      try { m.pause(); m.muted = true; } catch (_) { /* ignore */ }
    });
  }

  // Elements live in closed shadow roots so page CSS cannot restyle or hide them.
  function mount(id, css, build) {
    const host = document.createElement("div");
    host.id = id;
    host.style.cssText = "all:initial;visibility:visible!important;";
    const shadow = host.attachShadow({ mode: "closed" });
    const style = document.createElement("style");
    style.textContent = BASE_CSS + css;
    shadow.append(style, build());
    root.appendChild(host);
    return host;
  }

  function el(tag, cls, text) {
    const node = document.createElement(tag);
    if (cls) node.className = cls;
    if (text !== undefined) node.textContent = text; // textContent: never render page/AI text as HTML
    return node;
  }

  function logo(cls) {
    const img = el("img", cls);
    img.src = LOGO_URL;
    img.alt = "";
    return img;
  }

  // ---------- "Checking…" loader shown while the page is hidden ----------
  function showLoader() {
    if (!root.classList.contains("nestguard-pending") || loader) return;
    loader = mount("nestguard-loader", LOADER_CSS, () => {
      const wrap = el("div", "loader");
      const ring = el("div", "ring");
      ring.append(logo("logo"));
      wrap.append(ring, el("p", "label", "NestGuard is checking this page\u2026"));
      return wrap;
    });
  }

  // ---------- Block / warn overlay ----------
  function showOverlay(verdict) {
    if (document.getElementById("nestguard-host")) return;
    const block = verdict.decision === "block";
    stopMedia();
    if (!block) root.classList.add("nestguard-blur");

    const host = mount("nestguard-host", OVERLAY_CSS, () => {
      const wrap = el("div", `wrap ${block ? "block" : "warn"}`);
      const card = el("div", "card");

      const badge = el("div", "badge");
      badge.append(el("span", "halo"), logo("logo"));

      const category = CATEGORY_LABELS[verdict.category] || "Unsuitable";
      const chip = el("span", "chip", block ? `\u26D4  ${category}` : `\u26A0\uFE0F  ${category}`);

      const title = el("h1", "", block ? "This page is blocked" : "Hold on a moment");
      const msg = el("p", "msg", block
        ? "NestGuard AI found content that is not right for you."
        : "This page might not be right for you. Ask a parent before you continue.");

      const reasonBox = el("div", "reason");
      reasonBox.append(el("span", "reason-label", "Why"), el("p", "", verdict.reason || category));

      const actions = el("div", "actions");
      const back = el("button", "btn primary", "\u2190  Take me back");
      back.addEventListener("click", () => {
        if (history.length > 1) history.back();
        else location.replace("about:blank");
      });
      actions.append(back);

      const site = el("p", "site", location.hostname);
      const foot = el("p", "foot");
      foot.append(logo("mini"), el("span", "", "Protected by NestGuard AI"));

      card.append(badge, chip, title, msg, reasonBox, actions, site, foot);
      wrap.append(el("div", "blob b1"), el("div", "blob b2"), card);
      return wrap;
    });
    return host;
  }

  const BASE_CSS = `
    * { box-sizing: border-box; }
    :host { all: initial; }
    div, p, h1, span, button { font-family: "Inter", -apple-system, BlinkMacSystemFont, "Segoe UI", Roboto, sans-serif; }
    @media (prefers-reduced-motion: reduce) { *, *::before, *::after { animation: none !important; transition: none !important; } }
  `;

  const LOADER_CSS = `
    .loader {
      position: fixed; inset: 0; z-index: 2147483647; display: flex; flex-direction: column;
      align-items: center; justify-content: center; gap: 18px;
      background: radial-gradient(circle at 50% 40%, #12306e, #050b1c 70%);
      animation: fade .3s ease both; transition: opacity .3s ease;
    }
    :host(.out) .loader { opacity: 0; }
    .ring { position: relative; width: 112px; height: 112px; display: grid; place-items: center; }
    .ring::before {
      content: ""; position: absolute; inset: 0; border-radius: 50%;
      border: 3px solid rgba(251,191,36,.15); border-top-color: #fbbf24; animation: spin 1s linear infinite;
    }
    .logo { width: 70px; height: 70px; animation: breathe 1.6s ease-in-out infinite; }
    .label { margin: 0; color: #c7d7ff; font-size: 15px; font-weight: 600; letter-spacing: .01em; }
    @keyframes spin { to { transform: rotate(360deg); } }
    @keyframes breathe { 50% { transform: scale(1.08); filter: drop-shadow(0 0 14px rgba(251,191,36,.6)); } }
    @keyframes fade { from { opacity: 0; } }
  `;

  const OVERLAY_CSS = `
    .wrap {
      position: fixed; inset: 0; z-index: 2147483647; display: flex; align-items: center; justify-content: center;
      padding: 24px; overflow: hidden; animation: fade .35s ease both;
    }
    .wrap.block { background: radial-gradient(circle at 50% 30%, #142f6b 0%, #060c1f 65%); }
    .wrap.warn { background: rgba(6, 12, 31, .55); backdrop-filter: blur(4px); }
    .blob { position: absolute; width: 420px; height: 420px; border-radius: 50%; filter: blur(90px); opacity: .35; animation: drift 12s ease-in-out infinite alternate; }
    .b1 { background: #1d4ed8; top: -120px; left: -100px; }
    .b2 { background: #f59e0b; bottom: -160px; right: -120px; opacity: .25; animation-delay: -6s; }
    .warn .blob { opacity: .15; }

    .card {
      position: relative; width: min(460px, 100%); padding: 36px 32px 22px; border-radius: 28px; text-align: center; color: #e8eefc;
      background: linear-gradient(160deg, rgba(255,255,255,.12), rgba(255,255,255,.04));
      border: 1px solid rgba(255,255,255,.16); backdrop-filter: blur(22px);
      box-shadow: 0 30px 80px -20px rgba(0,0,0,.7), inset 0 1px 0 rgba(255,255,255,.15);
      animation: pop .6s cubic-bezier(.22,1,.36,1) both .05s;
    }
    .badge { position: relative; width: 104px; height: 104px; margin: -4px auto 10px; display: grid; place-items: center; }
    .halo { position: absolute; inset: 10px; border-radius: 50%; background: radial-gradient(circle, rgba(251,191,36,.55), transparent 70%); filter: blur(10px); animation: pulse 2.6s ease-in-out infinite; }
    .badge .logo { position: relative; width: 96px; height: 96px; animation: float 4s ease-in-out infinite; }

    .chip {
      display: inline-block; padding: 5px 12px; border-radius: 999px; font-size: 12px; font-weight: 700; letter-spacing: .02em;
      color: #fecaca; background: rgba(248,113,113,.14); border: 1px solid rgba(248,113,113,.35);
    }
    .warn .chip { color: #fde68a; background: rgba(251,191,36,.14); border-color: rgba(251,191,36,.4); }
    h1 { margin: 14px 0 6px; font-size: 28px; line-height: 1.15; font-weight: 800; letter-spacing: -.02em; color: #fff; }
    .msg { margin: 0 auto; max-width: 360px; font-size: 15px; line-height: 1.5; color: #b8c6e8; }

    .reason { margin: 18px 0 0; padding: 12px 14px; border-radius: 14px; text-align: left; background: rgba(0,0,0,.22); border: 1px solid rgba(255,255,255,.08); }
    .reason-label { display: block; margin-bottom: 2px; font-size: 10.5px; font-weight: 700; letter-spacing: .12em; text-transform: uppercase; color: #fbbf24; }
    .reason p { margin: 0; font-size: 14px; line-height: 1.45; color: #dbe5ff; }

    .actions { margin-top: 20px; display: flex; justify-content: center; }
    .btn {
      cursor: pointer; border: 0; border-radius: 14px; padding: 13px 26px; font-size: 15px; font-weight: 700;
      transition: transform .15s, box-shadow .25s;
    }
    .btn:active { transform: scale(.97); }
    .primary { color: #1a1203; background: linear-gradient(135deg, #fcd34d, #f59e0b); box-shadow: 0 10px 28px -8px rgba(245,158,11,.8); }
    .primary:hover { box-shadow: 0 12px 34px -6px rgba(245,158,11,.95); transform: translateY(-1px); }

    .site { margin: 16px 0 0; font-size: 12px; color: #6f81ab; word-break: break-all; }
    .foot { margin: 14px 0 0; padding-top: 12px; border-top: 1px solid rgba(255,255,255,.08); display: flex; align-items: center; justify-content: center; gap: 6px; font-size: 12px; color: #8ea0c8; }
    .mini { width: 18px; height: 18px; }

    @keyframes fade { from { opacity: 0; } }
    @keyframes pop { from { opacity: 0; transform: translateY(24px) scale(.96); } }
    @keyframes float { 50% { transform: translateY(-5px) rotate(-2deg); } }
    @keyframes pulse { 50% { opacity: .45; transform: scale(1.15); } }
    @keyframes drift { to { transform: translate(60px, 40px) scale(1.15); } }
  `;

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
