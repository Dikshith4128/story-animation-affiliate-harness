"""L3 learning loop + L4 calibration.

L3: pull metrics for our videos → reward → update Beta weights for structure/hook/emotion/environment
    (choose_formats samples from these; exploration floor prevents collapse).
L4: correlate each critic rubric item with real outcomes → propose rubric weights (you approve them by
    copying data/proposed_rubric_weights.json → data/rubric_weights.json). Alerts on reward hacking."""
from __future__ import annotations

import csv
import json
import statistics
import time
from pathlib import Path

import numpy as np

from .context import Ctx
from .production import RUBRIC


def import_affiliate_reports(ctx: Ctx) -> dict[str, dict]:
    """Reads Associates CSV exports from inbox/reports/*.csv. Column names vary, so match loosely."""
    out: dict[str, dict] = {}
    for f in sorted((Path(ctx.cfg["paths"]["inbox"]) / "reports").glob("*.csv")):
        with f.open(encoding="utf-8-sig", errors="ignore") as fh:
            rows = list(csv.reader(fh))
        hdr_i = next((i for i, r in enumerate(rows) if any("tracking" in c.lower() for c in r)), None)
        if hdr_i is None:
            continue
        hdr = [c.lower() for c in rows[hdr_i]]

        def col(*keys):
            return next((i for i, c in enumerate(hdr) if any(k in c for k in keys)), None)

        ti, ci, oi, ei = col("tracking"), col("click"), col("ordered", "items"), col("earning", "fee", "commission")
        for r in rows[hdr_i + 1:]:
            if ti is None or len(r) <= ti or not r[ti].strip():
                continue

            def num(i):
                try:
                    return float(str(r[i]).replace(",", "").replace("₹", "").strip()) if i is not None and i < len(r) else 0.0
                except ValueError:
                    return 0.0

            d = out.setdefault(r[ti].strip(), {"clicks": 0.0, "ordered": 0.0, "earnings": 0.0})
            d["clicks"] += num(ci)
            d["ordered"] += num(oi)
            d["earnings"] += num(ei)
    return out


def run_learning(ctx: Ctx) -> str:
    db = ctx.db
    vids = [dict(r) for r in db.x("SELECT * FROM our_videos")]
    yt_ids = [v["yt_video_id"] for v in vids if v.get("yt_video_id") and v["yt_video_id"] != "DRYRUN_VIDEO_ID"]
    stats = ctx.yt.stats(yt_ids) if yt_ids and not ctx.llm.dry else {}
    aff = import_affiliate_reports(ctx)
    now = time.time()
    for v in vids:
        m = json.loads(v.get("metrics") or "{}")
        s = stats.get(v.get("yt_video_id") or "", {})
        if s:
            hours = max((now - (v["published_at"] or now)) / 3600, 1)
            m.update({"views": s["views"], "likes": s["likes"], "comments": s["comments"], "views_per_hour": s["views"] / hours,
                      "engagement": (s["likes"] + 2 * s["comments"]) / max(s["views"], 1)})
        if v.get("tracking_id") in aff:
            m.update(aff[v["tracking_id"]])
        v["m"] = m
        db.x("UPDATE our_videos SET metrics=? WHERE run_id=?", (json.dumps(m), v["run_id"]))

    measured = [v for v in vids if v["m"].get("views_per_hour") is not None or v["m"].get("clicks")]
    lines = [f"# Learning report {time.strftime('%Y-%m-%d')}", ""]
    if len(measured) < 3:
        lines.append(f"Only {len(measured)} measured videos — need ≥ 3 before updating weights. Keep posting.")
    else:
        def outcome(v):
            return v["m"].get("views_per_hour", 0) * (1 + 10 * v["m"].get("engagement", 0)) + 50 * v["m"].get("ordered", 0)

        med = statistics.median(outcome(v) for v in measured)
        for v in measured:
            reward = 1.0 if outcome(v) > med else 0.0
            for kind in ("structure", "hook_type", "emotion", "environment"):
                if v.get(kind):
                    db.update_weight(f"{kind}:{v[kind]}", reward)
        lines += ["## Weights updated (Thompson sampling, Beta posteriors)"]
        for r in db.x("SELECT * FROM weights WHERE key NOT LIKE 'prior:%' ORDER BY alpha/(alpha+beta) DESC LIMIT 12"):
            lines.append(f"- {r['key']}: {r['alpha'] / (r['alpha'] + r['beta']):.2f} (n={r['alpha'] + r['beta'] - 2:.0f})")
        lines += ["", "## Calibration: does the critic predict reality?"]
        y = np.array([outcome(v) for v in measured], dtype=float)
        corr, proposed = {}, {}
        for item in RUBRIC:
            x = np.array([json.loads(v.get("critic_scores") or "{}").get(item, np.nan) for v in measured], dtype=float)
            ok = ~np.isnan(x)
            if ok.sum() >= 3 and np.std(x[ok]) > 0 and np.std(y[ok]) > 0:
                corr[item] = float(np.corrcoef(x[ok], y[ok])[0, 1])
        for item in RUBRIC:
            c = corr.get(item)
            proposed[item] = round(max(0.3, 1.0 + (c or 0)), 2)
            lines.append(f"- {item}: r = {c:.2f}" if c is not None else f"- {item}: not enough variance yet")
        Path(ctx.cfg["paths"]["data"], "proposed_rubric_weights.json").write_text(json.dumps(proposed, indent=2))
        lines.append("\nProposed rubric weights written to data/proposed_rubric_weights.json — copy to rubric_weights.json to apply.")
        crit = [json.loads(v.get("critic_scores") or "{}") for v in measured]
        avg_crit = [sum(cs.values()) / len(cs) for cs in crit if cs]
        if len(avg_crit) >= 6:
            half = len(avg_crit) // 2
            if np.mean(avg_crit[half:]) > np.mean(avg_crit[:half]) and np.mean(y[half:]) < np.mean(y[:half]):
                lines.append("\n⚠️ **Reward-hacking alert**: critic scores rising while real outcomes fall. Freeze prompt changes and review.")
    structures = [v.get("structure") for v in vids[-10:]]
    lines += ["", f"## Diversity: last {len(structures)} videos used {len(set(structures))} distinct structures"]
    if aff:
        lines += ["", "## Affiliate (from your CSV reports)"] + [f"- {k}: {d}" for k, d in aff.items()]
    report = "\n".join(lines) + "\n"
    Path(ctx.cfg["paths"]["reports"], f"learning-{time.strftime('%Y-%m-%d')}.md").write_text(report, encoding="utf-8")
    for v in measured:
        ctx.store.put(("learnings",), f"{v['run_id']}", {"structure": v.get("structure"), "hook": v.get("hook_type"),
                                                          "metrics": v["m"]}, text=f"{v.get('structure')} {v.get('hook_type')}")
    return report
