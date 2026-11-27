"""NestGuard AI backend: the extension POSTs page text to /check and gets a verdict back."""
from __future__ import annotations

import hashlib
import logging
import os
from urllib.parse import urlsplit, urlunsplit

from flask import Flask, abort, jsonify, request

from nestguard.ai import AIError, MockProvider, Provider, make_provider
from nestguard.config import Config, load_config
from nestguard.db import Database

MAX_TEXT_CHARS = 4000
MIN_AGE, MAX_AGE, DEFAULT_AGE = 3, 17, 10

log = logging.getLogger("nestguard")


def cache_key(url: str, age: int) -> str:
    parts = urlsplit(url)
    bare = urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))  # drop #fragment
    return hashlib.sha256(f"{age}|{bare}".encode()).hexdigest()


def parse_age(value: object) -> int:
    try:
        age = int(value)
    except (TypeError, ValueError):
        return DEFAULT_AGE
    return max(MIN_AGE, min(MAX_AGE, age))


def create_app(cfg: Config | None = None, provider: Provider | None = None) -> Flask:
    cfg = cfg or load_config()
    provider = provider or make_provider(cfg)
    db = Database(cfg.db_path)
    fallback = MockProvider() if cfg.ai_fallback and not isinstance(provider, MockProvider) else None

    app = Flask(__name__)
    app.config["NESTGUARD_DB"] = db

    def check_origin() -> None:
        """Only our extension may call /check from a browser.

        Browsers always attach an Origin header to cross-origin POSTs, so a normal
        website cannot pretend to be the extension. Requests with no Origin come
        from local tools (curl, tests) and are allowed.
        """
        origin = request.headers.get("Origin")
        if origin is None:
            return
        if not origin.startswith("chrome-extension://"):
            abort(403)
        if cfg.extension_id and origin != f"chrome-extension://{cfg.extension_id}":
            abort(403)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "provider": provider.name})

    @app.get("/stats")
    def stats():
        check_origin()
        return jsonify(db.today_summary())

    @app.post("/check")
    def check():
        check_origin()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "expected a JSON body"}), 400

        url = str(data.get("url", ""))[:2000]
        text = str(data.get("text", ""))[:MAX_TEXT_CHARS]
        age = parse_age(data.get("age"))
        key = cache_key(url, age)

        cached = db.cache_get(key, cfg.cache_ttl_hours) if url else None
        if cached:
            db.record_check(cached["decision"])
            if cached["decision"] != "safe":
                db.log_event(url, cached, age)  # repeat visits to flagged pages are logged too
            return jsonify({**cached, "cached": True})

        try:
            verdict = provider.classify(text, url, age)
        except AIError as exc:
            log.warning("AI error for %s: %s", url, exc)
            if fallback is None:
                return jsonify({"decision": "error", "reason": "AI check failed"}), 502
            # AI unreachable: use the keyword filter so obvious pages are still caught.
            verdict = fallback.classify(text, url, age)
            db.record_check(verdict["decision"])
            if verdict["decision"] != "safe":
                db.log_event(url, verdict, age)
            return jsonify({**verdict, "cached": False, "fallback": True})  # not cached: retry the AI next time

        db.record_check(verdict["decision"])
        if url:
            db.cache_put(key, verdict)
        if verdict["decision"] != "safe":
            db.log_event(url, verdict, age)
        return jsonify({**verdict, "cached": False})

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    application = create_app()
    port = int(os.environ.get("PORT", "5055"))  # not 5000: macOS AirPlay Receiver uses it
    log.info("NestGuard backend starting on http://localhost:%d", port)
    application.run(host="localhost", port=port)
