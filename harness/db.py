"""SQLite operational DB: products, shortlist, our videos, metrics, format weights, caches."""
from __future__ import annotations

import json
import sqlite3
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()

SCHEMA = """
CREATE TABLE IF NOT EXISTS products (id TEXT PRIMARY KEY, data TEXT, last_used REAL);
CREATE TABLE IF NOT EXISTS shortlist (id TEXT, score REAL, breakdown TEXT, created REAL);
CREATE TABLE IF NOT EXISTS our_videos (
  run_id TEXT PRIMARY KEY, product_id TEXT, structure TEXT, hook_type TEXT, emotion TEXT,
  environment TEXT, language TEXT, tracking_id TEXT, prompt_version TEXT, critic_scores TEXT,
  yt_video_id TEXT, published_at REAL, metrics TEXT, status TEXT);
CREATE TABLE IF NOT EXISTS format_records (video_id TEXT, prompt_version TEXT, data TEXT, ts REAL,
  PRIMARY KEY (video_id, prompt_version));
CREATE TABLE IF NOT EXISTS transcripts (video_id TEXT PRIMARY KEY, text TEXT, status TEXT, fetched REAL);
CREATE TABLE IF NOT EXISTS weights (key TEXT PRIMARY KEY, alpha REAL, beta REAL);
CREATE TABLE IF NOT EXISTS cache (key TEXT PRIMARY KEY, value TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS pending_approvals (run_id TEXT PRIMARY KEY, payload TEXT, ts REAL);
CREATE TABLE IF NOT EXISTS tracking_ids_used (tracking_id TEXT PRIMARY KEY, run_id TEXT);
CREATE TABLE IF NOT EXISTS yt_quota (day TEXT PRIMARY KEY, units INTEGER);
"""


class DB:
    def __init__(self, path: str | Path) -> None:
        self.path = str(path)
        self.conn = sqlite3.connect(self.path, check_same_thread=False, timeout=30)
        self.conn.row_factory = sqlite3.Row
        with _LOCK:
            self.conn.executescript(SCHEMA)
            self.conn.commit()

    def x(self, sql: str, args: tuple = ()) -> list[sqlite3.Row]:
        with _LOCK:
            cur = self.conn.execute(sql, args)
            rows = cur.fetchall()
            self.conn.commit()
            return rows

    # cache (node result caching keyed by input + prompt version)
    def cache_get(self, key: str, ttl: float | None = None):
        rows = self.x("SELECT value, ts FROM cache WHERE key=?", (key,))
        if not rows:
            return None
        if ttl and time.time() - rows[0]["ts"] > ttl:
            return None
        return json.loads(rows[0]["value"])

    def cache_put(self, key: str, value) -> None:
        self.x("INSERT OR REPLACE INTO cache VALUES (?,?,?)", (key, json.dumps(value), time.time()))

    # YouTube quota (resets daily, Pacific time on Google's side; we approximate with UTC day)
    def yt_units_today(self) -> int:
        day = time.strftime("%Y-%m-%d", time.gmtime())
        r = self.x("SELECT units FROM yt_quota WHERE day=?", (day,))
        return r[0]["units"] if r else 0

    def yt_charge(self, units: int) -> None:
        day = time.strftime("%Y-%m-%d", time.gmtime())
        self.x("INSERT INTO yt_quota VALUES (?,?) ON CONFLICT(day) DO UPDATE SET units=units+?", (day, units, units))

    # bandit weights
    def weight(self, key: str) -> tuple[float, float]:
        r = self.x("SELECT alpha, beta FROM weights WHERE key=?", (key,))
        return (r[0]["alpha"], r[0]["beta"]) if r else (1.0, 1.0)

    def update_weight(self, key: str, reward: float) -> None:
        a, b = self.weight(key)
        self.x("INSERT OR REPLACE INTO weights VALUES (?,?,?)", (key, a + reward, b + (1 - reward)))


def open_db(cfg: dict) -> DB:
    return DB(Path(cfg["paths"]["data"]) / "harness.db")
