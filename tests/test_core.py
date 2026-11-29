"""Tests that don't need LangGraph or Blender (run anywhere with: pytest -q)."""
import json
import os
import subprocess
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
os.environ["HARNESS_MODE"] = "dry_run"

from harness import compliance, compose, fake, shots as SH  # noqa: E402
from harness.loops.stop_rules import refine_decision, saturation_decision  # noqa: E402
from harness.memory.kg import KG  # noqa: E402
from harness.memory.store import MemoryStore  # noqa: E402
from harness.state import add_counts, append_or_reset, merge_dict, reset  # noqa: E402

CFG = {"excluded_categories": ["supplement"], "affiliate": {"disclosure_line": "As an Amazon Associate I earn from qualifying purchases."},
       "creator": {"channel_name": ""}, "mode": "dry_run", "output": {"fps": 30, "resolution": [1080, 1920]}}
PRODUCT = {"id": "B0SAMPLE01", "title": "Desk lamp", "category": "desk", "features": ["Touch control with 3 brightness levels"]}


def test_reducers():
    assert append_or_reset([1], [2]) == [1, 2]
    assert append_or_reset([1], reset([9])) == [9]
    assert merge_dict({"draft": {"s1": 1}}, {"draft": {"s2": 2}}) == {"draft": {"s1": 1, "s2": 2}}
    assert add_counts({"qa": 1}, {"qa": 1, "x": 2}) == {"qa": 2, "x": 2}


def test_refine_decision():
    assert refine_decision([8.5], 8, 3, 0.3)[0] == "accept"
    assert refine_decision([7.0], 8, 3, 0.3)[0] == "revise"
    assert refine_decision([7.0, 7.1, 7.2], 8, 3, 0.3)[0] == "give_up"  # plateau
    assert refine_decision([5, 6, 7, 7.5], 8, 3, 0.1)[0] == "give_up"   # max iters
    assert refine_decision([8.5], 8, 3, 0.3, floor_ok=False)[0] == "revise"


def test_saturation():
    assert saturation_decision(0.9, 1, 4, 0.1, 3)[0] == "continue"
    assert saturation_decision(0.05, 2, 4, 0.1, 3)[0] == "stop"
    assert saturation_decision(0.5, 4, 4, 0.1, 3)[0] == "stop"


def _fake_script():
    p = f'ASSIGNMENT_JSON: {json.dumps({"structure": "pov_situation", "hook_type": "relatable_pain", "emotion": "funny", "environment": "office_desk"})}\n' \
        f"PRODUCT_FACTS_JSON: {json.dumps(PRODUCT)}\nTARGET_SEC_JSON: 32"
    return fake.respond("script", p)


def test_fake_script_passes_precheck():
    s = _fake_script()
    assert compliance.precheck(s, PRODUCT, CFG) == []


def test_compliance_catches_price_and_bad_claims():
    s = _fake_script()
    s["beats"][1]["vo"] = "Only ₹299 today, limited time!"
    s["claims"] = [{"claim": "cures headaches", "fact_index": 5}]
    issues = compliance.precheck(s, PRODUCT, CFG)
    assert any("price" in i for i in issues) and any("urgency" in i for i in issues) and any("fact_index" in i for i in issues)


def test_shot_validation_and_errors():
    s = _fake_script()
    p = f"SCRIPT_JSON: {json.dumps(s)}\nALLOWED_JSON: {json.dumps(SH.allowed_summary())}"
    sl = fake.respond("shots", p)
    res = SH.validate(sl, (20, 45))
    assert res["floor_ok"], res["feedback"]
    sl["shots"][0]["camera"]["preset"] = "drone_fly"
    res = SH.validate(sl, (20, 45))
    assert not res["floor_ok"] and any("drone_fly" in e for e in res["feedback"])


def test_store_similarity(tmp_path):
    st = MemoryStore(tmp_path / "m.db")
    st.put(("scripts_history",), "a", {"summary": "lamp saves late night study"}, text="lamp saves late night study session")
    st.put(("scripts_history",), "b", {"summary": "kettle boils"}, text="kettle boils water fast kitchen")
    sim, key = st.max_similarity(("scripts_history",), "late night study lamp")
    assert key == "a" and sim > 0.3


def test_kg_winning(tmp_path):
    kg = KG(tmp_path / "kg.db")
    for i in range(4):
        kg.add_format_record({"video_id": f"v{i}", "structure": "pov_situation" if i % 2 else "before_after",
                              "hook_type": "relatable_pain", "views_per_day": 1000 * (i + 1), "age_days": 1})
    w = kg.winning("USES", 14)
    assert {r["key"] for r in w} == {"pov_situation", "before_after"}


@pytest.mark.skipif(subprocess.run(["which", "ffmpeg"], capture_output=True).returncode != 0, reason="ffmpeg missing")
def test_placeholder_render_and_compose(tmp_path):
    from harness import render

    cfg = {"output": {"resolution": [1080, 1920], "fps": 30}, "blender": {"draft_scale": 50, "executable": "/nonexistent", "max_parallel": 1}}
    s = _fake_script()
    sl = fake.respond("shots", f"SCRIPT_JSON: {json.dumps(s)}\nALLOWED_JSON: {json.dumps(SH.allowed_summary())}")
    vids = []
    for shot in sl["shots"][:3]:
        r = render.render_shot(cfg, "x.json", shot, sl["environment"], tmp_path / shot["id"], "final", False)
        assert r["ok"] and r["placeholder"] and Path(r["video"]).exists()
        vids.append(r["video"])
    total = sl["shots"][2]["t"][1]
    v = compose.concat_shots(vids, tmp_path, (1080, 1920), 30)
    vo = compose.build_vo([], total, tmp_path / "vo.wav")
    ass = tmp_path / "captions.ass"
    compose.write_ass(sl["shots"][:3], "Ad · Affiliate link", total, ass)
    out = compose.final_mux(tmp_path, v, vo, ass, None, total)
    assert out.exists() and out.stat().st_size > 10_000
