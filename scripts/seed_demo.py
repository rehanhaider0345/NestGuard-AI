"""Fill a separate demo database with realistic fake activity for presentations.

Usage (from the project root):
    server/.venv/bin/python scripts/seed_demo.py            # writes server/demo.db
    cd server && DB_PATH=demo.db .venv/bin/streamlit run dashboard.py

Your real database (server/nestguard.db) is never touched.
"""
import random
import sqlite3
import sys
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "server"))
from nestguard.db import Database  # noqa: E402

SITES = {
    "gambling": [("lucky-spin-casino.test", "Promotes online casino games and real-money betting."),
                 ("bet365-odds.test", "Sports betting site with deposit bonuses.")],
    "adult": [("adult-videos.test", "Contains explicit adult content."),
              ("nsfw-gallery.test", "Explicit images not suitable for children.")],
    "violence": [("fight-clips.test", "Graphic street-fight videos with injuries."),
                 ("gore-news.test", "Detailed images of violent injuries.")],
    "weapons": [("diy-weapons.test", "Instructions for building weapons.")],
    "drugs": [("party-pills.test", "Promotes buying recreational drugs.")],
    "scam": [("free-robux-now.test", "Fake giveaway asking for account passwords.")],
    "hate": [("angry-forum.test", "Posts with hateful language toward groups.")],
    "self-harm": [("dark-thoughts.test", "Content that encourages self-harm.")],
}
WEIGHTS = {"gambling": 9, "adult": 7, "violence": 8, "scam": 6, "weapons": 3, "drugs": 3, "hate": 2, "self-harm": 1}


def main() -> None:
    path = ROOT / "server" / "demo.db"
    path.unlink(missing_ok=True)
    Database(path)  # create schema
    random.seed(7)
    now = datetime.now()
    events, stats = [], {}
    for days_ago in range(13, -1, -1):
        day = now - timedelta(days=days_ago)
        for hour in range(7, 23):
            if days_ago == 0 and hour > now.hour:
                break
            busy = 3.0 if 15 <= hour <= 21 else 1.0
            checks = int(random.gauss(14 * busy, 4))
            for _ in range(max(0, checks)):
                roll = random.random()
                decision = "block" if roll < 0.05 else "warn" if roll < 0.08 else "safe"
                stats[(day.strftime("%Y-%m-%d"), hour, decision)] = stats.get((day.strftime("%Y-%m-%d"), hour, decision), 0) + 1
                if decision != "safe":
                    cat = random.choices(list(WEIGHTS), weights=WEIGHTS.values())[0]
                    if decision == "warn" and cat not in ("violence", "scam", "hate"):
                        cat = random.choice(["violence", "scam", "hate"])
                    domain, reason = random.choice(SITES[cat])
                    t = day.replace(hour=hour, minute=random.randint(0, 59), second=random.randint(0, 59))
                    events.append((t.strftime("%Y-%m-%d %H:%M:%S"), f"https://{domain}/page{random.randint(1, 40)}",
                                   domain, decision, cat, reason, random.choice([9, 10, 11, 12])))
    with sqlite3.connect(path) as conn:
        conn.executemany("INSERT INTO events (time, url, domain, decision, category, reason, age) VALUES (?,?,?,?,?,?,?)", events)
        conn.executemany("INSERT INTO check_stats (day, hour, decision, n) VALUES (?,?,?,?)",
                         [(d, h, dec, n) for (d, h, dec), n in stats.items()])
    print(f"wrote {len(events)} flagged events and {sum(stats.values())} checks to {path}")


if __name__ == "__main__":
    main()
