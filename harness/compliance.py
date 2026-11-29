"""Compliance checks (pre-check on the script, hard gate before human approval).
Rules derive from Amazon Associates requirements, ASCI disclosure guidance and platform policies.
Programmatic on purpose: never trust an LLM to have included the disclosure."""
from __future__ import annotations

import re
from pathlib import Path

from .memory.store import similarity

BANNED = [
    (r"(₹|\brs\.?\s?\d|\binr\b|\$\s?\d|\bprice\b|\bcosts?\b)", "mentions price (prices change; never state them)"),
    (r"\b(\d+\s?%\s?off|discount|deal|sale|coupon|cashback)\b", "mentions deals/discounts/incentives"),
    (r"\b(limited time|only today|hurry|last chance|selling out)\b", "fake urgency"),
    (r"\b(#1|number one|best in the world|best ever|guaranteed?|100% safe)\b", "unverifiable superlative/guarantee"),
    (r"\b(cures?|heals?|weight loss|clinically proven|doctor recommended)\b", "health claim"),
    (r"\b(i bought|my review|real customer|honest review)\b", "implies a real testimonial"),
]


def text_of(script: dict) -> str:
    parts = [script.get("hook", ""), script.get("cta", "")]
    for b in script.get("beats", []):
        parts += [b.get("vo", ""), b.get("caption", "")]
    return " ".join(parts)


def check_claims(script: dict, product: dict) -> list[str]:
    issues = []
    feats = product.get("features", [])
    for c in script.get("claims", []):
        i = c.get("fact_index")
        if not isinstance(i, int) or not 0 <= i < len(feats):
            issues.append(f"claim '{c.get('claim','')[:60]}' cites missing fact_index {i}")
        elif similarity(c.get("claim", ""), feats[i]) < 0.15:
            issues.append(f"claim '{c.get('claim','')[:60]}' does not match fact #{i} '{feats[i][:60]}'")
    return issues


def precheck(script: dict, product: dict, cfg: dict) -> list[str]:
    issues = check_claims(script, product)
    txt = text_of(script).lower()
    for pat, why in BANNED:
        if re.search(pat, txt, re.I):
            issues.append(f"script {why}")
    cat = f"{product.get('category','')} {product.get('title','')}".lower()
    for ex in cfg["excluded_categories"]:
        if ex in cat:
            issues.append(f"product matches excluded category '{ex}'")
    return issues


def gate(state: dict, cfg: dict) -> dict:
    md = state.get("metadata", {}) or {}
    issues = []
    disc = cfg["affiliate"]["disclosure_line"]
    if disc not in md.get("youtube_description", ""):
        issues.append("YouTube description missing Associates disclosure line")
    if "#ad" not in md.get("youtube_description", "").lower():
        issues.append("YouTube description missing '#ad' label")
    if disc not in md.get("instagram_caption", ""):
        issues.append("Instagram caption missing disclosure line")
    tid = md.get("tracking_id", "")
    if not tid or tid == "YOURTAG-21":
        issues.append("no real tracking ID (add one to inbox/tracking_ids.txt or affiliate.default_tracking_id)")
    if f"tag={tid}" not in md.get("affiliate_url", ""):
        issues.append("affiliate URL missing tracking tag")
    if "amazon" in (cfg["creator"].get("channel_name") or "").lower():
        issues.append("channel name contains 'amazon' (not allowed for Associates)")
    fv = state.get("final_video")
    if not fv or not Path(fv).exists():
        issues.append("final video missing")
    issues += precheck(state.get("script", {}), state.get("product", {}), cfg)
    hard = [i for i in issues if "tracking ID" not in i or not _dry(cfg)]
    return {"pass": not hard, "issues": issues, "blocking": hard}


def _dry(cfg: dict) -> bool:
    return cfg.get("mode") != "live"
