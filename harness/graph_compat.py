"""Thin compatibility layer over LangGraph APIs whose parameter names have shifted
between versions (retry vs retry_policy, durability). Keeps graph code version-proof."""
from __future__ import annotations

import inspect
import sqlite3
from pathlib import Path


def default_retry():
    try:
        from langgraph.types import RetryPolicy

        return RetryPolicy(max_attempts=3, initial_interval=2.0, backoff_factor=2.0)
    except Exception:  # pragma: no cover
        return None


def add_node(builder, name: str, fn, retry=None, defer: bool = False) -> None:
    params = inspect.signature(builder.add_node).parameters
    kw = {}
    if retry is not None:
        if "retry_policy" in params:
            kw["retry_policy"] = retry
        elif "retry" in params:
            kw["retry"] = retry
    if defer and "defer" in params:
        kw["defer"] = True
    builder.add_node(name, fn, **kw)


def make_checkpointer(path: str | Path):
    try:
        from langgraph.checkpoint.sqlite import SqliteSaver

        return SqliteSaver(sqlite3.connect(str(path), check_same_thread=False))
    except ImportError:
        from langgraph.checkpoint.memory import InMemorySaver

        print("[warn] langgraph-checkpoint-sqlite not installed; using in-memory checkpoints (no resume).")
        return InMemorySaver()


def invoke(app, inp, config: dict, durability: str | None = None):
    if durability:
        try:
            return app.invoke(inp, config, durability=durability)
        except TypeError:
            pass
    return app.invoke(inp, config)
