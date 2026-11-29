"""Generic refine loop: generator → evaluator → decision → (revise | accept | give_up).

Used for script revision and shot planning. Loop bookkeeping lives in state["loops"][name]:
  {"history": [scores], "best": artifact, "best_score": float, "feedback": [...], "decision": str}

The evaluator must return {"score": float, "floor_ok": bool, "feedback": [...], "artifact": ...}.
"""
from __future__ import annotations

from typing import Callable

from .. import budget as B
from ..graph_compat import add_node
from .stop_rules import refine_decision


def record_eval(state: dict, name: str, result: dict) -> dict:
    loop = dict((state.get("loops") or {}).get(name) or {})
    history = list(loop.get("history", [])) + [result["score"]]
    best_score = loop.get("best_score", float("-inf"))
    if result["score"] > best_score:
        loop["best"], loop["best_score"] = result["artifact"], result["score"]
    loop["history"] = history
    loop["feedback"] = result.get("feedback", [])
    loop["floor_ok"] = result.get("floor_ok", True)
    return loop


def add_refine_loop(builder, cfg: dict, name: str, generate: Callable, evaluate: Callable,
                    on_accept: str, on_give_up: str | None = None, retry=None) -> None:
    """Adds nodes `{name}_generate`, `{name}_evaluate` and a conditional edge after evaluate.

    Entry point is `{name}_evaluate` when the first artifact comes from elsewhere,
    or `{name}_generate` otherwise — wire the incoming edge yourself.
    On give_up the caller continues with loops[name]['best'] (best-so-far, not latest)."""
    lc = cfg["loops"][name]
    add_node(builder, f"{name}_generate", generate, retry=retry)
    add_node(builder, f"{name}_evaluate", evaluate, retry=retry)
    builder.add_edge(f"{name}_generate", f"{name}_evaluate")

    def decide(state: dict) -> str:
        loop = (state.get("loops") or {}).get(name) or {}
        decision, _reason = refine_decision(
            loop.get("history", []), lc["threshold"], lc["max_iters"], lc["plateau_delta"],
            floor_ok=loop.get("floor_ok", True), budget_ok=B.ok(cfg, state.get("budget"), "llm_calls", "inr"),
        )
        if decision == "revise":
            return f"{name}_generate"
        return on_accept if decision == "accept" else (on_give_up or on_accept)

    targets = sorted({f"{name}_generate", on_accept, on_give_up or on_accept})
    builder.add_conditional_edges(f"{name}_evaluate", decide, targets)
