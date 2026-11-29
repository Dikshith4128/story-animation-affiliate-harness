"""Explicit stop rules. A loop without a stop rule, a budget and a plateau check is a bug."""
from __future__ import annotations


def refine_decision(history: list[float], threshold: float, max_iters: int, plateau_delta: float,
                    floor_ok: bool = True, budget_ok: bool = True) -> tuple[str, str]:
    """Returns ("accept" | "revise" | "give_up", reason).

    history: score per iteration (latest last).
    accept  → latest meets threshold and every rubric item is above its floor.
    give_up → out of iterations / budget / plateaued; caller takes best-so-far.
    """
    if not history:
        return "revise", "no score yet"
    latest = history[-1]
    if latest >= threshold and floor_ok:
        return "accept", f"score {latest:.2f} >= {threshold}"
    if not budget_ok:
        return "give_up", "budget exhausted"
    if len(history) >= max_iters + 1:
        return "give_up", f"max iterations ({max_iters}) reached"
    if len(history) >= 3 and (history[-1] - history[-3]) < plateau_delta:
        return "give_up", f"plateau: gain {history[-1] - history[-3]:.2f} < {plateau_delta} over 2 rounds"
    return "revise", f"score {latest:.2f} < {threshold}" + ("" if floor_ok else " (an item is below floor)")


def saturation_decision(new_ratio: float, round_idx: int, max_rounds: int, saturation_ratio: float,
                        unanswered: int, budget_ok: bool = True) -> tuple[str, str]:
    """Research loop: continue until new information dries up, not for a fixed count."""
    if not budget_ok:
        return "stop", "budget/quota exhausted"
    if round_idx >= max_rounds:
        return "stop", f"max rounds ({max_rounds})"
    if round_idx >= 2 and new_ratio < saturation_ratio:
        return "stop", f"saturated: only {new_ratio:.0%} new facts this round"
    if round_idx >= 2 and unanswered == 0:
        return "stop", "all questions answered"
    return "continue", f"{new_ratio:.0%} new facts, {unanswered} open questions"
