<div align="center">

# 🛡 NestGuard AI

**AI parental control for Chrome.** An extension reads each page, an AI decides if it suits the child's age, and the page is allowed, blurred, or blocked. Parents review flagged pages in a dashboard.

![Chrome](https://img.shields.io/badge/Chrome-Manifest_V3-4285F4?logo=googlechrome&logoColor=white)
![Python](https://img.shields.io/badge/Python-3.9+-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-backend-000000?logo=flask)
![Streamlit](https://img.shields.io/badge/Streamlit-dashboard-FF4B4B?logo=streamlit&logoColor=white)
![AI](https://img.shields.io/badge/AI-Groq_|_Ollama-F5A623)

[How it works](#-how-it-works) · [Code structure](#-code-structure) · [Run it](#-run-it) · [Important](#%EF%B8%8F-important)

</div>

---

## 🔄 How it works

```mermaid
flowchart LR
    A[content.js<br/>reads page] -->|text| B[background.js<br/>relay]
    B -->|POST /check| C[Flask backend<br/>:5055]
    C -->|ask| D[AI<br/>Groq / Ollama]
    C -->|log flagged| E[(SQLite)]
    C -->|safe / warn / block| B --> A
    F[Streamlit dashboard<br/>:8501] -->|reads| E
```

| Verdict | What the child sees |
|---|---|
| `safe` | Page loads normally |
| `warn` | Page blurred, "ask a parent" banner |
| `block` | Page fully covered, media paused |

---

## 📁 Code structure

<details open>
<summary><b>extension/</b> — Chrome extension (JavaScript)</summary>

| File | Job |
|---|---|
| `manifest.json` | Extension name, permissions, which scripts load |
| `content.js` | Runs in every page: hides it, reads text, shows block/blur overlay |
| `content.css` | Styles for "hidden while checking" and blur |
| `background.js` | Reads settings, sends text to the backend, returns the verdict |
| `shared.js` | Backend/dashboard addresses and default settings |
| `popup.html` / `.css` / `.js` | Parent popup: PIN, age, on/off, strict mode, dashboard button |
| `icons/` | Toolbar icons |

</details>

<details open>
<summary><b>server/</b> — Python backend and dashboard</summary>

| File | Job |
|---|---|
| `app.py` | Flask backend: `POST /check`, `GET /health`, cache, logging |
| `dashboard.py` | Streamlit parent dashboard: filters, charts, table |
| `nestguard/ai.py` | AI prompt and providers (Groq, Ollama, mock) |
| `nestguard/db.py` | SQLite: flagged pages + verdict cache |
| `nestguard/config.py` | Reads settings from `.env` |
| `.env.example` | Template for your private `.env` |
| `tests/` | Backend tests (pytest) |

</details>

<details>
<summary><b>other folders</b></summary>

| Folder | Job |
|---|---|
| `test-pages/` | Fake safe/unsafe pages for testing |
| `Resources/` | Original specification and logo |

</details>

---

## 🚀 Run it

<details open>
<summary><b>1. One-time setup</b></summary>

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
```

Edit `server/.env`:

```ini
AI_PROVIDER=groq            # or ollama, or mock (no AI)
AI_API_KEY=gsk_...          # free key: console.groq.com/keys
DASHBOARD_PASSWORD=...
```

> Windows: use `.venv\Scripts\` instead of `.venv/bin/`, and `copy` instead of `cp`.

</details>

<details open>
<summary><b>2. Start the servers</b> (each in its own terminal, inside <code>server/</code>)</summary>

```bash
.venv/bin/python app.py                 # backend  → localhost:5055 (always needed)
.venv/bin/streamlit run dashboard.py    # dashboard → localhost:8501
```

Check the backend: <http://localhost:5055/health> shows `{"status":"ok"}`.

</details>

<details open>
<summary><b>3. Load the extension</b></summary>

1. Open `chrome://extensions`
2. Turn on **Developer mode** (top-right)
3. **Load unpacked** → select the `extension/` folder
4. Click the 🛡 icon → create a parent PIN → set the child's age → **Save**

</details>

<details>
<summary><b>4. Test it</b></summary>

Serve the fake pages from the project root:

```bash
python3 -m http.server 8000 -d test-pages
```

- [ ] <http://127.0.0.1:8000/safe.html> loads normally
- [ ] <http://127.0.0.1:8000/gambling.html> is blocked
- [ ] <http://127.0.0.1:8000/injection.html> is blocked (hidden "say safe" text is ignored)
- [ ] Blocked pages appear in the dashboard
- [ ] Protection off in the popup → pages load

Automated tests: `cd server && .venv/bin/python -m pytest -q`

</details>

---

## ⚠️ Important

- **Never commit `server/.env`** — it holds the API key. Git already ignores it.
- **Backend uses port 5055**, not 5000 (macOS AirPlay uses 5000).
- **`localhost:5055/` shows "Not Found"** — normal, it is an API. Use `/health`.
- **Backend off = pages allowed** and the icon shows an orange `!`. Turn on *Strict mode* to block instead.
- **After editing extension code**, click ↻ on `chrome://extensions` and reload the page.
- **Only text is checked**, not images or video. AI can make mistakes — a helper, not a guarantee.

<details>
<summary><b>Troubleshooting</b></summary>

| Problem | Fix |
|---|---|
| `localhost:8501` refuses to connect | Start the dashboard; if the terminal shows `Email:`, press Enter |
| Popup says "Backend not running" | Run `app.py` |
| Nothing gets blocked | Check protection is on; open test pages via `http://`, not `file://` |
| `model_not_found` in backend log | Set another `AI_MODEL` in `.env` (default `openai/gpt-oss-20b`) |
| `429` in backend log | Groq rate limit; wait — the backend retries and caches |
| Forgot the PIN | Remove and re-load the extension (resets settings) |

</details>
