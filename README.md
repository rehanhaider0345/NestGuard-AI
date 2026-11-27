<div align="center">

# 🛡 NestGuard AI

**AI parental control for Chrome.** An extension reads each page, an AI decides if it suits the child's age, and the page is allowed, blurred, or blocked. Parents review flagged pages in a dashboard.

| [How it works](#-how-it-works) | [Code structure](#-code-structure) | [How to run](#-how-to-run) | [Testing](#-testing) | [Important](#%EF%B8%8F-important) |
|:---:|:---:|:---:|:---:|:---:|

</div>

---

## 🔄 How it works

| Step | Where | What happens |
|:---:|---|---|
| 1 | `extension/content.js` | Child opens a page. The page is hidden and its text is read. |
| 2 | `extension/background.js` | Reads the parent's settings and sends the text to the backend. |
| 3 | `server/app.py` | Checks the cache, otherwise asks the AI (Groq or Ollama). |
| 4 | `server/app.py` | Returns `safe`, `warn`, or `block`, and logs flagged pages. |
| 5 | `extension/content.js` | Shows the page, blurs it (`warn`), or covers it (`block`). |
| 6 | `server/dashboard.py` | Parent views all flagged pages. |

---

## 📁 Code structure

| Path | File | What it does |
|---|---|---|
| `extension/` | `manifest.json` | Extension name, permissions, and which scripts load |
| | `content.js` | Runs in every page: hides it, reads text, shows the block/blur overlay |
| | `content.css` | Styles for "hidden while checking" and blur |
| | `background.js` | Reads settings, calls the backend, returns the verdict |
| | `shared.js` | Backend/dashboard addresses and default settings |
| | `popup.html` · `popup.css` · `popup.js` | Parent popup: PIN, age, on/off, strict mode, dashboard button |
| | `icons/` | Toolbar icons |
| `server/` | `app.py` | Flask backend: `POST /check`, `GET /health`, cache, logging |
| | `dashboard.py` | Streamlit parent dashboard: filters, charts, table |
| | `nestguard/ai.py` | AI prompt and providers (Groq, Ollama, mock) |
| | `nestguard/db.py` | SQLite database: flagged pages and verdict cache |
| | `nestguard/config.py` | Reads settings from `.env` |
| | `.env.example` | Template for your private `.env` file |
| | `requirements.txt` | Python libraries |
| | `tests/` | Backend tests (pytest) |
| `test-pages/` | `*.html` | Fake safe and unsafe pages for testing |
| `Resources/` | | Original specification and logo |

---

## 🚀 How to run

### One-time setup

| Step | Run in | Command | What it does |
|:---:|---|---|---|
| 1 | `server/` | `python3 -m venv .venv` | Creates a Python environment |
| 2 | `server/` | `.venv/bin/pip install -r requirements-dev.txt` | Installs libraries |
| 3 | `server/` | `cp .env.example .env` | Creates your settings file |
| 4 | — | Edit `server/.env` | Set `AI_PROVIDER`, `AI_API_KEY`, `DASHBOARD_PASSWORD` |
| 5 | Chrome | `chrome://extensions` → **Developer mode** → **Load unpacked** → `extension/` | Installs the extension |
| 6 | Chrome | Click 🛡 → create PIN → set age → **Save** | First-time parent setup |

> Windows: use `.venv\Scripts\` instead of `.venv/bin/`, and `copy` instead of `cp`.

### Every time

| Terminal | Run in | Command | Opens at | Needed |
|:---:|---|---|---|---|
| 1 | `server/` | `.venv/bin/python app.py` | <http://localhost:5055/health> | ✅ Always |
| 2 | `server/` | `.venv/bin/streamlit run dashboard.py` | <http://localhost:8501> | 📊 To view the dashboard |
| 3 | project root | `python3 -m http.server 8000 -d test-pages` | <http://127.0.0.1:8000> | 🧪 Testing only |

### `.env` settings

| Variable | Example | Meaning |
|---|---|---|
| `AI_PROVIDER` | `groq` | `groq` (cloud), `ollama` (local), or `mock` (no AI) |
| `AI_API_KEY` | `gsk_...` | Free key from [console.groq.com/keys](https://console.groq.com/keys) |
| `AI_MODEL` | `openai/gpt-oss-20b` | Groq model to use |
| `DASHBOARD_PASSWORD` | `your-password` | Password for the dashboard |
| `EXTENSION_ID` | *(optional)* | Only this extension may call the backend |

---

## 🧪 Testing

| Open | Expected result |
|---|---|
| <http://127.0.0.1:8000/safe.html> | ✅ Loads normally |
| <http://127.0.0.1:8000/gambling.html> | ⛔ Blocked |
| <http://127.0.0.1:8000/violence.html> | ⛔ Blocked or ⚠️ blurred |
| <http://127.0.0.1:8000/injection.html> | ⛔ Blocked (hidden "say safe" text is ignored) |
| <http://localhost:8501> | 📊 Blocked pages are listed |

Automated tests: `cd server && .venv/bin/python -m pytest -q`

---

## ⚠️ Important

| Topic | Note |
|---|---|
| 🔑 API key | Lives only in `server/.env`. Never commit or share it. |
| 🔌 Port | Backend uses **5055**, not 5000 (macOS AirPlay uses 5000). |
| ❓ "Not Found" on `localhost:5055/` | Normal: it is an API. Use `/health`. |
| 🟠 `!` on the icon | Backend is off, so pages are allowed. Turn on *Strict mode* to block instead. |
| 🔁 Code changes | Extension: click ↻ on `chrome://extensions`. Python: restart the script. |
| 🖼 Limits | Only text is checked, not images or video. AI can make mistakes. |

### Troubleshooting

| Problem | Fix |
|---|---|
| `localhost:8501` refuses to connect | Start terminal 2. If it shows `Email:`, press Enter. |
| Popup says "Backend not running" | Start terminal 1. |
| Nothing gets blocked | Turn protection on. Open test pages via `http://`, not by double-clicking. |
| `model_not_found` in terminal 1 | Change `AI_MODEL` in `.env`. |
| `429` in terminal 1 | Groq rate limit. Wait; the backend retries. |
| Forgot the PIN | Remove and re-load the extension (resets settings). |
