"""Shot-list validation = the evaluator of the shot-planning refine loop.
The LLM never writes bpy code; it writes this JSON, and unknown presets are errors fed back to it."""
from __future__ import annotations

import json
from pathlib import Path

import jsonschema

from .config import ROOT

PRESETS = json.loads((ROOT / "blender" / "presets.json").read_text())
SCHEMA = json.loads((ROOT / "schemas" / "shot_list.schema.json").read_text())


def allowed_summary() -> dict:
    return {k: PRESETS[k] for k in ("environments", "lighting", "palettes", "cameras", "character_anims",
                                    "product_anims", "marks", "model_hints", "targets")}


def validate(shot_list: dict, target_len: tuple[float, float]) -> dict:
    """Returns {"score": 0..10, "floor_ok": bool, "feedback": [errors], "artifact": shot_list}."""
    errors: list[str] = []
    try:
        jsonschema.validate(shot_list, SCHEMA)
    except jsonschema.ValidationError as e:
        return {"score": 0.0, "floor_ok": False, "feedback": [f"schema: {e.message} at {list(e.path)}"], "artifact": shot_list}

    env = shot_list["environment"]
    for key, preset_key in (("preset", "environments"), ("lighting", "lighting"), ("palette", "palettes")):
        if env[key] not in PRESETS[preset_key]:
            errors.append(f"environment.{key} '{env[key]}' not in {PRESETS[preset_key]}")
    if shot_list["product"]["model_hint"] not in PRESETS["model_hints"]:
        errors.append(f"product.model_hint not in {PRESETS['model_hints']}")
    char_ids = {c["id"] for c in shot_list["characters"]}
    shots = shot_list["shots"]
    t_prev = 0.0
    product_visible = 0
    ids = set()
    for s in shots:
        sid = s["id"]
        if sid in ids:
            errors.append(f"duplicate shot id {sid}")
        ids.add(sid)
        t0, t1 = s["t"]
        if abs(t0 - t_prev) > 0.05:
            errors.append(f"{sid}: starts at {t0}, expected {t_prev:.2f} (shots must be contiguous)")
        dur = t1 - t0
        if not 1.0 <= dur <= 5.0:
            errors.append(f"{sid}: duration {dur:.2f}s outside 1.0-5.0s")
        t_prev = t1
        if s["camera"]["preset"] not in PRESETS["cameras"]:
            errors.append(f"{sid}: camera '{s['camera']['preset']}' not allowed")
        tgt = s["camera"].get("target", "scene")
        if tgt not in PRESETS["targets"]:
            errors.append(f"{sid}: camera target '{tgt}' not allowed")
        for actor, mark in s["blocking"].items():
            if mark not in PRESETS["marks"]:
                errors.append(f"{sid}: mark '{mark}' for {actor} not allowed")
            if actor not in char_ids and actor != "product":
                errors.append(f"{sid}: actor '{actor}' not declared in characters")
        p_anim = "hidden"
        for a in s["actions"]:
            if a["actor"] == "product":
                p_anim = a["anim"]
                if a["anim"] not in PRESETS["product_anims"]:
                    errors.append(f"{sid}: product anim '{a['anim']}' not allowed")
            elif a["anim"] not in PRESETS["character_anims"]:
                errors.append(f"{sid}: character anim '{a['anim']}' not allowed")
            elif a["actor"] not in s["blocking"]:
                errors.append(f"{sid}: {a['actor']} acts but has no blocking mark")
        if "product" in s["blocking"] and p_anim != "hidden":
            product_visible += 1
    total = t_prev
    lo, hi = target_len
    if not (lo - 2 <= total <= hi + 2):
        errors.append(f"total duration {total:.1f}s outside target {lo}-{hi}s")
    if shots and product_visible / len(shots) < 0.4:
        errors.append(f"product visible in {product_visible}/{len(shots)} shots; needs >= 40%")
    last = shots[-1] if shots else {}
    if "product" not in last.get("blocking", {}):
        errors.append("product must be visible in the final shot")
    score = max(0.0, 10.0 - 1.5 * len(errors))
    return {"score": score, "floor_ok": not errors, "feedback": errors, "artifact": shot_list}


def save(shot_list: dict, cfg: dict, path: Path) -> None:
    sl = dict(shot_list)
    sl["fps"] = cfg["output"]["fps"]
    sl["resolution"] = cfg["output"]["resolution"]
    path.write_text(json.dumps(sl, indent=2), encoding="utf-8")
