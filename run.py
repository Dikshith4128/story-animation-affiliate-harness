"""Command-line entry point.

  python run.py check                 # verify tools, keys, Blender
  python run.py research              # research loop → shortlist + format priors + report
  python run.py produce [--product ID] [--lang en]
  python run.py approve [RUN_ID]      # review pending videos: approve / edit / reject
  python run.py learn                 # pull metrics, update weights, calibration report
  python run.py loop                  # research (if stale) + produce, respecting max_videos_per_day
  python run.py graph                 # write Mermaid diagrams of both graphs to docs/
  python run.py status
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def _ctx(args):
    from harness.context import build_ctx

    if args.live:
        os.environ["HARNESS_MODE"] = "live"
    return build_ctx(args.config)


def _cfg_run(ctx, thread_id: str) -> dict:
    return {"configurable": {"thread_id": thread_id}, "recursion_limit": 250,
            "max_concurrency": max(2, ctx.cfg["blender"]["max_parallel"] * 2)}


def _checkpointer(ctx):
    from harness.graph_compat import make_checkpointer

    return make_checkpointer(Path(ctx.cfg["paths"]["data"]) / "checkpoints.db")


def cmd_check(args):
    import shutil

    from harness.config import secret
    from harness.render import find_blender

    ctx = _ctx(args)
    print(f"mode: {ctx.cfg['mode']}")
    for tool in ("ffmpeg", "ffprobe"):
        print(f"{tool:10s} {'OK' if shutil.which(tool) else 'MISSING (install ffmpeg and add to PATH)'}")
    b = find_blender(ctx.cfg)
    print(f"{'blender':10s} {b or 'NOT FOUND → placeholder renders (set blender.executable in config.yaml)'}")
    for k in ("ANTHROPIC_API_KEY", "YOUTUBE_API_KEY", "SARVAM_API_KEY"):
        print(f"{k:22s} {'set' if secret(k) else '-'}")
    try:
        import langgraph  # noqa: F401
        from importlib.metadata import version

        print(f"langgraph  {version('langgraph')}")
    except Exception:
        print("langgraph  MISSING → pip install -r requirements.txt")
    prods = ctx.affiliate.candidates()
    print(f"products in inbox: {len(prods)}  (inbox/products/*.yaml)")
    tid = Path(ctx.cfg["paths"]["inbox"]) / "tracking_ids.txt"
    print(f"tracking IDs file: {'present' if tid.exists() else 'missing (inbox/tracking_ids.txt)'}")
    print(f"YouTube quota used today: {ctx.db.yt_units_today()} / {ctx.cfg['research']['youtube_daily_quota']}")


def cmd_research(args):
    from harness.graph_compat import invoke
    from harness.research import build_research_graph

    ctx = _ctx(args)
    app = build_research_graph(ctx, _checkpointer(ctx))
    rid = "r-" + time.strftime("%Y%m%d-%H%M%S")
    out = invoke(app, {"research_id": rid}, _cfg_run(ctx, rid))
    for r in out.get("round_stats", []):
        print(f"round {r['round']}: {r['videos']} videos, {r['new_ratio']:.0%} new → {r['decision']} ({r['reason']})")
    print(f"format records: {len(out.get('format_records', []))}")
    print("shortlist:", [(s["id"], s["score"]) for s in out.get("shortlist", [])[:5]])
    print(f"report: reports/research-{rid}.md")
    for e in out.get("errors", [])[-5:]:
        print("  error:", e)


def _print_pending(ctx, run_id):
    rows = ctx.db.x("SELECT payload FROM pending_approvals WHERE run_id=?", (run_id,))
    if not rows:
        return None
    p = json.loads(rows[0]["payload"])
    print("\n" + "═" * 70)
    print(f"RUN {p['run_id']}   product: {p['product']}   critic score: {p.get('critic_score')}")
    print(f"video: {p['video']}")
    print(f"hook: {p['hook']}\nsummary: {p['script_summary']}")
    print("claims → facts:")
    for c in p.get("claims", []):
        print(f"  • {c['claim']}  ⇐  {c['fact']}")
    md = p.get("metadata", {})
    print(f"title: {md.get('youtube_title')}\nlink: {md.get('affiliate_url')}")
    if p.get("compliance_notes"):
        print("compliance notes:", *p["compliance_notes"], sep="\n  - ")
    print("═" * 70)
    return p


def cmd_produce(args):
    from harness.graph_compat import invoke
    from harness.production import build_production_graph

    ctx = _ctx(args)
    today = ctx.db.x("SELECT COUNT(*) n FROM our_videos WHERE published_at > ?", (time.time() - 86400,))[0]["n"]
    if today >= ctx.cfg["output"]["max_videos_per_day"] and not args.force:
        print(f"Daily cap reached ({today}). Use --force to override.")
        return
    app = build_production_graph(ctx, _checkpointer(ctx))
    run_id = time.strftime("%Y%m%d-%H%M%S")
    inp = {"run_id": run_id}
    if args.product:
        inp["product_id"] = args.product
    if args.lang:
        inp["language"] = args.lang
    out = invoke(app, inp, _cfg_run(ctx, run_id), durability="sync")
    _summarize(ctx, app, run_id, out)


def _summarize(ctx, app, run_id, out):
    st = app.get_state(_cfg_run(ctx, run_id))
    loops = out.get("loops", {})
    if loops:
        print("script loop scores:", [round(x, 2) for x in loops.get("script", {}).get("history", [])])
        print("shot-plan loop scores:", [round(x, 2) for x in loops.get("shots", {}).get("history", [])])
    if st.next:
        print(f"\n⏸  Waiting for your approval. Video: {out.get('final_video')}")
        print(f"   Review with:  python run.py approve {run_id}")
    else:
        print(f"\nstatus: {out.get('status')}")
        if out.get("published"):
            print("ready-to-post folder:", out["published"].get("post_folder"))
        for e in out.get("errors", [])[-8:]:
            print("  error:", e)


def cmd_approve(args):
    from harness.graph_compat import invoke
    from harness.production import build_production_graph
    from langgraph.types import Command

    ctx = _ctx(args)
    ids = [args.run_id] if args.run_id else [r["run_id"] for r in ctx.db.x("SELECT run_id FROM pending_approvals ORDER BY ts")]
    if not ids:
        print("Nothing pending.")
        return
    app = build_production_graph(ctx, _checkpointer(ctx))
    for rid in ids:
        if not _print_pending(ctx, rid):
            print(f"{rid}: not pending")
            continue
        if args.action:
            action, notes = args.action, args.notes or ""
        else:
            choice = input("[a]pprove / [e]dit with notes / [r]eject / [s]kip ? ").strip().lower()[:1]
            if choice == "s" or not choice:
                continue
            action = {"a": "approve", "e": "edit", "r": "reject"}.get(choice, "reject")
            notes = input("notes (what to change / why rejected): ").strip() if action != "approve" else ""
        out = invoke(app, Command(resume={"action": action, "notes": notes}), _cfg_run(ctx, rid), durability="sync")
        _summarize(ctx, app, rid, out)


def cmd_learn(args):
    from harness.learning import run_learning

    print(run_learning(_ctx(args)))


def cmd_loop(args):
    ctx = _ctx(args)
    last = ctx.db.x("SELECT MAX(created) t FROM shortlist")[0]["t"] or 0
    if time.time() - last > 6 * 3600:
        cmd_research(args)
    cmd_produce(args)


def cmd_graph(args):
    from harness.production import build_production_graph
    from harness.research import build_research_graph

    ctx = _ctx(args)
    docs = ROOT / "docs"
    docs.mkdir(exist_ok=True)
    text = ["# Graphs (auto-generated)\n"]
    for name, b in (("research_graph", build_research_graph), ("production_graph", build_production_graph)):
        text.append(f"## {name}\n\n```mermaid\n{b(ctx).get_graph().draw_mermaid()}\n```\n")
    (docs / "graph.md").write_text("\n".join(text), encoding="utf-8")
    print("wrote docs/graph.md")


def cmd_status(args):
    ctx = _ctx(args)
    print("pending approvals:", [r["run_id"] for r in ctx.db.x("SELECT run_id FROM pending_approvals")])
    for r in ctx.db.x("SELECT run_id, product_id, structure, status, metrics FROM our_videos ORDER BY published_at DESC LIMIT 10"):
        print(dict(r))
    print("top shortlist:", [(r["id"], round(r["score"], 3)) for r in ctx.db.x(
        "SELECT id, score FROM shortlist ORDER BY created DESC, score DESC LIMIT 5")])


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--config", default=None)
    ap.add_argument("--live", action="store_true", help="override config mode to live")
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("check")
    sub.add_parser("research")
    p = sub.add_parser("produce")
    p.add_argument("--product")
    p.add_argument("--lang")
    p.add_argument("--force", action="store_true")
    a = sub.add_parser("approve")
    a.add_argument("run_id", nargs="?")
    a.add_argument("--action", choices=["approve", "edit", "reject"])
    a.add_argument("--notes")
    sub.add_parser("learn")
    lp = sub.add_parser("loop")
    lp.add_argument("--product")
    lp.add_argument("--lang")
    lp.add_argument("--force", action="store_true")
    sub.add_parser("graph")
    sub.add_parser("status")
    args = ap.parse_args()
    {"check": cmd_check, "research": cmd_research, "produce": cmd_produce, "approve": cmd_approve, "learn": cmd_learn,
     "loop": cmd_loop, "graph": cmd_graph, "status": cmd_status}[args.cmd](args)


if __name__ == "__main__":
    main()
