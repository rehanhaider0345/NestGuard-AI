# NestGuard AI

AI-powered parental control for Chrome. A thin Manifest V3 extension sends each page's text to a local Python backend. The backend asks an LLM whether the page suits the child's age, and the extension blocks, blurs, or allows the page. Parents review flagged pages in a Streamlit dashboard.

```
content.js ──message──▶ background.js ──fetch──▶ Flask /check (server/app.py)
    ▲                                                 │  ├─ verdict cache (SQLite)
    └──── block / blur / allow ◀──── verdict ◀────────┘  ├─ AI: Groq | Ollama | mock
                                                         └─ log flagged pages (SQLite)
popup ── "Open dashboard" ──▶ Streamlit (server/dashboard.py) ──reads──▶ SQLite
```

## Layout

| Path | Purpose |
| --- | --- |
| `extension/` | Chrome extension: content script, background relay, PIN-protected popup, icons |
| `server/app.py` | Flask backend: `POST /check`, `GET /health` |
| `server/nestguard/` | Config, AI providers, prompt, SQLite storage |
| `server/dashboard.py` | Password-protected parent dashboard |
| `server/tests/` | Backend tests (pytest) |
| `test-pages/` | Fake safe/unsafe pages for manual testing |
| `Resources/` | Original specification and logo |

## Setup

1. Python backend:
   ```bash
   cd server
   python3 -m venv .venv
   source .venv/bin/activate        # Windows: .venv\Scripts\activate
   pip install -r requirements-dev.txt
   cp .env.example .env             # then edit .env
   ```
   In `.env`, choose `AI_PROVIDER`:
   - `groq`: get a free key at console.groq.com and set `AI_API_KEY`.
   - `ollama`: install Ollama, then run `ollama pull llama3`.
   - `mock`: keyword matching only, no AI. Use it for offline demos.

   Also set `DASHBOARD_PASSWORD`.

2. Start the backend and the dashboard in two terminals, both inside `server/`:
   ```bash
   python app.py                    # http://localhost:5055
   streamlit run dashboard.py       # http://localhost:8501
   ```

3. Load the extension: open `chrome://extensions`, turn on Developer mode, click **Load unpacked**, and select `extension/`.

4. Click the toolbar icon, create a parent PIN, and set the child's age.

5. Optional: copy the extension ID from `chrome://extensions` into `EXTENSION_ID` in `.env`. The backend then accepts only that extension.

## Testing

```bash
cd server && python -m pytest -q
```

Manual check: serve the fake pages with `python3 -m http.server 8000 -d test-pages`, then open `http://127.0.0.1:8000/gambling.html`, `violence.html`, `injection.html` and `safe.html`.

## Behaviour notes

- **Verdicts:** `safe` allows the page. `warn` blurs it and shows a banner. `block` covers it fully and pauses media.
- **Hide until checked:** pages stay hidden until the verdict arrives, for at most 15 s.
- **Fail-open by default:** if the backend is down, pages load and the toolbar badge shows `!`. Strict mode blocks pages instead.
- **Cache:** verdicts are cached per URL and age for 24 h (`CACHE_TTL_HOURS`).
- **Access control:** only `chrome-extension://` origins may call `/check`, so websites cannot use it.

## Known limits

- Only text is checked. Images and video are not.
- Single-page apps that change the URL without reloading are checked only on the first load.
- A child with access to `chrome://extensions` can disable the extension. Real deployments need Chrome enterprise policy (force-install).
- AI filters can make mistakes. Treat NestGuard as a helper, not a guarantee.
