// NestGuard popup: parent PIN gate, live stats, and settings (saved instantly).
const $ = (id) => document.getElementById(id);
const VIEWS = ["setup-view", "lock-view", "settings-view"];

function show(view) {
  VIEWS.forEach((v) => ($(v).hidden = v !== view));
  $("lock-btn").hidden = view !== "settings-view";
  const first = $(view).querySelector("input");
  if (first && first.type === "password") setTimeout(() => first.focus(), 50);
}

function toast(text) {
  const el = $("toast");
  el.textContent = text;
  el.classList.add("show");
  clearTimeout(toast.timer);
  toast.timer = setTimeout(() => el.classList.remove("show"), 1400);
}

function shake(el) {
  el.classList.remove("shake");
  void el.offsetWidth; // restart the animation
  el.classList.add("shake");
}

// Animate a number from its current value to the target.
function countTo(el, target) {
  const start = Number(el.textContent) || 0;
  const t0 = performance.now();
  const step = (t) => {
    const p = Math.min(1, (t - t0) / 700);
    el.textContent = Math.round(start + (target - start) * (1 - Math.pow(1 - p, 3)));
    if (p < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

// ---------- PIN ----------
function toHex(buffer) {
  return [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hashPin(pin, salt) {
  return toHex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(`${salt}:${pin}`)));
}

$("setup-view").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pin = $("setup-pin").value.trim();
  if (!/^\d{4,8}$/.test(pin)) {
    $("setup-error").textContent = "Use 4 to 8 digits.";
    return shake($("setup-pin"));
  }
  if (pin !== $("setup-pin2").value.trim()) {
    $("setup-error").textContent = "PINs do not match.";
    return shake($("setup-pin2"));
  }
  const salt = toHex(crypto.getRandomValues(new Uint8Array(16)));
  await chrome.storage.local.set({ pinSalt: salt, pinHash: await hashPin(pin, salt) });
  $("setup-pin").value = $("setup-pin2").value = "";
  toast("PIN saved");
  openSettings();
});

$("lock-view").addEventListener("submit", async (e) => {
  e.preventDefault();
  const { pinHash, pinSalt } = await chrome.storage.local.get(["pinHash", "pinSalt"]);
  const input = $("unlock-pin");
  if ((await hashPin(input.value.trim(), pinSalt)) === pinHash) {
    input.value = "";
    $("unlock-error").textContent = "";
    openSettings();
  } else {
    $("unlock-error").textContent = "Wrong PIN";
    input.value = "";
    shake(input);
  }
});

$("lock-btn").addEventListener("click", () => show("lock-view"));
$("change-pin").addEventListener("click", () => show("setup-view"));

// ---------- Settings (auto-save) ----------
function paintAge(age) {
  const out = $("age-out");
  out.textContent = age;
  out.classList.add("bump");
  setTimeout(() => out.classList.remove("bump"), 150);
  $("age").style.setProperty("--fill", `${((age - 3) / 14) * 100}%`);
}

function paintProtection(on) {
  $("protection-sub").textContent = on ? "Every page is checked by AI" : "Paused: pages are not checked";
  document.querySelector(".main-toggle").classList.toggle("off", !on);
}

async function save(patch, message = "Saved") {
  await chrome.storage.local.set(patch);
  toast(message);
  refreshStatus();
}

async function openSettings() {
  const s = await chrome.storage.local.get(NG_DEFAULTS);
  $("enabled").checked = s.enabled;
  $("age").value = s.age;
  $("hideUntilChecked").checked = s.hideUntilChecked;
  $("strictMode").checked = s.strictMode;
  paintAge(s.age);
  paintProtection(s.enabled);
  show("settings-view");
}

$("enabled").addEventListener("change", (e) => {
  paintProtection(e.target.checked);
  save({ enabled: e.target.checked }, e.target.checked ? "Protection on" : "Protection paused");
});
$("age").addEventListener("input", (e) => paintAge(Number(e.target.value)));
$("age").addEventListener("change", (e) => save({ age: Number(e.target.value) }, `Age set to ${e.target.value}`));
$("hideUntilChecked").addEventListener("change", (e) => save({ hideUntilChecked: e.target.checked }));
$("strictMode").addEventListener("change", (e) => save({ strictMode: e.target.checked }));
$("dashboard").addEventListener("click", () => chrome.tabs.create({ url: NG_DASHBOARD }));

// ---------- Backend status + stats ----------
async function refreshStatus() {
  const status = $("status");
  const { enabled } = await chrome.storage.local.get({ enabled: true });
  let health;
  try {
    health = await (await fetch(`${NG_SERVER}/health`, { signal: AbortSignal.timeout(3000) })).json();
  } catch {
    status.className = "status bad";
    $("status-text").textContent = "Backend offline \u00B7 start server/app.py";
    return;
  }
  status.className = enabled ? "status ok" : "status paused";
  $("status-text").textContent = enabled ? `Protected \u00B7 AI online (${health.provider})` : "Protection paused";
  try {
    const res = await fetch(`${NG_SERVER}/stats`, { signal: AbortSignal.timeout(3000) });
    if (!res.ok) throw new Error(`stats ${res.status}`);
    const stats = await res.json();
    countTo($("stat-checked"), stats.checked);
    countTo($("stat-blocked"), stats.blocked);
    countTo($("stat-warned"), stats.warned);
  } catch {
    // Older backend without /stats: keep the status, flag the stats as unavailable.
    ["stat-checked", "stat-blocked", "stat-warned"].forEach((id) => ($(id).textContent = "\u2013"));
    $("status-text").textContent += " \u00B7 restart backend for stats";
  }
}

async function init() {
  refreshStatus();
  const { pinHash } = await chrome.storage.local.get({ pinHash: null });
  show(pinHash ? "lock-view" : "setup-view");
}

init();
