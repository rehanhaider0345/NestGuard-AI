# NestGuard AI

AI parental control for Chrome. The extension sends each page's text to a Python backend. An AI decides if the page is safe for the child, and the extension blocks or blurs unsafe pages. Parents see blocked pages in a dashboard.

## Files

| File | What it does |
|---|---|
| `extension/manifest.json` | Extension settings and permissions |
| `extension/content.js` | Reads the page and blocks or blurs it |
| `extension/background.js` | Sends page text to the backend |
| `extension/popup.html`, `popup.js` | Parent settings: PIN, age, on/off |
| `server/app.py` | Backend: asks the AI and logs blocked pages |
| `server/dashboard.py` | Parent dashboard |
| `server/nestguard/` | AI, database, and config code |
| `server/.env` | Your API key and password (private) |
| `test-pages/` | Fake pages for testing |

## How to run

| Step | Command |
|---|---|
| 1. Setup (once) | `cd server`<br>`python3 -m venv .venv`<br>`.venv/bin/pip install -r requirements.txt`<br>`cp .env.example .env` |
| 2. Add your key (once) | In `server/.env`, set `AI_API_KEY` and `DASHBOARD_PASSWORD` |
| 3. Start backend | `cd server` then `.venv/bin/python app.py` |
| 4. Start dashboard | `cd server` then `.venv/bin/streamlit run dashboard.py`, then open <http://localhost:8501> |
| 5. Load extension (once) | Chrome → `chrome://extensions` → Developer mode → Load unpacked → `extension/` |
| 6. Test | `python3 -m http.server 8000 -d test-pages`, then open <http://127.0.0.1:8000/gambling.html> |

## Important

| Note |
|---|
| Never share or commit `server/.env`. |
| Keep the backend running, or pages will not be checked. |
| Backend runs on port 5055. |
| Only text is checked, not images or videos. |
