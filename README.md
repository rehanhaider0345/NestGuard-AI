# NestGuard AI

AI parental control for Chrome. The extension sends each page's text to a Python backend. An AI decides if the page is safe for the child, and the extension blocks or blurs unsafe pages. Parents see blocked pages in a dashboard.

## Files

- **`extension/manifest.json`**: extension settings and permissions
- **`extension/content.js`**: reads the page and blocks or blurs it
- **`extension/background.js`**: sends page text to the backend
- **`extension/popup.html`, `popup.js`**: parent settings (PIN, age, on/off)
- **`server/app.py`**: backend that asks the AI and logs blocked pages
- **`server/dashboard.py`**: parent dashboard
- **`server/nestguard/`**: AI, database, and config code
- **`server/.env`**: your API key and password (private)
- **`test-pages/`**: fake pages for testing
- **`extension/images/logo-mark.png`**: the official logo, used everywhere (built from `Resources/logo-flat.png`)
- **`scripts/make_assets.py`**: rebuilds the icons from the logo
- **`scripts/seed_demo.py`**: fills a demo database with fake activity

## How to run

1. **Setup (once)**
   ```bash
   cd server
   python3 -m venv .venv
   .venv/bin/pip install -r requirements.txt
   cp .env.example .env
   ```

2. **Add your key (once):** in `server/.env`, set `AI_API_KEY` and `DASHBOARD_PASSWORD`.

3. **Start the backend:**
   ```bash
   cd server
   .venv/bin/python app.py
   ```
4. **Start the dashboard** (in a new terminal), then open <http://localhost:8501>:
   ```bash
   cd server
   .venv/bin/streamlit run dashboard.py
   ```
5. **Load the extension (once):** in Chrome, open `chrome://extensions`, turn on Developer mode, click **Load unpacked**, and select the `extension/` folder.
6. **Test** (in a new terminal from the project folder), then open <http://127.0.0.1:8000/gambling.html>:
   ```bash
   python3 -m http.server 8000 -d test-pages
   ```

## Important

- Never share or commit `server/.env`.
- Keep the backend running, or pages will not be checked.
- The backend runs on port 5055.
- Only text is checked, not images or videos.
- After pulling updates, run `.venv/bin/pip install -r requirements.txt` again and reload the extension.
- For a demo with sample data, run `server/.venv/bin/python scripts/seed_demo.py` from the project folder, then start the dashboard with `DB_PATH=demo.db .venv/bin/streamlit run dashboard.py`.
