// NestGuard content script: reads the page, asks the background for a verdict, then acts.
(() => {
  const SKIP_HOSTS = new Set(["localhost:5055", "127.0.0.1:5055", "localhost:8501", "127.0.0.1:8501", "nestguard-dusky.vercel.app"]);
  if (SKIP_HOSTS.has(location.host)) return;

  const MAX_TEXT = 4000;
  const MAX_WAIT_MS = 15000; // never keep a page hidden longer than this
  const LOADER_DELAY_MS = 350; // fast (cached) verdicts never flash the loader
  const LOGO_URL = chrome.runtime.getURL("images/logo-mark.png");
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
    dismissLoader();
  }

  function dismissLoader() {
    clearTimeout(loaderTimer);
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
        if (verdict.decision === "block") {
          // A blocked page is never shown, not even for the frame where the overlay fades in.
          root.classList.add("nestguard-blocked");
          showOverlay(verdict);
          return dismissLoader();
        }
        if (verdict.decision === "warn") showOverlay(verdict);
        reveal();
        if (verdict.decision === "safe" && !verdict.skipped) watchForNewContent();
      }
    );
  }

  // ---------- Live re-checks ----------
  // Chat apps (ChatGPT, Gemini…), feeds and single-page apps keep adding content after
  // the first check, without a new page load. Watch the page and check new text too.
  const RECHECK_IDLE_MS = 1200;  // check once the page stops changing for this long…
  const RECHECK_MAX_MS = 4000;   // …but never wait longer than this while text streams in
  const RECHECK_GAP_MS = 2500;   // at most one live check per this interval
  const MIN_NEW_CHARS = 10;
  const seenLines = new Set();
  let observer = null, idleTimer = null, maxTimer = null, inFlight = false, again = false, lastCheck = 0;

  function pageLines() {
    return document.body ? document.body.innerText.split("\n").map((l) => l.replace(/\s+/g, " ").trim()).filter(Boolean) : [];
  }

  function watchForNewContent() {
    if (observer || !document.body) return;
    pageLines().forEach((l) => seenLines.add(l)); // already checked by the first check
    observer = new MutationObserver(scheduleRecheck);
    observer.observe(document.body, { childList: true, subtree: true, characterData: true });
  }

  function stopWatching() {
    if (observer) observer.disconnect();
    clearTimeout(idleTimer);
    clearTimeout(maxTimer);
    maxTimer = null;
  }

  function scheduleRecheck() {
    clearTimeout(idleTimer);
    idleTimer = setTimeout(recheck, RECHECK_IDLE_MS);
    if (!maxTimer) maxTimer = setTimeout(recheck, RECHECK_MAX_MS);
  }

  // A unique URL per chunk of new text, so even an older server (that caches verdicts by URL)
  // can never answer a live check with the page's old "safe" verdict.
  function liveUrl(text) {
    let h = 0;
    for (let i = 0; i < text.length; i++) h = (h * 31 + text.charCodeAt(i)) | 0;
    const u = new URL(location.href);
    u.hash = "";
    u.searchParams.set("ng_live", (h >>> 0).toString(36));
    return u.toString();
  }

  function recheck() {
    clearTimeout(idleTimer);
    clearTimeout(maxTimer);
    maxTimer = null;
    if (inFlight) { again = true; return; }
    const wait = lastCheck + RECHECK_GAP_MS - Date.now();
    if (wait > 0) { idleTimer = setTimeout(recheck, wait); return; }

    const fresh = pageLines().filter((l) => !seenLines.has(l));
    const text = fresh.join("\n");
    if (text.length < MIN_NEW_CHARS) return;

    inFlight = true;
    lastCheck = Date.now();
    chrome.runtime.sendMessage(
      { type: "CHECK_PAGE", text: `${document.title}\n${text}`.slice(-MAX_TEXT), url: liveUrl(text), live: true },
      (verdict) => {
        inFlight = false;
        if (chrome.runtime.lastError || !verdict) return;
        if (verdict.decision === "block" || verdict.decision === "warn") {
          stopWatching();
          if (verdict.decision === "block") root.classList.add("nestguard-blocked");
          showOverlay(verdict);
          return;
        }
        fresh.forEach((l) => seenLines.add(l));
        if (again) { again = false; scheduleRecheck(); }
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

  const ICON_BAN = "M12 3a9 9 0 1 0 0 18 9 9 0 0 0 0-18zM5.7 5.7l12.6 12.6";
  const ICON_ALERT = "M10.3 3.9 1.8 18a2 2 0 0 0 1.7 3h17a2 2 0 0 0 1.7-3L13.7 3.9a2 2 0 0 0-3.4 0zM12 9v4M12 17h.01";
  const ICON_BACK = "M19 12H5M12 19l-7-7 7-7";

  function icon(d) {
    const ns = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(ns, "svg");
    svg.setAttribute("viewBox", "0 0 24 24");
    const path = document.createElementNS(ns, "path");
    path.setAttribute("d", d);
    svg.append(path);
    return svg;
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
      const bar = el("div", "bar");
      bar.append(el("span"));
      wrap.append(ring, el("p", "label", "Checking this page\u2026"), el("p", "sub", "NestGuard AI keeps browsing safe"), bar);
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
      const tile = el("div", "tile");
      tile.append(logo("logo"));
      badge.append(el("span", "halo"), tile);

      const category = CATEGORY_LABELS[verdict.category] || "Unsuitable";
      const chip = el("span", "chip");
      chip.append(icon(block ? ICON_BAN : ICON_ALERT), el("span", "", category));

      const title = el("h1", "", block ? "This page is blocked" : "Hold on a moment");
      const msg = el("p", "msg", block
        ? "NestGuard AI found content that is not right for you."
        : "This page might not be right for you. Ask a parent before you continue.");

      const reasonBox = el("div", "reason");
      reasonBox.append(el("span", "reason-label", "Why"), el("p", "", verdict.reason || category));

      const actions = el("div", "actions");
      const back = el("button", "btn primary");
      back.append(icon(ICON_BACK), el("span", "", "Take me back"));
      back.addEventListener("click", () => {
        if (history.length > 1) history.back();
        else location.replace("about:blank");
      });
      actions.append(back);

      const site = el("p", "site", location.hostname);
      const foot = el("div", "foot");
      const brand = el("span", "brand");
      brand.append(logo("mini"), el("b", "", "NestGuard"), el("em", "", "AI"));
      foot.append(el("span", "", "Protected by"), brand);

      card.append(badge, chip, title, msg, reasonBox, actions, site, foot);
      wrap.append(el("div", "blob b1"), el("div", "blob b2"), el("div", "blob b3"), card);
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
      align-items: center; justify-content: center; gap: 6px;
      background: radial-gradient(60% 50% at 30% 20%, #e3eaff, transparent), radial-gradient(50% 50% at 80% 80%, #fff1dc, transparent), #f6f8fc;
      animation: fade .3s ease both; transition: opacity .3s ease;
    }
    :host(.out) .loader { opacity: 0; }
    .ring { position: relative; width: 128px; height: 128px; display: grid; place-items: center; margin-bottom: 14px;
      border-radius: 36px; background: #fff; box-shadow: 0 20px 50px -20px rgba(11,27,63,.35); }
    .ring::before { content: ""; position: absolute; inset: -6px; border-radius: 40px; padding: 3px;
      background: conic-gradient(from 0deg, #2f5bea, #8aa4ff, transparent 60%);
      -webkit-mask: linear-gradient(#000 0 0) content-box, linear-gradient(#000 0 0); -webkit-mask-composite: xor; mask-composite: exclude;
      animation: spin 1.2s linear infinite; }
    .logo { width: 96px; height: 96px; animation: breathe 1.8s ease-in-out infinite; }
    .label { margin: 0; color: #0b1b3f; font-size: 18px; font-weight: 750; letter-spacing: -.01em; }
    .sub { margin: 0; color: #7a869f; font-size: 13px; }
    .bar { width: 180px; height: 4px; margin-top: 14px; border-radius: 999px; background: #e3e8f3; overflow: hidden; }
    .bar span { display: block; width: 40%; height: 100%; border-radius: inherit; background: linear-gradient(90deg, #2f5bea, #8aa4ff); animation: slide 1.1s ease-in-out infinite; }
    @keyframes spin { to { transform: rotate(360deg); } }
    @keyframes breathe { 50% { transform: scale(1.05); } }
    @keyframes slide { from { transform: translateX(-100%); } to { transform: translateX(250%); } }
    @keyframes fade { from { opacity: 0; } }
  `;

  const OVERLAY_CSS = `
    .wrap { position: fixed; inset: 0; z-index: 2147483647; display: flex; align-items: center; justify-content: center;
      padding: 24px; overflow: hidden; animation: fade .35s ease both; }
    .wrap.block { background: #f4f6fb; }
    .wrap.warn { background: rgba(244, 246, 251, .55); backdrop-filter: blur(6px); }
    .blob { position: absolute; border-radius: 50%; filter: blur(70px); animation: drift 14s ease-in-out infinite alternate; }
    .b1 { width: 520px; height: 520px; background: #c9d6ff; top: -180px; left: -140px; }
    .b2 { width: 460px; height: 460px; background: #ffe0b5; bottom: -200px; right: -120px; animation-delay: -5s; }
    .b3 { width: 380px; height: 380px; background: #e2dbff; top: 30%; left: 55%; opacity: .7; animation-delay: -9s; }
    .warn .blob { opacity: .35; }

    .card { position: relative; width: min(500px, 100%); padding: 40px 36px 22px; border-radius: 28px; text-align: center; color: #0b1b3f;
      background: rgba(255,255,255,.86); border: 1px solid rgba(255,255,255,.9); backdrop-filter: blur(24px);
      box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 40px 80px -30px rgba(11,27,63,.35); overflow: hidden;
      animation: pop .7s cubic-bezier(.22,1,.36,1) both .05s; }
    .card::after { content: ""; position: absolute; left: 0; right: 0; top: 0; height: 4px;
      background: linear-gradient(90deg, #0b1b3f, #2f5bea, #8aa4ff, #f2a63b, #2f5bea); background-size: 200% auto; animation: gradient 6s linear infinite; }
    .card::before { content: ""; position: absolute; inset: 0; border-radius: 28px; pointer-events: none;
      background: linear-gradient(115deg, rgba(47,91,234,.07), transparent 45%, rgba(242,166,59,.08)); }
    .badge { position: relative; width: 150px; height: 150px; margin: 0 auto 16px; display: grid; place-items: center; }
    .halo { position: absolute; inset: -10px; border-radius: 50%; background: radial-gradient(circle, rgba(47,91,234,.20), transparent 68%); animation: pulse 2.8s ease-in-out infinite; }
    .tile { position: relative; width: 140px; height: 140px; border-radius: 38px; background: #fff; display: grid; place-items: center;
      box-shadow: 0 1px 2px rgba(16,24,40,.05), 0 20px 40px -18px rgba(11,27,63,.35); }
    .tile .logo { width: 118px; height: 118px; animation: float 4.5s ease-in-out infinite; }
    .chip { display: inline-flex; align-items: center; gap: 6px; padding: 6px 12px; border-radius: 999px; font-size: 12.5px; font-weight: 700;
      color: #b91c1c; background: #fef2f2; border: 1px solid #fecaca; }
    .warn .chip { color: #b45309; background: #fffbeb; border-color: #fde68a; }
    .chip svg, .btn svg { width: 15px; height: 15px; fill: none; stroke: currentColor; stroke-width: 2.2; stroke-linecap: round; stroke-linejoin: round; }
    h1 { margin: 14px 0 6px; font-size: 30px; line-height: 1.12; font-weight: 800; letter-spacing: -.03em; color: #0b1b3f; }
    .msg { margin: 0 auto; max-width: 360px; font-size: 15px; line-height: 1.55; color: #55617a; }

    .reason { margin: 20px 0 0; padding: 14px 16px; border-radius: 16px; text-align: left; background: #f6f8fc; border: 1px solid #e5e9f2; }
    .reason-label { display: block; margin-bottom: 3px; font-size: 10.5px; font-weight: 800; letter-spacing: .12em; text-transform: uppercase; color: #2f5bea; }
    .reason p { margin: 0; font-size: 14px; line-height: 1.5; color: #334366; }

    .actions { margin-top: 22px; display: flex; justify-content: center; }
    .btn { position: relative; overflow: hidden; display: inline-flex; align-items: center; gap: 8px; cursor: pointer; border: 0; border-radius: 14px;
      padding: 13px 26px; font-size: 15px; font-weight: 700; transition: transform .15s, box-shadow .25s; }
    .btn:active { transform: scale(.97); }
    .primary { color: #fff; background: linear-gradient(135deg, #0b1b3f, #2f5bea); box-shadow: 0 14px 30px -12px rgba(47,91,234,.8); }
    .primary::after { content: ""; position: absolute; inset: 0; transform: translateX(-120%);
      background: linear-gradient(100deg, transparent 30%, rgba(255,255,255,.35), transparent 70%); animation: sheen 3.2s ease-in-out infinite; }
    .primary:hover { transform: translateY(-1px); box-shadow: 0 18px 36px -12px rgba(47,91,234,.9); }

    .site { margin: 16px 0 0; font-size: 12px; color: #9aa4b8; word-break: break-all; }
    .foot { margin: 16px 0 0; padding-top: 14px; border-top: 1px solid #edf0f6; display: flex; align-items: center; justify-content: center; gap: 8px; font-size: 12px; font-weight: 600; color: #7a869f; }
    .brand { display: inline-flex; align-items: center; gap: 5px; font-size: 14px; letter-spacing: -.01em; }
    .brand b { color: #0b1b3f; font-weight: 800; } .brand em { font-style: normal; font-weight: 800; color: #f2a63b; }
    .mini { width: 24px; height: 24px; }

    @keyframes fade { from { opacity: 0; } }
    @keyframes pop { from { opacity: 0; transform: translateY(26px) scale(.96); } }
    @keyframes float { 50% { transform: translateY(-5px); } }
    @keyframes pulse { 50% { opacity: .5; transform: scale(1.12); } }
    @keyframes drift { to { transform: translate(60px, 40px) scale(1.12); } }
    @keyframes sheen { 60%, 100% { transform: translateX(120%); } }
    @keyframes gradient { to { background-position: 200% center; } }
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
