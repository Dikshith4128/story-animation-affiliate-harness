"""Deterministic fake LLM + fake data for dry-run mode.

Nodes embed context in prompts as lines like `SCRIPT_JSON: {...}`; the fakes parse those so
outputs are coherent end to end. Fake scores are designed to exercise the loops
(the first critique fails the threshold, a revision passes)."""
from __future__ import annotations

import hashlib
import json
import random
import re

HOOKS = ["curiosity_gap", "relatable_pain", "bold_true_claim", "visual_transformation", "makes_sense", "mini_mystery"]
STRUCTS = ["struggle_discovery_relief", "pov_situation", "before_after", "mini_drama_twist",
           "comedy_of_failure", "gift_moment", "satisfying_process"]


def ctx(prompt: str, key: str, default=None):
    m = re.search(rf"^{key}_JSON: (.*)$", prompt, re.M)
    if not m:
        return default
    try:
        return json.loads(m.group(1))
    except json.JSONDecodeError:
        return default


def rng(prompt: str) -> random.Random:
    return random.Random(int(hashlib.md5(prompt.encode()).hexdigest()[:8], 16))


def respond(task: str, prompt: str):
    fn = TASKS.get(task)
    if not fn:
        return {}
    return fn(prompt)


def _research_plan(p):
    seeds = ctx(p, "SEEDS", ["home gadgets"])
    return {"questions": ["Which products gained short-video attention in the last 14 days?",
                          "Which story formats carry product videos right now?",
                          "What non-product formats are audiences rewatching?"],
            "queries": [f"{s} shorts" for s in seeds][:6]}


def _gap(p):
    rnd = ctx(p, "ROUND", 1)
    if rnd >= 2:
        return {"unanswered": [], "contradictions": [], "leads": [], "new_queries": []}
    return {"unanswered": ["Formats for desk products are unclear"], "contradictions": [],
            "leads": [{"name": "cable organizer", "why": "appears in several viral desk videos"}],
            "new_queries": ["desk cable management shorts", "pov hostel room upgrade shorts"]}


def _format_extract(p):
    r = rng(p)
    return {"hook_text_paraphrase": "Starts mid-problem with a frustrated reaction",
            "hook_type": r.choice(HOOKS), "structure": r.choice(STRUCTS), "emotion": r.choice(["funny", "satisfying", "relief", "surprise"]),
            "words_per_sec": round(r.uniform(2.0, 3.2), 2), "cta_type": "link in description",
            "product_present": r.random() > 0.4, "product_name": None, "niche": "home",
            "top_comment_themes": ["relatable", "where to buy"], "why_it_worked": "Instant relatable pain, payoff in under 10 s."}


def _product_risk(p):
    r = rng(p)
    return {"demo_ability": round(r.uniform(0.55, 0.95), 2), "risk": "low", "risk_reasons": [],
            "reasons_against": ["Many similar videos exist"], "model_hint": r.choice(["box", "device", "cylinder"])}


def _script(p):
    a = ctx(p, "ASSIGNMENT", {})
    facts = ctx(p, "PRODUCT_FACTS", {})
    name = facts.get("short_name") or facts.get("title", "the gadget")[:30]
    feats = facts.get("features", ["it works"])
    length = ctx(p, "TARGET_SEC", 30)
    n = max(8, int(length / 3))
    step = length / n
    beats = []
    pools = {
        "struggle_discovery_relief": ["Every. Single. Day.", "Sound familiar?", "Then this showed up.", "No more chaos.", "Wait for it…", "Yep. That's it."],
        "pov_situation": ["POV: it's 2 AM again", "Your roommate is asleep", "You need light, not drama", "Tap. Dim. Done.", "Roommate still asleep", "Peace."],
        "before_after": ["Before: a sad desk", "Dark corners everywhere", "After: one small change", "Now look at it", "Same room, new mood", "Glow up complete."],
        "mini_drama_twist": ["Who left the light on?!", "Not me.", "Then who…?", "Oh. It turns itself down.", "Plot twist.", "Case closed."],
        "comedy_of_failure": ["Hack one: phone torch", "Arm cramp. Fail.", "Hack two: candle", "Smoke alarm. Fail.", "Hack three: the real fix", "Finally."],
        "gift_moment": ["Gift ideas? Panic.", "Socks again? No.", "Something they'll use daily", "Unboxing face:", "Instant favourite", "Nailed it."],
        "satisfying_process": ["Click.", "Soft glow.", "Brighter.", "Brightest.", "Fold. Pack. Go.", "Mmm."],
    }
    pool = pools.get(a.get("structure"), pools["struggle_discovery_relief"])
    lines = [(pool[0], "character struggles"), (pool[1], "close-up of the problem"), (pool[2], f"{name} appears"),
             (feats[0][:60], "product demo close-up"), (pool[3], "character reacts"), (pool[4], "product hero spin"),
             (pool[5], "character relaxed"), ("Link's below.", "final hero shot")]
    for i in range(n):
        vo, vis = lines[i % len(lines)]
        beats.append({"t": [round(i * step, 2), round((i + 1) * step, 2)], "visual": vis, "vo": vo, "caption": vo})
    return {"title_idea": f"{a.get('structure','story')} with {name}", "structure": a.get("structure", "pov_situation"),
            "hook_type": a.get("hook_type", "relatable_pain"), "emotion": a.get("emotion", "funny"),
            "environment": a.get("environment", "kitchen"), "hook": beats[0]["vo"], "beats": beats,
            "cta": "Link's in the description.", "claims": [{"claim": feats[0], "fact_index": 0}],
            "summary": f"A {a.get('emotion','funny')} {a.get('structure')} story where {name} solves a daily annoyance.", "rev": 0}


