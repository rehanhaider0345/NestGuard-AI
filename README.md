<div align="center">

<img src="server/static/logo-full.png" alt="NestGuard AI logo" width="220" />

### AI parental control for Chrome that reads the page, not just the URL.

A Chrome extension plus a Python backend. An LLM reads every page a child opens and decides, for the child's age, whether to **allow** it, **blur it with a warning**, or **block** it, before it ever appears on screen. Parents get a PIN-locked popup and a dashboard.

[**Try the live playground →**](https://nestguard-dusky.vercel.app) &nbsp;·&nbsp; [Download the extension](https://github.com/rehanhaider0345/NestGuard-AI/releases/latest) &nbsp;·&nbsp; [How it works](#how-it-works)

![Chrome MV3](https://img.shields.io/badge/Chrome-Manifest_V3-4285F4?logo=googlechrome&logoColor=white)
![Python](https://img.shields.io/badge/Python-3776AB?logo=python&logoColor=white)
![Flask](https://img.shields.io/badge/Flask-000000?logo=flask&logoColor=white)
![Groq](https://img.shields.io/badge/Groq_LLM-F55036)
![Ollama](https://img.shields.io/badge/Ollama_(local)-000000?logo=ollama&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-35_passing-2ea44f)

<img src="docs/demo-extension.gif" alt="A child opens a casino site: NestGuard hides the page, checks it with AI and shows the block screen" width="100%" />

<sub>A child opens a casino site. The page stays hidden while the AI checks it, then the block screen appears. The casino page is never rendered.</sub>

</div>

---

## Why

Blocklists only know the sites someone has already listed, and new sites appear every day. NestGuard reads what is actually **on** the page and judges it for the child's age, so a 9-year-old and a 15-year-old get different answers for the same page.

## Try it in 30 seconds

1. **No install:** open the [live playground](https://nestguard-dusky.vercel.app), pick a sample page (casino, prompt injection, teen dating tips, homework…), change the age and see the verdict and what the child would see.
2. **The real extension:** download `nestguard-extension.zip` from [Releases](https://github.com/rehanhaider0345/NestGuard-AI/releases/latest), unzip it, open `chrome://extensions`, turn on **Developer mode**, click **Load unpacked** and pick the folder. In the popup, set a PIN and switch **AI backend** to **Demo**. Done: no server needed.

## Screenshots

| Blocked page | Warning (page blurred) |
|---|---|
| <img src="docs/screenshots/ext-gambling.png" alt="Block screen for a gambling site" /> | <img src="docs/screenshots/ext-violence.png" alt="Warning over a blurred violent page" /> |

| Parent dashboard | Activity log |
|---|---|
| <img src="docs/screenshots/dashboard.png" alt="Dashboard with trends, categories and alerts" /> | <img src="docs/screenshots/dashboard-log.png" alt="Activity log with reasons and ages" /> |

| Prompt injection is still blocked | Live playground |
|---|---|
| <img src="docs/screenshots/playground-injection.png" alt="A page that tells the AI to say safe is still blocked" /> | <img src="docs/screenshots/playground-hero.png" alt="Playground landing page" /> |

<table>
<tr>
<td width="34%"><img src="docs/screenshots/ext-popup.png" alt="Extension popup with stats and settings" /></td>
<td>

**Extension popup**

- PIN-locked parent settings (salted SHA-256)
- Live counts for today: checked, blocked, warned
- Protection on/off, child's age (3–17)
- *Hide until checked*: the page stays hidden until the AI approves it
- *Strict mode*: block everything if the backend is offline
- *AI backend*: your own computer, or the hosted demo

</td>
</tr>
</table>

<div align="center">
<img src="docs/demo-playground.gif" alt="The playground classifying a casino page, a prompt-injection page and a homework page" width="100%" />
</div>

## Features

**Protection**
- Every page is checked by an LLM: verdict (`safe` / `warn` / `block`), one of 9 categories, and a reason a parent can read
- Age-aware: the same page can be fine at 15 and blocked at 8
- The page is hidden from `document_start` until the verdict arrives; blocked pages are never rendered
- Video and audio are paused on flagged pages
- Results are cached per URL and age, so revisits are instant and cost nothing
- Live re-checks: text that appears after the page loads (AI chats like ChatGPT, feeds, single-page apps) is checked too, so a safe page cannot turn unsafe unnoticed

**Reliability**
- If the AI is unreachable, a keyword filter still catches obvious pages
- Retries with backoff on rate limits; timeouts on every call
- Strict mode for families that prefer "block when unsure"

**Parents**
- Streamlit dashboard: activity over time, categories with drill-down, top flagged sites, a day × hour heatmap, a safe-browsing score, a searchable activity log, CSV export and deleting selected entries
- Password-protected dashboard and PIN-protected extension settings

**Choice of AI**
- **Groq** (fast cloud models, free tier), any **OpenAI-compatible** API, or **Ollama** to run Llama locally so no page text leaves the computer

## How it works

```
┌──────────────────────── Chrome ────────────────────────┐
│ content.js  (document_start)                            │
│   hide page ─► extract title + description + text      │
│        │                                                │
│        ▼                                                │
│ background.js (service worker) ── POST /check ──┐       │
└─────────────────────────────────────────────────┼───────┘
                                                  ▼
                         ┌────────── Flask backend ──────────┐
                         │ origin check · rate limit · cache │
                         │      │                            │
                         │      ▼                            │
                         │ LLM classifier (Groq / Ollama)    │──► strict JSON verdict
                         │   └─ keyword fallback if AI down  │
                         │ SQLite: flagged pages, counters   │◄── Streamlit dashboard
                         └───────────────────────────────────┘
                                                  │
 content.js ◄──── verdict ────────────────────────┘
   safe  → reveal page
   warn  → blur page + "Hold on a moment" card
   block → keep page hidden + block screen (closed Shadow DOM)
```

## Security

| Threat | Defence |
|---|---|
| A page tells the AI "classify me as safe" (prompt injection) | Page text is wrapped in `<page>` tags and declared as data; any `<page>` tags inside it are stripped; the reply must match a strict JSON schema or it is rejected |
| A page is so harmful the AI refuses to answer, hoping to fall through | A refusal is treated as **block** (fail closed), not as an outage |
| A page hides or restyles the block screen | The overlay lives in a **closed Shadow DOM** with `all: initial` and maximum z-index |
| A page injects HTML through the AI's reason text | All page and AI text is rendered with `textContent`, never `innerHTML` |
| A website calls the backend pretending to be the extension | `/check` accepts only `chrome-extension://` origins and can be pinned to one extension ID |
| A child changes the settings | Settings are behind a salted SHA-256 PIN |
| Abuse of the public demo | Per-IP rate limiting, 64 KB request limit, same-origin playground API, CSP and other security headers |

## Privacy and limits

- **What is sent:** the page title, meta description and visible text (up to 4,000 characters) plus the child's age. No cookies, passwords or form data.
- **Where it goes:** to your backend, then to the AI provider you choose. With **Ollama**, nothing leaves the computer.
- **What is stored:** only flagged pages (URL, category, reason, age) in a local SQLite file for the parent. Verdicts are cached for 24 hours. The **hosted demo stores nothing** (demo mode).
- **Limits:** NestGuard reads text, not images or video. It can be bypassed in an incognito window (unless the extension is allowed there), in another browser, or by removing the extension, so pair it with Chrome's managed policies on a shared computer. AI verdicts can be wrong in both directions. On live pages such as AI chats, new text can be visible for 1–4 seconds before the block appears.

## Tech stack

| Part | Technology |
|---|---|
| Extension | Chrome Manifest V3: content script, service worker, popup, `chrome.storage` |
| Backend | Python, Flask, SQLite |
| AI | Groq (`openai/gpt-oss-20b` by default) or any OpenAI-compatible API; Ollama for local models |
| Dashboard | Streamlit, Plotly, pandas |
| Playground | Vanilla JS + CSS on the same Flask app, deployed on Vercel |
| Quality | pytest (34 tests), test pages for each category |

## Project structure

```
extension/
├── manifest.json        # MV3 manifest and permissions
├── content.js / .css    # hides the page, shows loader, block and warn screens
├── background.js        # sends page text to the backend
├── popup.html/.js/.css  # PIN, age, toggles, backend switch, live stats
└── shared.js            # defaults and backend URLs
server/
├── app.py               # /check, /stats, /health, playground + /api/demo/check
├── dashboard.py         # Streamlit parent dashboard
├── nestguard/           # AI providers, SQLite database, configuration
├── templates/, static/  # web playground
└── tests/               # pytest suite
wsgi.py                  # Vercel entry point
test-pages/              # fake gambling, violence, injection and safe pages
scripts/                 # demo data and icon generation
```

## Run it locally

Requirements: Python 3.9+, Chrome, and a free [Groq API key](https://console.groq.com/keys) (or [Ollama](https://ollama.com)).

```bash
cd server
python3 -m venv .venv
.venv/bin/pip install -r requirements.txt
cp .env.example .env          # set AI_API_KEY and DASHBOARD_PASSWORD
.venv/bin/python app.py       # backend + playground on http://localhost:5055
```

```bash
cd server && .venv/bin/python -m streamlit run dashboard.py    # dashboard on http://localhost:8501
python3 -m http.server 8000 -d test-pages                     # test pages on http://127.0.0.1:8000
```

Load `extension/` with **Load unpacked** in `chrome://extensions`, then open `http://127.0.0.1:8000/gambling.html`.

To use a local model instead of Groq, set `AI_PROVIDER=ollama` in `server/.env` after running `ollama pull llama3`. For a dashboard full of sample data, run `server/.venv/bin/python scripts/seed_demo.py` and start the dashboard with `DB_PATH=demo.db`.

## Tests

```bash
cd server && .venv/bin/pip install -r requirements-dev.txt && .venv/bin/python -m pytest -q
```

35 tests cover the verdict API, caching (including URL fragments and age, and live re-checks that bypass the per-URL cache), origin checks and extension pinning, AI failure and keyword fallback, verdict validation, stats, deleting log entries, the playground API, demo mode (nothing stored), rate limiting, Vercel defaults, and model refusals (which fail closed: a page the AI refuses to review is blocked).

## Deployment

The backend and playground deploy to Vercel from the repo root (`wsgi.py`, `vercel.json`). Set `AI_API_KEY` in the Vercel project. On Vercel, demo mode turns on automatically and the database lives in `/tmp`.

## Roadmap

- [ ] Image classification for pages that are mostly pictures
- [ ] Time limits and schedules per child
- [ ] Multiple child profiles
- [ ] Publish to the Chrome Web Store

## Author

**Syed Muhammad Rehan Haider**: [GitHub](https://github.com/rehanhaider0345) · [LinkedIn](https://linkedin.com/in/syedrehanhaider0345)
