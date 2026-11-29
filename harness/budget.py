"""Per-run budget metering. Nodes create a Meter, pass it to LLM/render calls,
and return {"budget": meter.delta} so parallel branches add up via the add_counts reducer."""
from __future__ import annotations

import threading


class Meter:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self.delta: dict[str, float] = {}

    def add(self, **kw: float) -> None:
        with self._lock:
            for k, v in kw.items():
                self.delta[k] = self.delta.get(k, 0) + v


def limits(cfg: dict) -> dict:
    b = cfg["budget"]
    return {
        "llm_calls": b["max_llm_calls_per_run"],
        "inr": b["max_inr_per_run"],
        "render_minutes": b["max_render_minutes_per_run"],
        "yt_units": cfg["research"]["youtube_daily_quota"],
    }


def remaining(cfg: dict, used: dict | None) -> dict:
    used = used or {}
    return {k: lim - used.get(k, 0) for k, lim in limits(cfg).items()}


def ok(cfg: dict, used: dict | None, *kinds: str) -> bool:
    rem = remaining(cfg, used)
    return all(rem.get(k, 1) > 0 for k in (kinds or rem.keys()))
