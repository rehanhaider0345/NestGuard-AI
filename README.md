# NestGuard AI

AI-powered parental-control system: a thin Chrome extension (Manifest V3) that sends page text to a Python backend, which uses an LLM to decide whether the page is safe for a child. Blocked pages are logged and shown to parents in a Streamlit dashboard.

## Layout (tentative)

- `extension/` — Chrome extension (content script, background relay, popup)
- `server/` — Flask backend (`/check` endpoint, AI call, logging) and Streamlit dashboard
- `Resources/` — specification document and logo

Status: early setup. See `Resources/` for the full technical build document.
