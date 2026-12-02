"""NestGuard AI backend.

- The extension POSTs page text to /check and gets a verdict back.
- The web playground at / lets anyone try the classifier (POST /api/demo/check).
"""
from __future__ import annotations

import hashlib
import logging
import os
import threading
import time
from collections import defaultdict, deque
from urllib.parse import urlsplit, urlunsplit

from flask import Flask, abort, jsonify, render_template, request

from nestguard.ai import AIError, MockProvider, Provider, make_provider
from nestguard.config import Config, load_config
from nestguard.db import Database

MAX_TEXT_CHARS = 4000
MIN_AGE, MAX_AGE, DEFAULT_AGE = 3, 17, 10

log = logging.getLogger("nestguard")


def cache_key(url: str, age: int, text: "str | None" = None) -> str:
    """Pages are cached by URL. Live re-checks (chat apps, feeds) also key on the text,
    because the same URL keeps showing new content."""
    parts = urlsplit(url)
    bare = urlunsplit((parts.scheme, parts.netloc, parts.path, parts.query, ""))  # drop #fragment
    extra = f"|{text}" if text is not None else ""
    return hashlib.sha256(f"{age}|{bare}{extra}".encode()).hexdigest()


def parse_age(value: object) -> int:
    try:
        age = int(value)
    except (TypeError, ValueError):
        return DEFAULT_AGE
    return max(MIN_AGE, min(MAX_AGE, age))


class RateLimiter:
    """Sliding-window limit per client IP (in memory, so per server instance)."""

    def __init__(self, limit: int, window_s: float = 60):
        self.limit, self.window = limit, window_s
        self.hits: dict[str, deque] = defaultdict(deque)
        self.lock = threading.Lock()

    def allow(self, key: str) -> bool:
        if self.limit <= 0:
            return True
        now = time.monotonic()
        with self.lock:
            q = self.hits[key]
            while q and now - q[0] > self.window:
                q.popleft()
            if len(q) >= self.limit:
                return False
            q.append(now)
            return True


def create_app(cfg: Config | None = None, provider: Provider | None = None) -> Flask:
    cfg = cfg or load_config()
    provider = provider or make_provider(cfg)
    db = Database(cfg.db_path)
    fallback = MockProvider() if cfg.ai_fallback and not isinstance(provider, MockProvider) else None
    limiter = RateLimiter(cfg.rate_limit_per_min)

    app = Flask(__name__)
    app.config["NESTGUARD_DB"] = db
    app.config["NESTGUARD_LIMITER"] = limiter
    app.config["MAX_CONTENT_LENGTH"] = 64 * 1024

    def client_ip() -> str:
        fwd = request.headers.get("X-Forwarded-For", "")
        return fwd.split(",")[0].strip() if fwd else (request.remote_addr or "unknown")

    def rate_limit() -> None:
        if not limiter.allow(client_ip()):
            abort(429)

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

    def same_origin_only() -> None:
        """The playground API only answers the playground page itself."""
        origin = request.headers.get("Origin")
        if origin is not None and urlsplit(origin).netloc != request.host:
            abort(403)

    def classify(text: str, url: str, age: int) -> dict:
        """Ask the AI; if it is unreachable, use the keyword filter (when enabled)."""
        try:
            return {**provider.classify(text, url, age), "fallback": False}
        except AIError as exc:
            log.warning("AI error for %s: %s", url or "playground", exc)
            if fallback is None:
                raise
            return {**fallback.classify(text, url, age), "fallback": True}

    def record(url: str, verdict: dict, age: int) -> None:
        db.record_check(verdict["decision"])
        if verdict["decision"] != "safe" and not cfg.demo_mode:
            db.log_event(url, verdict, age)  # the public demo never stores browsing history

    # ------------------------------------------------------------------ pages
    @app.get("/")
    def playground():
        return render_template("playground.html", provider=provider.name, demo_mode=cfg.demo_mode)

    @app.get("/health")
    def health():
        return jsonify({"status": "ok", "provider": provider.name, "demo_mode": cfg.demo_mode})

    # ------------------------------------------------------------- extension
    @app.get("/stats")
    def stats():
        check_origin()
        return jsonify(db.today_summary())

    @app.post("/check")
    def check():
        check_origin()
        rate_limit()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "expected a JSON body"}), 400

        url = str(data.get("url", ""))[:2000]
        text = str(data.get("text", ""))[:MAX_TEXT_CHARS]
        age = parse_age(data.get("age"))
        live = data.get("live") is True  # content that appeared after the page loaded
        key = cache_key(url, age, text if live else None)

        cached = db.cache_get(key, cfg.cache_ttl_hours) if url else None
        if cached:
            record(url, cached, age)  # repeat visits to flagged pages are logged too
            return jsonify({**cached, "cached": True})

        try:
            verdict = classify(text, url, age)
        except AIError:
            return jsonify({"decision": "error", "reason": "AI check failed"}), 502

        record(url, verdict, age)
        is_fallback = verdict.pop("fallback")
        if url and not is_fallback:  # keyword verdicts are not cached: retry the AI next time
            db.cache_put(key, verdict)
        return jsonify({**verdict, "cached": False, **({"fallback": True} if is_fallback else {})})

    # ------------------------------------------------------------ playground
    @app.post("/api/demo/check")
    def demo_check():
        same_origin_only()
        rate_limit()
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return jsonify({"error": "expected a JSON body"}), 400
        text = str(data.get("text", "")).strip()[:MAX_TEXT_CHARS]
        if len(text) < 3:
            return jsonify({"error": "Paste some page text first."}), 400
        age = parse_age(data.get("age"))

        started = time.perf_counter()
        try:
            verdict = classify(text, "", age)
        except AIError:
            return jsonify({"error": "The AI is unavailable right now. Please try again."}), 502
        db.record_check(verdict["decision"])  # counts only; the text is never stored
        return jsonify({**verdict, "age": age, "provider": provider.name,
                        "latency_ms": round((time.perf_counter() - started) * 1000)})

    # ---------------------------------------------------------------- errors
    @app.errorhandler(403)
    def forbidden(_):
        return jsonify({"error": "forbidden"}), 403

    @app.errorhandler(413)
    def too_large(_):
        return jsonify({"error": "request too large"}), 413

    @app.errorhandler(429)
    def too_many(_):
        return jsonify({"error": "Too many checks. Please wait a minute."}), 429

    @app.after_request
    def security_headers(resp):
        resp.headers.setdefault("X-Content-Type-Options", "nosniff")
        resp.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        if resp.mimetype == "text/html":
            resp.headers.setdefault("X-Frame-Options", "DENY")
            resp.headers.setdefault(
                "Content-Security-Policy",
                "default-src 'self'; style-src 'self' https://fonts.googleapis.com; "
                "font-src https://fonts.gstatic.com; img-src 'self' data:; script-src 'self'; "
                "connect-src 'self'; frame-ancestors 'none'; base-uri 'self'",
            )
        return resp

    return app


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
    application = create_app()
    port = int(os.environ.get("PORT", "5055"))  # not 5000: macOS AirPlay Receiver uses it
    log.info("NestGuard backend starting on http://localhost:%d", port)
    application.run(host="localhost", port=port)
