"""Graph state + reducers.

Everything in state is plain JSON (dicts/lists/str/numbers) so the checkpointer can
persist it. Big blobs (transcripts, renders) live on disk; state holds paths and summaries.

Reducers support a reset sentinel: return {"__reset__": value} to overwrite instead of merge
(needed inside loops, so each round starts fresh).
"""
from __future__ import annotations

from typing import Annotated, Any, TypedDict

RESET = "__reset__"


def reset(value: Any) -> dict:
    return {RESET: value}


def append_or_reset(left: list | None, right: Any) -> list:
    left = left or []
    if isinstance(right, dict) and RESET in right:
        return list(right[RESET])
    if right is None:
        return left
    if not isinstance(right, list):
        right = [right]
    return left + right


def merge_dict(left: dict | None, right: Any) -> dict:
    """Two-level deep merge (enough for renders={'draft': {...}, 'final': {...}})."""
    left = dict(left or {})
    if isinstance(right, dict) and RESET in right:
        return dict(right[RESET])
    for k, v in (right or {}).items():
        if isinstance(v, dict) and isinstance(left.get(k), dict):
            merged = dict(left[k])
            merged.update(v)
            left[k] = merged
        else:
            left[k] = v
    return left


def add_counts(left: dict | None, right: Any) -> dict:
    """Numeric increments (attempt counters, budget usage). Parallel-safe."""
    out = dict(left or {})
    if isinstance(right, dict) and RESET in right:
        return dict(right[RESET])
    for k, v in (right or {}).items():
        if isinstance(v, (int, float)) and isinstance(out.get(k, 0), (int, float)):
            out[k] = out.get(k, 0) + v
        else:
            out[k] = v
    return out


class ProductionState(TypedDict, total=False):
    run_id: str
    language: str
    product_id: str
    product: dict
    format_choices: list
    excluded_formats: Annotated[list, append_or_reset]
    script_candidates: Annotated[list, append_or_reset]
    script: dict
    loops: Annotated[dict, merge_dict]          # per-loop {history, best, best_score, feedback}
    attempts: Annotated[dict, add_counts]
    shot_list: dict
    shot_list_path: str
    renders: Annotated[dict, merge_dict]        # {"draft": {shot: info}, "final": {shot: info}}
    qa: dict
    shots_to_rebuild: list
    audio: dict
    final_video: str
    metadata: dict
    compliance: dict
    approval: dict
    published: dict
    budget: Annotated[dict, add_counts]
    errors: Annotated[list, append_or_reset]
    status: str


class ResearchState(TypedDict, total=False):
    research_id: str
    brief: dict
    queries: list
    round: int
    facts: Annotated[list, append_or_reset]     # raw facts from this round's workers
    known_ids: list                             # deduped video ids across rounds
    round_stats: Annotated[list, append_or_reset]
    leads: Annotated[list, append_or_reset]
    videos_to_analyze: list
    format_records: Annotated[list, append_or_reset]
    shortlist: list
    budget: Annotated[dict, add_counts]
    errors: Annotated[list, append_or_reset]
    status: str
