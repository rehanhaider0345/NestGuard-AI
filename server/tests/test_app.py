from dataclasses import replace

import pytest

from app import cache_key, create_app
from nestguard.ai import AIError, MockProvider, normalize_verdict
from nestguard.config import load_config


class CountingProvider(MockProvider):
    def __init__(self):
        self.calls = 0

    def classify(self, text, url, age):
        self.calls += 1
        return super().classify(text, url, age)


class FailingProvider:
    name = "failing"

    def classify(self, text, url, age):
        raise AIError("boom")


@pytest.fixture
def make_client(tmp_path):
    def _make(provider=None, **overrides):
        settings = {"db_path": tmp_path / "test.db", "extension_id": "", **overrides}
        cfg = replace(load_config(), **settings)
        app = create_app(cfg, provider or CountingProvider())
        return app.test_client(), app.config["NESTGUARD_DB"]
    return _make


def test_health(make_client):
    client, _ = make_client()
    assert client.get("/health").get_json()["status"] == "ok"


def test_safe_page_not_logged(make_client):
    client, db = make_client()
    res = client.post("/check", json={"text": "School homework help", "url": "https://edu.example/", "age": 10})
    assert res.get_json()["decision"] == "safe"
    assert db.events() == []


def test_blocked_page_logged(make_client):
    client, db = make_client()
    res = client.post("/check", json={"text": "Best online casino", "url": "https://bet.example/", "age": 10})
    body = res.get_json()
    assert body["decision"] == "block" and body["category"] == "gambling"
    events = db.events()
    assert len(events) == 1 and events[0]["domain"] == "bet.example"


def test_cache_skips_second_ai_call(make_client):
    provider = CountingProvider()
    client, _ = make_client(provider)
    payload = {"text": "casino", "url": "https://bet.example/#a", "age": 10}
    client.post("/check", json=payload)
    second = client.post("/check", json={**payload, "url": "https://bet.example/#b"}).get_json()
    assert provider.calls == 1 and second["cached"] is True


def test_live_recheck_not_answered_from_url_cache(make_client):
    provider = CountingProvider()
    client, _ = make_client(provider)
    url = "https://chat.example/"
    assert client.post("/check", json={"text": "Hello, how can I help?", "url": url}).get_json()["decision"] == "safe"
    live = client.post("/check", json={"text": "best online casino bonus", "url": url, "live": True}).get_json()
    assert live["decision"] == "block" and live["cached"] is False and provider.calls == 2
    again = client.post("/check", json={"text": "best online casino bonus", "url": url, "live": True}).get_json()
    assert again["cached"] is True and provider.calls == 2


def test_website_origin_rejected(make_client):
    client, _ = make_client()
    res = client.post("/check", json={"text": "x", "url": "https://a.example/"}, headers={"Origin": "https://evil.example"})
    assert res.status_code == 403


def test_extension_id_pinned(make_client):
    client, _ = make_client(extension_id="abc")
    ok = client.post("/check", json={"text": "x", "url": "u"}, headers={"Origin": "chrome-extension://abc"})
    bad = client.post("/check", json={"text": "x", "url": "u"}, headers={"Origin": "chrome-extension://zzz"})
    assert ok.status_code == 200 and bad.status_code == 403


def test_ai_error_returns_502(make_client):
    client, db = make_client(FailingProvider(), ai_fallback=False)
    res = client.post("/check", json={"text": "x", "url": "https://a.example/"})
    assert res.status_code == 502 and res.get_json()["decision"] == "error"
    assert db.events() == []


def test_bad_body(make_client):
    client, _ = make_client()
    assert client.post("/check", data="not json").status_code == 400


def test_cache_key_ignores_fragment_but_not_age():
    assert cache_key("https://a.example/p#x", 10) == cache_key("https://a.example/p#y", 10)
    assert cache_key("https://a.example/p", 10) != cache_key("https://a.example/p", 12)


@pytest.mark.parametrize("raw, decision, category", [
    ('{"decision":"BLOCK","category":"gambling","reason":"bets"}', "block", "gambling"),
    ('Sure! {"decision":"warn","category":"weird","reason":"r"}', "warn", "other"),
    ({"decision": "safe", "category": "adult"}, "safe", "none"),
])
def test_normalize_verdict(raw, decision, category):
    v = normalize_verdict(raw)
    assert (v["decision"], v["category"]) == (decision, category)


@pytest.mark.parametrize("raw", ["no json here", '{"decision":"maybe"}', "[1,2]"])
def test_normalize_verdict_rejects(raw):
    with pytest.raises(AIError):
        normalize_verdict(raw)


def test_stats_counts_checks(make_client):
    client, _ = make_client()
    client.post("/check", json={"text": "volcano facts", "url": "https://a.example/", "age": 10})
    client.post("/check", json={"text": "casino", "url": "https://b.example/", "age": 10})
    client.post("/check", json={"text": "casino", "url": "https://b.example/", "age": 10})  # cached
    stats = client.get("/stats").get_json()
    assert (stats["checked"], stats["safe"], stats["blocked"]) == (3, 1, 2)
    assert stats["last_flag"]["domain"] == "b.example"


def test_cached_block_is_logged_again(make_client):
    client, db = make_client()
    payload = {"text": "casino", "url": "https://bet.example/", "age": 10}
    client.post("/check", json=payload)
    client.post("/check", json=payload)
    assert len(db.events()) == 2
    stats = client.get("/stats").get_json()
    assert stats["blocked"] == len(db.events())


