"""research_graph: saturation-based deep-research loop + transcript format mining + product scoring.

  plan_research ─Send→ run_query ×N ─→ gap_analysis ─(continue)→ Send run_query (new gap queries)
                                                └─(saturated)→ select_videos ─Send→ analyze_video ×M
                                                   ─→ update_format_library (deferred fan-in) ─→ score_products
"""
from __future__ import annotations

import json
import math
import time
import uuid
from pathlib import Path

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send

from . import budget as B
from . import prompts as P
from .budget import Meter
from .context import Ctx
from .graph_compat import add_node, default_retry
from .loops.stop_rules import saturation_decision
from .memory.store import similarity
from .providers import trends
from .providers.transcripts import get_transcript
from .providers.youtube import QuotaExceeded
from .state import ResearchState, reset


def j(x) -> str:
    return json.dumps(x, ensure_ascii=False)


class ResearchNodes:
    def __init__(self, ctx: Ctx) -> None:
        self.c, self.cfg = ctx, ctx.cfg
        self.rc = ctx.cfg["research"]

    def plan_research(self, state):
        m = Meter()
        seeds = trends.seeds(self.cfg)
        plan = self.c.llm.json(
            f"SEEDS_JSON: {j(seeds)}\nGENERAL_VIRAL_JSON: {j(self.rc['general_viral_queries'])}\n"
            f"WHAT_WON_RECENTLY: {self.c.kg.summary()}\nCountry: {self.cfg['creator']['country']}\n"
            f"Return up to {self.rc['queries_per_round']} product-intent queries.",
            P.RESEARCH_PLANNER, "writer", meter=m, task="research_plan")
        queries = list(dict.fromkeys(plan.get("queries", [])[: self.rc["queries_per_round"]] + self.rc["general_viral_queries"]))
        return {"research_id": state.get("research_id") or "r-" + time.strftime("%Y%m%d-%H%M") + uuid.uuid4().hex[:3],
                "brief": {"questions": plan.get("questions", []), "all_queries": queries}, "queries": queries, "round": 1,
                "facts": reset([]), "known_ids": [], "budget": m.delta}

    def dispatch_queries(self, state):
        return [Send("run_query", {"query": q, "round": state["round"]}) for q in state["queries"]]

    def run_query(self, p):
        try:
            vids = self.c.yt.search_shorts(p["query"], self.rc["videos_per_query"], self.rc["lookback_days"])
            facts = [{**v, "query": p["query"], "round": p["round"], "type": "video", "source": "youtube"} for v in vids]
            return {"facts": facts, "budget": {"yt_units": 101}}
        except QuotaExceeded as e:
            return {"errors": [f"quota: {e}"], "budget": {"yt_units": 10**6}}
        except Exception as e:
            return {"errors": [f"query '{p['query']}' failed: {e}"]}

    def gap_analysis(self, state):
        m = Meter()
        rnd = state["round"]
        this_round = [f for f in state.get("facts", []) if f.get("round") == rnd]
        known = set(state.get("known_ids", []))
        ids = {f["video_id"] for f in this_round}
        new = ids - known
        new_ratio = len(new) / max(len(ids), 1)
        top = sorted(this_round, key=lambda f: f.get("views_per_day", 0), reverse=True)[:30]
        gap = self.c.llm.json(
            f"BRIEF_JSON: {j(state['brief'])}\nROUND_JSON: {rnd}\n"
            f"TOP_VIDEOS_JSON: {j([{k: f[k] for k in ('title', 'views_per_day', 'query')} for f in top])}",
            P.GAP_ANALYZER, "fast", meter=m, task="gap")
        done_q = set(state["brief"].get("all_queries", []))
        new_q = [q for q in gap.get("new_queries", []) if q not in done_q][: self.rc["queries_per_round"]]
        decision, reason = saturation_decision(new_ratio, rnd, self.cfg["loops"]["research"]["max_rounds"],
                                               self.cfg["loops"]["research"]["saturation_ratio"], len(gap.get("unanswered", [])),
                                               budget_ok=B.ok(self.cfg, state.get("budget"), "llm_calls") and
                                               self.c.db.yt_units_today() + 101 * len(new_q) < self.rc["youtube_daily_quota"])
        if decision == "continue" and not new_q:
            decision, reason = "stop", "no new queries proposed"
        brief = dict(state["brief"])
        brief["all_queries"] = list(done_q | set(new_q))
        return {"known_ids": sorted(known | ids), "leads": gap.get("leads", []), "brief": brief,
                "round_stats": [{"round": rnd, "videos": len(ids), "new_ratio": round(new_ratio, 3), "decision": decision,
                                 "reason": reason}],
                "queries": new_q if decision == "continue" else [], "round": rnd + 1 if decision == "continue" else rnd,
                "budget": m.delta}

    def route_after_gap(self, state):
        if state.get("queries"):
            return [Send("run_query", {"query": q, "round": state["round"]}) for q in state["queries"]]
        return "select_videos"

    def select_videos(self, state):
        seen, per_query, picked = set(), {}, []
        for f in sorted(state.get("facts", []), key=lambda f: f.get("views_per_day", 0), reverse=True):
            if f["video_id"] in seen or per_query.get(f["query"], 0) >= 4:
                continue
            seen.add(f["video_id"])
            per_query[f["query"]] = per_query.get(f["query"], 0) + 1
            picked.append(f)
        return {"videos_to_analyze": picked[: self.rc["max_videos_to_analyze"]], "format_records": reset([])}

    def dispatch_videos(self, state):
        vids = state.get("videos_to_analyze", [])
        if not vids:
            return "update_format_library"
        return [Send("analyze_video", {"video": v}) for v in vids]

    def analyze_video(self, p):
        """Cached per (video_id, prompt_version): re-analysis only when the prompt changes."""
        v = p["video"]
        cached = self.c.db.x("SELECT data FROM format_records WHERE video_id=? AND prompt_version=?", (v["video_id"], P.PROMPT_VERSION))
        if cached:
            rec = json.loads(cached[0]["data"])
            rec.update({k: v[k] for k in ("views", "views_per_day", "age_days") if k in v})
            return {"format_records": [rec]}
        m = Meter()
        try:
            tr = get_transcript(self.cfg, self.c.db, v["video_id"])
            comments = self.c.yt.top_comments(v["video_id"], 15)
            out = self.c.llm.json(
                f"VIDEO_JSON: {j({k: v.get(k) for k in ('title', 'views', 'views_per_day', 'duration_sec')})}\n"
                f"TRANSCRIPT: {(tr or '(no transcript available)')[:6000]}\nTOP_COMMENTS_JSON: {j(comments)}",
                P.FORMAT_EXTRACTOR, "fast", meter=m, task="format_extract")
        except Exception as e:
            return {"errors": [f"analyze {v['video_id']}: {e}"], "budget": m.delta}
        rec = {**out, **{k: v.get(k) for k in ("video_id", "title", "channel", "views", "views_per_day", "age_days", "query")},
               "has_transcript": bool(tr), "prompt_version": P.PROMPT_VERSION}
        self.c.db.x("INSERT OR REPLACE INTO format_records VALUES (?,?,?,?)", (v["video_id"], P.PROMPT_VERSION, j(rec), time.time()))
        self.c.kg.add_format_record(rec)
        return {"format_records": [rec], "budget": {**m.delta, "yt_units": 1}}

    def update_format_library(self, state):
        """Aggregate this run's + historical records into recency-weighted priors (fan-in, deferred)."""
        hl = self.rc["format_half_life_days"]
        since = time.time() - self.rc["lookback_days"] * 86400 * 3
        rows = self.c.db.x("SELECT data, ts FROM format_records WHERE ts>=?", (since,))
        recs = [(json.loads(r["data"]), r["ts"]) for r in rows]
        agg: dict[str, dict[str, list[float]]] = {"structure": {}, "hook_type": {}, "emotion": {}}
        now = time.time()
        for rec, ts in recs:
            w = 0.5 ** ((now - ts) / 86400 / hl)
            val = w * math.log1p(rec.get("views_per_day") or 0)
            for kind in agg:
                agg[kind].setdefault(str(rec.get(kind, "other")), []).append(val)
        priors = {}
        for kind, d in agg.items():
            means = {k: sum(v) / len(v) for k, v in d.items() if len(v) >= 2}
            if means:
                lo, hi = min(means.values()), max(means.values())
                priors[kind] = {k: round((v - lo) / (hi - lo + 1e-9), 3) for k, v in means.items()}
        self.c.db.cache_put("format_priors", priors)
        self.c.store.put(("formats",), "latest", {"priors": priors, "n_records": len(recs), "ts": now},
                         text=json.dumps(priors))
        return {}

    def score_products(self, state):
        m = Meter()
        w = self.cfg["scoring_weights"]
        facts = state.get("facts", [])
        notes = " ".join(trends.manual_notes(self.cfg)).lower()
        max_vpd = max([f.get("views_per_day", 0) for f in facts] + [1])
        cands = self.c.affiliate.candidates()
        max_comm = max([(c.get("commission_rate", 0) or 0) * (c.get("price_inr", 0) or 0) for c in cands] + [1])
        scored = []
        for c in cands:
            name = c.get("short_name") or c["title"]
            matches = [f for f in facts if similarity(name, f["title"]) > 0.2]
            vel = (sum(math.log1p(f["views_per_day"]) for f in matches) / len(matches) / math.log1p(max_vpd)) if matches else 0.0
            if name.lower() in notes:
                vel = min(1.0, vel + 0.3)
            key = f"risk:{c['id']}:{P.PROMPT_VERSION}"
            risk = self.c.db.cache_get(key, ttl=7 * 86400)
            if risk is None:
                against = []
                if not self.c.llm.dry and self.c.db.yt_units_today() + 101 < self.rc["youtube_daily_quota"]:
                    try:  # disconfirmation pass: search for reasons NOT to pick it
                        against = [v["title"] for v in self.c.yt.search_shorts(f"{name} problem not worth it", 5, 90)]
                    except Exception:
                        against = []
                risk = self.c.llm.json(f"PRODUCT_FACTS_JSON: {j(c)}\nDISCONFIRMING_EVIDENCE_JSON: {j(against)}",
                                       P.PRODUCT_RISK, "fast", meter=m, task="product_risk")
                self.c.db.cache_put(key, risk)
            excluded = any(ex in f"{c.get('category', '')} {c['title']}".lower() for ex in self.cfg["excluded_categories"])
            if excluded or risk.get("risk") == "high":
                scored.append({"id": c["id"], "score": -1, "excluded": True, "why": risk.get("risk_reasons") or ["excluded category"]})
                continue
            comm = ((c.get("commission_rate", 0) or 0) * (c.get("price_inr", 0) or 0)) / max_comm
            rating, reviews = c.get("rating") or 0, c.get("review_count") or 0
            trust = max(0.0, min(1.0, (rating - 3.5) / 1.5)) * min(1.0, math.log10(reviews + 1) / 4)
            sat = min(1.0, len(matches) / 25)
            score = (w["trend_velocity"] * vel + w["demo_ability"] * float(risk.get("demo_ability", 0.5)) +
                     w["commission"] * comm + w["trust"] * trust - w["saturation_penalty"] * sat)
            scored.append({"id": c["id"], "score": round(score, 4), "excluded": False,
                           "breakdown": {"velocity": round(vel, 3), "demo": risk.get("demo_ability"), "commission": round(comm, 3),
                                         "trust": round(trust, 3), "saturation": round(sat, 3)},
                           "reasons_against": risk.get("reasons_against", [])})
        scored.sort(key=lambda s: s["score"], reverse=True)
        now = time.time()
        for s in scored:
            if not s["excluded"]:
                self.c.db.x("INSERT INTO shortlist VALUES (?,?,?,?)", (s["id"], s["score"], j(s.get("breakdown")), now))
        self._report(state, scored)
        return {"shortlist": scored[:10], "status": "done", "budget": m.delta}

    def _report(self, state, scored):
        d = Path(self.cfg["paths"]["reports"])
        lines = [f"# Research report {state.get('research_id')}", "", "## Loop rounds"]
        lines += [f"- round {r['round']}: {r['videos']} videos, {r['new_ratio']:.0%} new → **{r['decision']}** ({r['reason']})"
                  for r in state.get("round_stats", [])]
        lines += ["", f"## What's winning", self.c.kg.summary(), "", "## Product shortlist"]
        for s in scored[:10]:
            lines.append(f"- `{s['id']}` score {s['score']} {'(EXCLUDED: ' + ', '.join(s['why']) + ')' if s['excluded'] else s.get('breakdown')}")
            for r in s.get("reasons_against", [])[:2]:
                lines.append(f"    - against: {r}")
        lines += ["", "## Leads to check (add as inbox/products/<ASIN>.yaml if you want them considered)"]
        for l in {x["name"]: x for x in state.get("leads", [])}.values():
            lines.append(f"- **{l['name']}**: {l.get('why', '')}")
        if state.get("errors"):
            lines += ["", "## Errors"] + [f"- {e}" for e in state["errors"][-15:]]
        (d / f"research-{state.get('research_id')}.md").write_text("\n".join(lines) + "\n", encoding="utf-8")


def build_research_graph(ctx: Ctx, checkpointer=None):
    n = ResearchNodes(ctx)
    g = StateGraph(ResearchState)
    retry = default_retry()
    add_node(g, "plan_research", n.plan_research, retry=retry)
    add_node(g, "run_query", n.run_query)
    add_node(g, "gap_analysis", n.gap_analysis, retry=retry, defer=True)
    add_node(g, "select_videos", n.select_videos)
    add_node(g, "analyze_video", n.analyze_video)
    add_node(g, "update_format_library", n.update_format_library, defer=True)
    add_node(g, "score_products", n.score_products, retry=retry)
    g.add_edge(START, "plan_research")
    g.add_conditional_edges("plan_research", n.dispatch_queries, ["run_query"])
    g.add_edge("run_query", "gap_analysis")
    g.add_conditional_edges("gap_analysis", n.route_after_gap, ["run_query", "select_videos"])
    g.add_conditional_edges("select_videos", n.dispatch_videos, ["analyze_video", "update_format_library"])
    g.add_edge("analyze_video", "update_format_library")
    g.add_edge("update_format_library", "score_products")
    g.add_edge("score_products", END)
    return g.compile(checkpointer=checkpointer)
