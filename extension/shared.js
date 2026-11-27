// Settings shared by the background worker and the popup.
const NG_SERVER = "http://localhost:5055";
const NG_DASHBOARD = "http://localhost:8501";

const NG_DEFAULTS = {
  enabled: true,
  age: 10,
  strictMode: false,       // true: block the page when the backend cannot be reached
  hideUntilChecked: true,  // true: keep the page hidden until the verdict arrives
};
