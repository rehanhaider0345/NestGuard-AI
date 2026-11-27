// NestGuard popup: parent PIN gate + settings.
const $ = (id) => document.getElementById(id);
const views = ["setup-view", "lock-view", "settings-view"];

function show(view) {
  views.forEach((v) => ($(v).hidden = v !== view));
}

function toHex(buffer) {
  return [...new Uint8Array(buffer)].map((b) => b.toString(16).padStart(2, "0")).join("");
}

async function hashPin(pin, salt) {
  const data = new TextEncoder().encode(`${salt}:${pin}`);
  return toHex(await crypto.subtle.digest("SHA-256", data));
}

async function checkServer() {
  const el = $("server-status");
  try {
    const res = await fetch(`${NG_SERVER}/health`, { signal: AbortSignal.timeout(3000) });
    const body = await res.json();
    el.textContent = `Backend running (${body.provider})`;
    el.className = "status ok";
  } catch {
    el.textContent = "Backend not running — start server/app.py";
    el.className = "status bad";
  }
}

async function loadSettingsForm() {
  const s = await chrome.storage.local.get(NG_DEFAULTS);
  $("enabled").checked = s.enabled;
  $("age").value = s.age;
  $("hideUntilChecked").checked = s.hideUntilChecked;
  $("strictMode").checked = s.strictMode;
  show("settings-view");
}

async function init() {
  checkServer();
  const { pinHash, enabled } = await chrome.storage.local.get({ pinHash: null, enabled: true });
  if (!pinHash) return show("setup-view");
  $("lock-state").textContent = enabled ? "ON" : "OFF";
  show("lock-view");
  $("unlock-pin").focus();
}

$("setup-view").addEventListener("submit", async (e) => {
  e.preventDefault();
  const pin = $("setup-pin").value.trim();
  if (!/^\d{4,}$/.test(pin)) return ($("setup-error").textContent = "Use at least 4 digits.");
  if (pin !== $("setup-pin2").value.trim()) return ($("setup-error").textContent = "PINs do not match.");
  const salt = toHex(crypto.getRandomValues(new Uint8Array(16)));
  await chrome.storage.local.set({ pinSalt: salt, pinHash: await hashPin(pin, salt) });
  loadSettingsForm();
});

$("lock-view").addEventListener("submit", async (e) => {
  e.preventDefault();
  const { pinHash, pinSalt } = await chrome.storage.local.get(["pinHash", "pinSalt"]);
  if ((await hashPin($("unlock-pin").value.trim(), pinSalt)) === pinHash) {
    loadSettingsForm();
  } else {
    $("unlock-error").textContent = "Wrong PIN.";
    $("unlock-pin").value = "";
  }
});

$("settings-view").addEventListener("submit", async (e) => {
  e.preventDefault();
  const age = Math.min(17, Math.max(3, Number($("age").value) || NG_DEFAULTS.age));
  await chrome.storage.local.set({
    enabled: $("enabled").checked,
    age,
    hideUntilChecked: $("hideUntilChecked").checked,
    strictMode: $("strictMode").checked,
  });
  $("age").value = age;
  $("saved").textContent = "Saved.";
});

$("dashboard").addEventListener("click", () => {
  chrome.tabs.create({ url: NG_DASHBOARD });
});

init();
