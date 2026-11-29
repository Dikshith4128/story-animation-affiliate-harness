"""End-to-end dry-run of research_graph + production_graph (incl. approval interrupt/resume).

Uses real LangGraph when installed; otherwise a test-only shim (tests/_shim) so graph logic is still exercised."""
import os
import shutil
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
try:
    import langgraph.graph  # noqa: F401
    REAL = True
except ImportError:
    sys.path.insert(0, str(Path(__file__).parent / "_shim"))
    REAL = False

os.environ["HARNESS_MODE"] = "dry_run"


def _ctx(tmp_path):
    from harness.context import build_ctx

    cfg = yaml.safe_load((ROOT / "config.yaml").read_text())
    for k in ("data", "runs", "inbox", "reports"):
        cfg["paths"][k] = str(tmp_path / k)
    cfg["blender"]["executable"] = "/nonexistent/blender"  # force placeholder renders
    (tmp_path / "inbox" / "products").mkdir(parents=True)
    shutil.copy(ROOT / "inbox/products/SAMPLE_desk_lamp.yaml", tmp_path / "inbox/products/")
    (tmp_path / "inbox" / "tracking_ids.txt").write_text("demo-vid1-21\ndemo-vid2-21\n")
    p = tmp_path / "config.yaml"
    p.write_text(yaml.safe_dump(cfg))
    return build_ctx(str(p))


def _saver(ctx):
    from harness.graph_compat import make_checkpointer

    return make_checkpointer(Path(ctx.cfg["paths"]["data"]) / "cp.db")


def test_research_then_produce_then_approve(tmp_path):
    from harness.production import build_production_graph
    from harness.research import build_research_graph

    print("using", "real langgraph" if REAL else "test shim")
    ctx = _ctx(tmp_path)
    saver = _saver(ctx)

    r = build_research_graph(ctx, saver).invoke({"research_id": "r1"}, {"configurable": {"thread_id": "r1"}, "recursion_limit": 100})
    assert r["status"] == "done"
    assert len(r["round_stats"]) >= 2 and r["round_stats"][-1]["decision"] == "stop"  # saturation loop ran & stopped
    assert len(r["format_records"]) > 10
    assert r["shortlist"] and r["shortlist"][0]["id"] == "B0SAMPLE01"
    assert ctx.db.cache_get("format_priors")

    app = build_production_graph(ctx, saver)
    cfg = {"configurable": {"thread_id": "p1"}, "recursion_limit": 250}
    out = app.invoke({"run_id": "p1"}, cfg)
    hist = out["loops"]["script"]["history"]
    assert len(hist) >= 2 and hist[-1] >= 8.0, hist          # critic loop revised once then accepted
    assert out["loops"]["shots"]["history"][-1] >= 9.0
    assert Path(out["final_video"]).exists()
    assert app.get_state(cfg).next                            # paused at human approval
    assert ctx.db.x("SELECT run_id FROM pending_approvals")

    from langgraph.types import Command

    done = app.invoke(Command(resume={"action": "approve"}), cfg)
    assert done["status"] == "published", done.get("errors")
    post = Path(done["published"]["post_folder"])
    assert (post / "video.mp4").exists()
    desc = (post / "youtube_description.txt").read_text()
    assert "tag=demo-vid1-21" in desc and "As an Amazon Associate" in desc and "#ad" in desc
    assert not ctx.db.x("SELECT run_id FROM pending_approvals")
    assert ctx.store.search(("scripts_history",))

    # second run: novelty guard + no-repeat window see the first video
    out2 = app.invoke({"run_id": "p2"}, {"configurable": {"thread_id": "p2"}, "recursion_limit": 250})
    assert out2.get("script", {}).get("structure") != done["script"]["structure"] or out2.get("status") == "failed"
    done2 = app.invoke(Command(resume={"action": "reject", "notes": "too slow at the start"}),
                       {"configurable": {"thread_id": "p2"}, "recursion_limit": 250})
    assert done2["status"] == "rejected"
    assert ctx.store.search(("rejections",))


def test_learning_report(tmp_path):
    from harness.learning import run_learning

    ctx = _ctx(tmp_path)
    rep = run_learning(ctx)
    assert "Learning report" in rep
