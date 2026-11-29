"""Lightweight research knowledge graph in SQLite.

Nodes: Product, Category, Video, Creator, Format(structure), HookType, Emotion, OurVideo, TrendSignal
Edges: Video-USES->Format, Video-HOOK->HookType, Video-EMOTION->Emotion, Video-FEATURES->Product,
       Product-IN->Category, OurVideo-USES->Format, OurVideo-FEATURES->Product, TrendSignal-ABOUT->Product

Writers and scorers query it through typed functions only."""
from __future__ import annotations

import json
import math
import sqlite3
import threading
import time
from pathlib import Path

_LOCK = threading.Lock()


class KG:
    def __init__(self, path: str | Path) -> None:
        self.conn = sqlite3.connect(str(path), check_same_thread=False, timeout=30)
        with _LOCK:
            self.conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS nodes (id TEXT PRIMARY KEY, type TEXT, label TEXT, props TEXT, updated REAL);
                CREATE TABLE IF NOT EXISTS edges (src TEXT, rel TEXT, dst TEXT, props TEXT, ts REAL,
                    PRIMARY KEY (src, rel, dst));
                CREATE INDEX IF NOT EXISTS e_dst ON edges(dst);
                """
            )
            self.conn.commit()

    def node(self, type_: str, key: str, label: str | None = None, **props) -> str:
        nid = f"{type_}:{key}".lower()
        with _LOCK:
            self.conn.execute(
                "INSERT INTO nodes VALUES (?,?,?,?,?) ON CONFLICT(id) DO UPDATE SET props=excluded.props, updated=excluded.updated",
                (nid, type_, label or key, json.dumps(props), time.time()),
            )
            self.conn.commit()
        return nid

    def edge(self, src: str, rel: str, dst: str, ts: float | None = None, **props) -> None:
        with _LOCK:
            self.conn.execute(
                "INSERT OR REPLACE INTO edges VALUES (?,?,?,?,?)", (src, rel, dst, json.dumps(props), ts or time.time())
            )
            self.conn.commit()

    def add_format_record(self, rec: dict) -> None:
        v = self.node("Video", rec["video_id"], rec.get("title"), views=rec.get("views", 0),
                      views_per_day=rec.get("views_per_day", 0), niche=rec.get("niche"))
        ts = time.time() - 86400 * rec.get("age_days", 0)
        perf = {"views_per_day": rec.get("views_per_day", 0)}
        self.edge(v, "USES", self.node("Format", rec.get("structure", "other")), ts, **perf)
        self.edge(v, "HOOK", self.node("HookType", rec.get("hook_type", "other")), ts, **perf)
        self.edge(v, "EMOTION", self.node("Emotion", str(rec.get("emotion", "other"))), ts, **perf)
        if rec.get("channel"):
            self.edge(v, "BY", self.node("Creator", rec["channel"]), ts)
        if rec.get("product_name"):
            p = self.node("Product", rec["product_name"])
            self.edge(v, "FEATURES", p, ts, **perf)
            if rec.get("niche"):
                self.edge(p, "IN", self.node("Category", rec["niche"]), ts)

    def add_our_video(self, run_id: str, product_id: str, script: dict) -> None:
        o = self.node("OurVideo", run_id)
        self.edge(o, "USES", self.node("Format", script.get("structure", "other")))
        self.edge(o, "HOOK", self.node("HookType", script.get("hook_type", "other")))
        self.edge(o, "FEATURES", self.node("Product", product_id))

    # ── typed queries ──────────────────────────────────────────
    def winning(self, rel: str, days: int = 14, half_life_days: float = 14.0, niche: str | None = None) -> list[dict]:
        """Recency-weighted mean log(views/day) per target of `rel` (USES=structure, HOOK=hook type)."""
        since = time.time() - days * 86400
        q = ("SELECT e.dst, e.props, e.ts, n.props FROM edges e JOIN nodes n ON n.id = e.src "
             "WHERE e.rel=? AND e.src LIKE 'video:%' AND e.ts>=?")
        with _LOCK:
            rows = self.conn.execute(q, (rel, since)).fetchall()
        agg: dict[str, list[float]] = {}
        now = time.time()
        for dst, eprops, ts, nprops in rows:
            if niche and json.loads(nprops).get("niche") != niche:
                continue
            w = 0.5 ** ((now - ts) / 86400 / half_life_days)
            vpd = json.loads(eprops).get("views_per_day", 0)
            agg.setdefault(dst.split(":", 1)[1], []).append(w * math.log1p(vpd))
        out = [{"key": k, "score": sum(v) / len(v), "n": len(v)} for k, v in agg.items()]
        return sorted(out, key=lambda r: r["score"], reverse=True)

    def our_recent(self, rel: str, n: int = 5) -> list[str]:
        with _LOCK:
            rows = self.conn.execute(
                "SELECT dst FROM edges WHERE rel=? AND src LIKE 'ourvideo:%' ORDER BY ts DESC LIMIT ?", (rel, n)
            ).fetchall()
        return [r[0].split(":", 1)[1] for r in rows]

    def summary(self, days: int = 14) -> str:
        s = self.winning("USES", days)[:5]
        h = self.winning("HOOK", days)[:5]
        fmt = ", ".join(f"{r['key']}({r['n']})" for r in s) or "no data yet"
        hk = ", ".join(f"{r['key']}({r['n']})" for r in h) or "no data yet"
        return f"Winning structures last {days}d: {fmt}. Winning hooks: {hk}."


def open_kg(cfg: dict) -> KG:
    return KG(Path(cfg["paths"]["data"]) / "kg.db")
