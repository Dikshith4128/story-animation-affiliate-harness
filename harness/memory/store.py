"""Long-term memory store (cross-run), modelled on LangGraph's BaseStore API
(namespaces, put/get/search) but persisted in SQLite with built-in similarity search
(hashed bag-of-words cosine — no embedding API needed). Swap for LangGraph PostgresStore
with real embeddings later without changing callers.

Namespaces used:
  ("formats",)          aggregated format patterns
  ("scripts_history",)  every published/approved script summary (novelty guard)
  ("learnings",)        dated lessons from learning + meta loops
  ("products",)         product facts + outcomes
  ("rejections",)       what the human rejected and why (creative loop must read this)
"""
from __future__ import annotations

import json
import re
import sqlite3
import threading
import time
import zlib
from pathlib import Path

import numpy as np

DIM = 4096
_LOCK = threading.Lock()


def _tokens(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Zऀ-෿]+", text.lower())
    return words + [f"{a}_{b}" for a, b in zip(words, words[1:])]


def embed(text: str) -> np.ndarray:
    v = np.zeros(DIM, dtype=np.float32)
    for t in _tokens(text):
        v[zlib.crc32(t.encode()) % DIM] += 1.0
    n = np.linalg.norm(v)
    return v / n if n else v


def similarity(a: str, b: str) -> float:
    return float(embed(a) @ embed(b))


class MemoryStore:
    def __init__(self, path: str | Path) -> None:
        self.conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30)
        with _LOCK:
            self.conn.execute(
                "CREATE TABLE IF NOT EXISTS items (ns TEXT, key TEXT, value TEXT, text TEXT, vec BLOB, "
                "updated REAL, PRIMARY KEY (ns, key))"
            )
            self.conn.commit()

    @staticmethod
    def _ns(namespace: tuple) -> str:
        return "/".join(namespace)

    def put(self, namespace: tuple, key: str, value: dict, text: str | None = None) -> None:
        text = text if text is not None else json.dumps(value, ensure_ascii=False)
        vec = embed(text).tobytes()
        with _LOCK:
            self.conn.execute(
                "INSERT OR REPLACE INTO items VALUES (?,?,?,?,?,?)",
                (self._ns(namespace), key, json.dumps(value, ensure_ascii=False), text, vec, time.time()),
            )
            self.conn.commit()

    def get(self, namespace: tuple, key: str) -> dict | None:
        with _LOCK:
            r = self.conn.execute("SELECT value FROM items WHERE ns=? AND key=?", (self._ns(namespace), key)).fetchone()
        return json.loads(r[0]) if r else None

    def search(self, namespace: tuple, query: str | None = None, limit: int = 10) -> list[dict]:
        with _LOCK:
            rows = self.conn.execute(
                "SELECT key, value, vec, updated FROM items WHERE ns=? ORDER BY updated DESC", (self._ns(namespace),)
            ).fetchall()
        items = [{"key": k, "value": json.loads(v), "updated": u, "_vec": vec} for k, v, vec, u in rows]
        if query:
            q = embed(query)
            for it in items:
                it["score"] = float(np.frombuffer(it["_vec"], dtype=np.float32) @ q)
            items.sort(key=lambda i: i["score"], reverse=True)
        for it in items:
            it.pop("_vec", None)
        return items[:limit]

    def max_similarity(self, namespace: tuple, text: str) -> tuple[float, str | None]:
        hits = self.search(namespace, text, limit=1)
        return (hits[0]["score"], hits[0]["key"]) if hits else (0.0, None)


def open_store(cfg: dict) -> MemoryStore:
    return MemoryStore(Path(cfg["paths"]["data"]) / "memory.db")
