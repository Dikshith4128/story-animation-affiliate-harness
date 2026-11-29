"""Trend seeds: config seed topics + your manual notes in inbox/trends/*.txt (one topic per line).

Instagram has no official API for reading other creators' Reels, so the harness never scrapes it.
Drop anything you notice (Reels links, topics, product names) into inbox/trends/ and it becomes signal.
Google Trends API is a gated alpha; if you get access, add a fetcher here."""
from __future__ import annotations

from pathlib import Path


def manual_notes(cfg: dict) -> list[str]:
    d = Path(cfg["paths"]["inbox"]) / "trends"
    d.mkdir(parents=True, exist_ok=True)
    notes = []
    for f in sorted(d.glob("*.txt")):
        notes += [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip() and not l.startswith("#")]
    return notes


def seeds(cfg: dict) -> list[str]:
    return list(dict.fromkeys(cfg["research"]["seed_topics"] + manual_notes(cfg)))
