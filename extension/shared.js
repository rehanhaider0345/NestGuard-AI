// Settings shared by the background worker and the popup.
const NG_LOCAL = "http://localhost:5055";
const NG_HOSTED = "https://nestguard-dusky.vercel.app"; // public demo backend: no install, nothing stored
const NG_DASHBOARD = "http://localhost:8501";

const NG_DEFAULTS = {
  enabled: true,
  age: 10,
  strictMode: false,       // true: block the page when the backend cannot be reached
  hideUntilChecked: true,  // true: keep the page hidden until the verdict arrives
  server: NG_LOCAL,        // NG_LOCAL (your computer) or NG_HOSTED (public demo)
};

// Only the two known backends are allowed (they are the only hosts in host_permissions).
function ngServer(settings) {
  return settings && settings.server === NG_HOSTED ? NG_HOSTED : NG_LOCAL;
}
