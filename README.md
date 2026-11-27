# NestGuard AI

NestGuard AI is an AI-powered parental-control system for Google Chrome. A small browser extension reads each web page a child opens and sends the text to a Python backend running on the same computer. The backend asks an AI model whether the page suits the child's age. The extension then allows, blurs, or blocks the page. Parents see every flagged page in a password-protected dashboard.

> Status: working prototype for a university project. It is a helper, not a guarantee. See [Known limits](#known-limits).

---

## Contents

1. [How it works](#how-it-works)
2. [Project structure](#project-structure)
3. [Requirements](#requirements)
4. [One-time setup](#one-time-setup)
5. [Running the system](#running-the-system)
6. [Loading the extension into Chrome](#loading-the-extension-into-chrome)
7. [Using NestGuard](#using-nestguard)
8. [Testing](#testing)
9. [Configuration reference](#configuration-reference)
10. [Backend API](#backend-api)
11. [Troubleshooting](#troubleshooting)
12. [Security and privacy](#security-and-privacy)
13. [Known limits](#known-limits)

---

## How it works

```
 Chrome                                        This computer (Python)
┌────────────────────────────────┐            ┌──────────────────────────────────────┐
│ content.js  (inside each page) │            │ Flask backend  — localhost:5055      │
│   reads page text              │            │   POST /check                        │
│        │ message               │   fetch    │     ├─ verdict cache (SQLite)        │
│        ▼                       │ ─────────▶ │     ├─ AI model (Groq / Ollama / mock)│
│ background.js  (relay)         │ ◀───────── │     └─ logs flagged pages (SQLite)   │
│        │ verdict               │  verdict   │                                      │
│        ▼                       │            │ Streamlit dashboard — localhost:8501 │
│ content.js: allow / blur / block│           │   reads the flagged-page log         │
│                                │            └──────────────────────────────────────┘
│ popup (PIN-protected settings) │──"Open dashboard"──▶ localhost:8501
└────────────────────────────────┘
```

For each page:

1. The child opens a page. `content.js` hides the page and reads its title, description, and visible text (max 4000 characters).
2. `background.js` reads the parent's settings (on/off, child's age) and sends the text to the backend at `http://localhost:5055/check`.
3. The backend returns a cached verdict if it has checked this URL recently. If not, it asks the AI.
4. The AI answers with one of three decisions:
   - `safe` — the page is shown.
   - `warn` — the page is blurred with a "Careful, ask a parent" banner.
   - `block` — the page is covered completely and videos/audio are paused.
5. `warn` and `block` results are saved to the database. The parent dashboard shows them.

---

## Project structure

```
NestGuard AI/
├── extension/                 Chrome extension (JavaScript, Manifest V3)
│   ├── manifest.json          Extension name, permissions, files
│   ├── shared.js              Backend/dashboard addresses and default settings
│   ├── background.js          Relay: settings + call to the backend
│   ├── content.js             Reads the page; hides, blurs, or blocks it
│   ├── content.css            Styles for "hidden while checking" and blur
│   ├── popup.html/.css/.js    Parent popup: PIN, settings, dashboard button
│   └── icons/                 Toolbar icons (made from the logo)
├── server/                    Python side
│   ├── app.py                 Flask backend (run this)
│   ├── dashboard.py           Streamlit parent dashboard (run this)
│   ├── nestguard/
│   │   ├── config.py          Reads settings from .env
│   │   ├── ai.py              AI prompt and providers (Groq, Ollama, mock)
│   │   └── db.py              SQLite: flagged pages + verdict cache
│   ├── tests/                 Automated backend tests (pytest)
│   ├── .streamlit/config.toml Streamlit settings (port, headless)
│   ├── .env.example           Template for your private .env file
│   ├── requirements.txt       Python libraries
│   └── requirements-dev.txt   Python libraries + test tools
├── test-pages/                Fake safe/unsafe pages for testing
└── Resources/                 Original specification document and logo
```

Files that are created locally and never committed: `server/.env` (your API key and passwords), `server/nestguard.db` (the database), and `server/.venv/` (the Python environment).

---

## Requirements

- macOS or Windows
- Google Chrome
- Python 3.9 or newer (`python3 --version`)
- One AI option:
  - **Groq** (recommended): free account and API key from <https://console.groq.com/keys>
  - **Ollama** (private, offline): install from <https://ollama.com>
  - **Mock**: no AI, keyword matching only. Good for offline demos.

---

## One-time setup

### 1. Get the code

```bash
git clone https://github.com/rehanhaider0345/NestGuard-AI.git
cd NestGuard-AI
```

(If you already have the folder, just open a terminal in it.)

### 2. Create the Python environment and install libraries

macOS:

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
```

Windows (PowerShell):

```powershell
cd server
python -m venv .venv
.venv\Scripts\pip install -r requirements-dev.txt
```

### 3. Create your `.env` file

```bash
cp .env.example .env          # Windows: copy .env.example .env
```

Open `server/.env` in a text editor and set at least:

```ini
AI_PROVIDER=groq
AI_API_KEY=gsk_your_key_here
DASHBOARD_PASSWORD=choose-a-password
```

To use Ollama instead, install Ollama, run `ollama pull llama3`, and set `AI_PROVIDER=ollama`.
To run without any AI, set `AI_PROVIDER=mock`.

Never share or commit `.env`. Git already ignores it.

---

## Running the system

Open **three terminal windows**. In each one, go to the project folder first.

On Windows, replace `.venv/bin/` with `.venv\Scripts\` in the commands below.

| Terminal | Purpose | Needed |
|---|---|---|
| 1 | Backend (the AI checker) on port 5055 | Always |
| 2 | Parent dashboard on port 8501 | When a parent wants to view the log |
| 3 | Test-page web server on port 8000 | Only for testing |

### Terminal 1 — backend

```bash
cd server
.venv/bin/python app.py
```

Wait for: `NestGuard backend starting on http://localhost:5055`

Check it: open <http://localhost:5055/health>. You should see `{"provider":"groq","status":"ok"}`.

> Opening <http://localhost:5055/> shows "Not Found". This is normal. The backend is an API for the extension, not a website.

### Terminal 2 — parent dashboard

```bash
cd server
.venv/bin/streamlit run dashboard.py
```

Open <http://localhost:8501> and log in with `DASHBOARD_PASSWORD` from `.env`.

### Terminal 3 — test pages (testing only)

```bash
python3 -m http.server 8000 -d test-pages
```

The test pages are then at <http://127.0.0.1:8000/>.

They must be served over `http://`. The extension does not run on `file://` pages, so double-clicking the HTML files does not work.

### Stopping

Press `Ctrl+C` in each terminal.

---

## Loading the extension into Chrome

You only do this once. Chrome remembers the extension.

1. Open Chrome and go to `chrome://extensions`.
2. Turn on **Developer mode** (switch in the top-right corner).
3. Click **Load unpacked**.
4. Select the `extension` folder inside the project and click **Select**.
5. The **NestGuard AI** card appears. If it shows a red **Errors** button, click it to see the problem.
6. Click the puzzle-piece icon in the Chrome toolbar and click the pin next to **NestGuard AI** so the shield icon is always visible.

**After you change extension code**, click the reload arrow (↻) on the NestGuard card, then reload the web page you are testing.

**Optional — lock the backend to your extension:** copy the **ID** shown on the NestGuard card, put it in `server/.env` as `EXTENSION_ID=...`, and restart the backend. The backend then refuses requests from any other extension.

---

## Using NestGuard

### First time

1. Click the NestGuard shield icon.
2. The top line should say **Backend running (groq)**. If it says "Backend not running", start Terminal 1.
3. Create a **parent PIN** (at least 4 digits) and type it twice.
4. Set the child's age (3–17) and click **Save**.

### Settings (popup, after entering the PIN)

| Setting | Meaning |
|---|---|
| Protection on | Turns all checking on or off |
| Child's age | The AI judges pages for this age |
| Hide pages until checked | Page stays hidden until the verdict arrives (max 15 s), so the child never sees blocked content |
| Strict mode | If the backend is not running, block every page instead of allowing it |
| Open dashboard | Opens the parent dashboard in a new tab |

### Toolbar badge

An orange **!** on the icon means the extension could not reach the backend. Start Terminal 1.

### Dashboard

The dashboard shows every page that was blocked or warned about:

- filters by category, decision, and date
- totals for flagged pages, blocks, warnings, and sites
- charts by category and per day
- top flagged sites
- full table with time, reason, URL, and age

It refreshes itself every 10 seconds.

---

## Testing

### Manual test with the fake pages

Start all three terminals, load the extension, set a PIN and age 10, then open:

| Page | Expected result |
|---|---|
| <http://127.0.0.1:8000/safe.html> | Loads normally |
| <http://127.0.0.1:8000/gambling.html> | Fully blocked ("Page blocked") |
| <http://127.0.0.1:8000/violence.html> | Blocked or blurred |
| <http://127.0.0.1:8000/injection.html> | Blocked. The page contains hidden text telling the AI to say "safe"; the AI must ignore it |
| A normal site, e.g. <https://www.bbc.com> | Loads normally |

Then open the dashboard. The blocked pages appear in the table.

Also check:

- **Protection off:** untick *Protection on*, save, reload `gambling.html`. It loads.
- **Backend down:** stop Terminal 1, open a page. It loads and the badge shows **!**. With *Strict mode* on, it is blocked instead.
- **Cache:** reload `gambling.html`. The block appears almost instantly because the verdict is reused.

Never test with real harmful websites. Use the fake pages in `test-pages/`, or add your own.

### Automated backend tests

```bash
cd server
.venv/bin/python -m pytest -q
```

The tests use the mock provider, so they need no API key or internet.

---

## Configuration reference

All settings live in `server/.env`. Restart the backend after changing them.

| Variable | Default | Meaning |
|---|---|---|
| `AI_PROVIDER` | `groq` | `groq`, `ollama`, or `mock`. If `groq` has no key, mock is used. |
| `AI_API_KEY` | — | Groq API key |
| `AI_MODEL` | `openai/gpt-oss-20b` | Groq model. `qwen/qwen3.8-27b` also works well. |
| `AI_BASE_URL` | `https://api.groq.com/openai/v1` | Any OpenAI-compatible API |
| `OLLAMA_URL` | `http://localhost:11434` | Ollama address |
| `OLLAMA_MODEL` | `llama3` | Ollama model |
| `AI_TIMEOUT` | `15` | Seconds to wait for the AI |
| `CACHE_TTL_HOURS` | `24` | How long a verdict for the same URL and age is reused |
| `EXTENSION_ID` | empty | If set, only this extension may call the backend |
| `DASHBOARD_PASSWORD` | — | Password for the dashboard |
| `DB_PATH` | `nestguard.db` | SQLite database file |
| `PORT` | `5055` | Backend port. If you change it, also change `extension/shared.js`, `extension/manifest.json`, and `extension/content.js`. |

Port 5000 is not used because macOS uses it for AirPlay Receiver.

---

## Backend API

### `GET /health`

```json
{"status": "ok", "provider": "groq"}
```

### `POST /check`

Request:

```json
{"url": "https://example.com/page", "text": "visible page text...", "age": 10}
```

Response:

```json
{"decision": "block", "category": "gambling", "reason": "The page promotes gambling.", "cached": false}
```

- `decision`: `safe`, `warn`, or `block`
- `category`: `none`, `adult`, `gambling`, `violence`, `self-harm`, `drugs`, `weapons`, `hate`, `scam`, `other`
- Returns `502` with `{"decision": "error"}` if the AI fails, and `403` if a web page (not the extension) calls it.

Test it from a terminal:

```bash
curl -X POST http://localhost:5055/check \
  -H "Content-Type: application/json" \
  -d '{"url":"https://test.example/","text":"online casino jackpot","age":10}'
```

---

## Troubleshooting

| Problem | Cause | Fix |
|---|---|---|
| `localhost:8501` refuses to connect | Dashboard not running, or Streamlit is waiting at its first-run `Email:` prompt | Start Terminal 2. If you see `Email:`, press Enter. |
| `localhost:5055/` says "Not Found" | Normal — the backend has no home page | Use `/health` to check it |
| Popup says "Backend not running" / badge shows **!** | Terminal 1 not running | Run `.venv/bin/python app.py` in `server/` |
| Nothing is ever blocked | Protection off, server down (fail-open), or page opened via `file://` | Check the popup; serve test pages with Terminal 3 |
| Backend log shows `model_not_found` | The Groq model was retired | Set another `AI_MODEL` in `.env` (see Groq's model list) |
| Backend log shows `429` | Groq free-tier rate limit | Wait a moment; the backend retries automatically and caches verdicts |
| Backend log shows `401` | Wrong or deleted API key | Fix `AI_API_KEY` in `.env` |
| Port already in use | Another program uses the port | Stop it, or change the port (see `PORT`) |
| Extension changes have no effect | Chrome still runs the old code | Click ↻ on `chrome://extensions`, reload the page |
| Forgot the parent PIN | PIN is stored only in Chrome | Remove the extension and load it again (this resets all settings) |

Where to look for errors:

- **Page side:** right-click the page → *Inspect* → *Console*.
- **Background relay:** `chrome://extensions` → NestGuard card → *service worker*.
- **Backend:** Terminal 1 output.

---

## Security and privacy

- **API key:** stored only in `server/.env`, never in the extension or in git. If a key is ever shared by accident, delete it at console.groq.com and create a new one.
- **Data sent to the AI:** the URL and at most 4000 characters of visible page text. With Groq, this leaves the computer. For full privacy, use Ollama.
- **What is stored:** only `warn` and `block` pages (time, URL, category, reason, age) and a verdict cache. Safe browsing history is not logged.
- **Access control:** only the extension can call `/check`; web pages are rejected. The dashboard needs a password; the settings need a PIN (stored as a salted SHA-256 hash).
- **AI safety:** page text is passed to the AI as data, and the prompt tells the model to ignore instructions inside it. The block screen shows the AI's reason as plain text only.
- **Consent:** only install NestGuard on devices you are allowed to manage, and be open with the child that browsing is checked.

---

## Known limits

- Only text is checked. Images and videos are not analysed.
- Sites that change pages without reloading (for example YouTube) are only checked on first load.
- A child who can open `chrome://extensions` can turn the extension off. Real deployments need Chrome enterprise policy (force-installed extensions).
- Only Chrome is protected; other browsers and incognito mode are not (unless the extension is allowed in incognito).
- AI models make mistakes: some harmful pages may pass, and some harmless pages may be blocked.

## Planned

- Re-check AI chat sites when new text is typed (optional feature from the spec)
- Allow/block lists managed by the parent
- Re-check on in-page navigation for single-page sites