def test_delete_events(make_client):
    client, db = make_client()
    for site in ("a", "b", "c"):
        client.post("/check", json={"text": "casino", "url": f"https://{site}.example/", "age": 10})
    ids = [e["id"] for e in db.events()]
    assert db.delete_events(ids[:2]) == 2
    assert [e["id"] for e in db.events()] == ids[2:]
    assert db.delete_events([]) == 0


def test_ai_error_falls_back_to_keywords(make_client):
    client, db = make_client(FailingProvider())
    body = client.post("/check", json={"text": "online casino", "url": "https://bet.example/"}).get_json()
    assert body["decision"] == "block" and body["fallback"] is True
    assert len(db.events()) == 1
    safe = client.post("/check", json={"text": "volcano facts", "url": "https://edu.example/"}).get_json()
    assert safe["decision"] == "safe"


# ---------------------------------------------------------------- playground + demo mode

def test_playground_page(make_client):
    client, _ = make_client()
    res = client.get("/")
    assert res.status_code == 200 and b"See what the AI decides" in res.data
    assert "script-src 'self'" in res.headers["Content-Security-Policy"]
    assert res.headers["X-Frame-Options"] == "DENY"


def test_demo_check_returns_verdict_and_stores_nothing(make_client):
    client, db = make_client()
    res = client.post("/api/demo/check", json={"text": "Play poker at our casino and win the jackpot", "age": 9})
    body = res.get_json()
    assert res.status_code == 200
    assert body["decision"] == "block" and body["category"] == "gambling"
    assert body["age"] == 9 and "latency_ms" in body and body["fallback"] is False
    assert db.events() == []                      # text is never logged
    assert db.today_summary()["checked"] == 1     # only the counter moves


def test_demo_check_rejects_other_sites(make_client):
    client, _ = make_client()
    res = client.post("/api/demo/check", json={"text": "hello there"}, headers={"Origin": "https://evil.example"})
    assert res.status_code == 403


def test_demo_check_allows_same_origin(make_client):
    client, _ = make_client()
    res = client.post("/api/demo/check", json={"text": "hello there"}, headers={"Origin": "http://localhost"})
    assert res.status_code == 200


def test_demo_check_needs_text(make_client):
    client, _ = make_client()
    assert client.post("/api/demo/check", json={"text": " "}).status_code == 400
    assert client.post("/api/demo/check", data="nope").status_code == 400


def test_demo_check_uses_keyword_fallback(make_client):
    client, _ = make_client(provider=FailingProvider())
    body = client.post("/api/demo/check", json={"text": "best online casino bonus"}).get_json()
    assert body["decision"] == "block" and body["fallback"] is True


def test_demo_check_reports_ai_down_without_fallback(make_client):
    client, _ = make_client(provider=FailingProvider(), ai_fallback=False)
    assert client.post("/api/demo/check", json={"text": "best online casino bonus"}).status_code == 502


def test_demo_mode_never_logs_extension_checks(make_client):
    client, db = make_client(demo_mode=True)
    res = client.post("/check", json={"url": "https://casino.test", "text": "casino jackpot", "age": 10})
    assert res.get_json()["decision"] == "block"
    assert db.events() == []


def test_rate_limit(make_client):
    client, _ = make_client(rate_limit_per_min=2)
    codes = [client.post("/api/demo/check", json={"text": "hello there"}).status_code for _ in range(3)]
    assert codes == [200, 200, 429]


def test_health_reports_demo_mode(make_client):
    client, _ = make_client(demo_mode=True)
    assert client.get("/health").get_json()["demo_mode"] is True


def test_vercel_defaults(monkeypatch):
    monkeypatch.setenv("VERCEL", "1")
    monkeypatch.delenv("DB_PATH", raising=False)
    monkeypatch.delenv("DEMO_MODE", raising=False)
    cfg = load_config()
    assert str(cfg.db_path) == "/tmp/nestguard.db" and cfg.demo_mode is True


# ---------------------------------------------------------------- model refusals fail closed

class _Resp:
    def __init__(self, status, body):
        self.status_code, self._body = status, body
        self.ok = status < 400
        self.headers = {}
        self.text = str(body)

    def json(self):
        return self._body


def _groq(monkeypatch, response):
    import nestguard.ai as ai
    monkeypatch.setattr(ai.requests, "post", lambda *a, **k: response)
    cfg = replace(load_config(), ai_provider="groq", ai_api_key="gsk_test")
    return ai.OpenAICompatibleProvider(cfg)


def test_json_mode_refusal_is_blocked(monkeypatch):
    refusal = _Resp(400, {"error": {"code": "json_validate_failed",
                                    "failed_generation": "I'm sorry, but I can't help with that."}})
    verdict = _groq(monkeypatch, refusal).classify("buy drugs here", "", 12)
    assert verdict["decision"] == "block"


def test_plain_text_refusal_is_blocked(monkeypatch):
    reply = _Resp(200, {"choices": [{"message": {"content": "I cannot assist with that request."}}]})
    assert _groq(monkeypatch, reply).classify("x", "", 12)["decision"] == "block"


def test_other_bad_replies_still_raise(monkeypatch):
    bad = _Resp(200, {"choices": [{"message": {"content": "the weather is nice"}}]})
    with pytest.raises(AIError):
        _groq(monkeypatch, bad).classify("x", "", 12)


def test_keyword_fallback_catches_drug_sales():
    assert MockProvider().classify("party pills and weed online, discreet delivery", "", 12)["decision"] == "block"