def _pairwise(p):
    return {"winner": "A" if rng(p).random() > 0.5 else "B", "reason": "Stronger first-second hook."}


def _critic(p):
    s = ctx(p, "SCRIPT", {})
    base = 7.4 + 0.7 * s.get("rev", 0)
    keys = ["hook", "relatable", "arc", "integration", "claims_supported", "visual_first", "novelty", "pacing", "cta_disclosure", "respectful"]
    scores = {k: round(min(10, base + (0.3 if i % 2 else -0.2)), 1) for i, k in enumerate(keys)}
    return {"scores": scores, "edits": [] if base >= 8 else [{"item": "hook", "edit": "Open on the product failing moment, not a reaction."}]}


def _revise(p):
    s = ctx(p, "SCRIPT", {})
    s["rev"] = s.get("rev", 0) + 1
    if s.get("beats"):
        s["beats"][0]["vo"] = s["beats"][0]["caption"] = "Not again…"
        s["hook"] = "Not again…"
    return s


def _shots(p):
    s = ctx(p, "SCRIPT", {})
    allowed = ctx(p, "ALLOWED", {})
    cams = allowed.get("cameras", ["static_medium"])
    env = s.get("environment", "kitchen")
    if env not in allowed.get("environments", [env]):
        env = allowed.get("environments", ["studio_white"])[0]
    shots = []
    beats = s.get("beats", [])
    for i, b in enumerate(beats):
        product_on = i >= 2
        actions = [{"actor": "c1", "anim": "frustrated_shake" if i < 2 else ("happy_jump" if i % 3 == 0 else "nod")}]
        if product_on:
            actions.append({"actor": "product", "anim": "pop_in" if i == 2 else ("spin_hero" if i == len(beats) - 1 else "sit")})
        blocking = {"c1": "left"}
        if product_on:
            blocking["product"] = "table"
        shots.append({"id": f"s{i+1}", "t": b["t"], "camera": {"preset": cams[i % len(cams)], "target": "product" if product_on else "c1"},
                      "blocking": blocking, "actions": actions, "caption": b["caption"], "vo": b["vo"]})
    return {"duration_sec": beats[-1]["t"][1] if beats else 20,
            "environment": {"preset": env, "lighting": "warm_evening", "palette": "warm"},
            "characters": [{"id": "c1", "outfit_color": [0.2, 0.45, 0.85]}],
            "product": {"model_hint": "device", "color": [0.08, 0.08, 0.1], "size_cm": 15}, "shots": shots}


def _qa(p):
    return {"pass": True, "issues": []}


def _metadata(p):
    facts = ctx(p, "PRODUCT_FACTS", {})
    name = facts.get("short_name") or facts.get("title", "this")[:40]
    return {"titles": [f"POV: {name} fixes your mornings", f"Why didn't I get {name} sooner?", f"{name}, but make it a story"],
            "description": f"A tiny daily problem, solved. Featuring {name}.", "hashtags": ["#shorts", "#3danimation", "#gadgets", "#relatable"],
            "pinned_comment": "Link is in the description 👇"}


TASKS = {"research_plan": _research_plan, "gap": _gap, "format_extract": _format_extract, "product_risk": _product_risk,
         "script": _script, "pairwise": _pairwise, "critic": _critic, "revise": _revise, "shots": _shots,
         "visual_qa": _qa, "metadata": _metadata}


# ── fake external data ─────────────────────────────────────────
def youtube_search(query: str, n: int) -> list[dict]:
    r = rng(query)
    out = []
    for i in range(n):
        vid = hashlib.md5(f"{query}{i}".encode()).hexdigest()[:11]
        views = int(r.lognormvariate(11, 1.3))
        age = r.randint(1, 28)
        out.append({"video_id": vid, "title": f"{query.title()} #{i+1}", "channel": f"creator{r.randint(1,40)}",
                    "views": views, "likes": int(views * r.uniform(0.02, 0.08)), "comments": int(views * 0.002),
                    "age_days": age, "views_per_day": round(views / age, 1), "duration_sec": r.randint(15, 60)})
    return out


def transcript(video_id: str) -> str:
    return "ugh not again every morning the same mess okay watch this wait what that actually works link below"
