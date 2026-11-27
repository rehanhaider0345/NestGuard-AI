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
