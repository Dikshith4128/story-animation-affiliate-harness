"""production_graph: one video slot → product → story → Blender → approved, packaged video.

Loops (see master prompt §5A):
  L0 self-repair      llm.json re-ask; render errors → deterministic shot fixers
  L1 refine           script (tournament → critic ⇄ reviser), shots (planner ⇄ validator), render QA rebuilds
  L2 run              compliance gate → human approval interrupt → publish / edit / reject
Parallelism (§5B.3): Send fan-out for script candidates, draft renders, final renders.
"""
from __future__ import annotations

import json
import math
import random
import shutil
import time
import uuid
from pathlib import Path

from langgraph.graph import END, START, StateGraph
from langgraph.types import Send, interrupt

from . import budget as B
from . import compliance, compose, prompts as P, render, shots as SH
from .budget import Meter
from .context import Ctx
from .graph_compat import add_node, default_retry
from .loops.refine_loop import add_refine_loop, record_eval
from .providers import voice as V
from .state import ProductionState, reset

STRUCTURES = ["struggle_discovery_relief", "pov_situation", "before_after", "mini_drama_twist",
              "comedy_of_failure", "gift_moment", "satisfying_process"]
HOOKS = ["curiosity_gap", "relatable_pain", "bold_true_claim", "visual_transformation", "makes_sense", "mini_mystery"]
EMOTIONS = ["funny", "satisfying", "relief", "surprise", "cozy", "wholesome"]
ENV_BY_CATEGORY = {"kitchen": ["kitchen"], "home": ["living_room", "bedroom", "kitchen"], "desk": ["office_desk", "hostel_room"],
                   "electronics": ["office_desk", "bedroom", "hostel_room"], "travel": ["car_interior", "hostel_room"],
                   "office": ["office_desk"], "car": ["car_interior"]}
COLOR_NAMES = {"black": (0.04, 0.04, 0.05), "white": (0.92, 0.92, 0.92), "grey": (0.5, 0.5, 0.52), "gray": (0.5, 0.5, 0.52),
               "silver": (0.75, 0.76, 0.78), "red": (0.8, 0.1, 0.1), "blue": (0.15, 0.35, 0.8), "green": (0.2, 0.6, 0.3),
               "pink": (0.95, 0.55, 0.7), "yellow": (0.95, 0.8, 0.2), "orange": (0.95, 0.5, 0.15), "purple": (0.5, 0.3, 0.75),
               "brown": (0.4, 0.26, 0.15), "beige": (0.85, 0.78, 0.65)}
RUBRIC = ["hook", "relatable", "arc", "integration", "claims_supported", "visual_first", "novelty", "pacing",
          "cta_disclosure", "respectful"]


def j(x) -> str:
    return json.dumps(x, ensure_ascii=False)


class ProductionNodes:
    def __init__(self, ctx: Ctx) -> None:
        self.c = ctx
        self.cfg = ctx.cfg

    # ── helpers ────────────────────────────────────────────────
    def run_dir(self, state) -> Path:
        d = Path(self.cfg["paths"]["runs"]) / state["run_id"]
        d.mkdir(parents=True, exist_ok=True)
        return d

    def rubric_weights(self) -> dict:
        f = Path(self.cfg["paths"]["data"]) / "rubric_weights.json"
        if f.exists():
            return json.loads(f.read_text())
        return {k: 1.0 for k in RUBRIC}

    def past_summaries(self, query: str, n: int = 8) -> list[str]:
        return [h["value"].get("summary", "") for h in self.c.store.search(("scripts_history",), query, n)]

    def rejections(self, n: int = 5) -> list[str]:
        return [h["value"].get("reason", "") for h in self.c.store.search(("rejections",), None, n)]

    # ── nodes ──────────────────────────────────────────────────
    def pick_product(self, state):
        run_id = state.get("run_id") or time.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:4]
        lang = state.get("language") or self.cfg["creator"]["languages"][0]
        pid = state.get("product_id")
        if not pid:
            recent = {r["product_id"] for r in self.c.db.x(
                "SELECT product_id FROM our_videos WHERE published_at > ?", (time.time() - 7 * 86400,))}
            rows = self.c.db.x("SELECT id FROM shortlist ORDER BY created DESC, score DESC")
            pid = next((r["id"] for r in rows if r["id"] not in recent), None)
            if not pid:
                cands = self.c.affiliate.candidates()
                pid = next((p["id"] for p in cands if p["id"] not in recent), cands[0]["id"] if cands else None)
        product = self.c.affiliate.facts(pid) if pid else None
        if not product:
            return {"run_id": run_id, "status": "no_product",
                    "errors": ["No product available. Add one to inbox/products/<ASIN>.yaml (see _example.yaml.txt)."]}
        return {"run_id": run_id, "language": lang, "product_id": pid, "product": product, "status": "running",
                "loops": {"script": {"history": [], "best": None, "best_score": -1, "feedback": []},
                          "shots": {"history": [], "best": None, "best_score": -1, "feedback": []}}}

    def route_after_pick(self, state):
        return "choose_formats" if state.get("status") == "running" else END

    def choose_formats(self, state):
        """Thompson sampling over structures/hooks, seeded by research priors, with an exploration
        floor and a no-repeat window (anti-collapse)."""
        lc = self.cfg["loops"]["script"]
        rnd = random.Random()
        priors = self.c.db.cache_get("format_priors") or {}
        recent = self.c.kg.our_recent("USES", self.cfg["learning"]["no_repeat_window"])
        excluded = set(state.get("excluded_formats") or []) | set(recent)
        floor = self.cfg["learning"]["exploration_floor"]

        def sample(kind, options):
            scored = []
            for o in options:
                a, b = self.c.db.weight(f"{kind}:{o}")
                a += priors.get(kind, {}).get(o, 0) * 3
                scored.append((rnd.betavariate(a, b), o))
            scored.sort(reverse=True)
            return [o for _, o in scored]

        structs = [s for s in sample("structure", STRUCTURES) if s not in excluded] or STRUCTURES[:]
        hooks = sample("hook_type", HOOKS)
        cat = state["product"].get("category", "").lower()
        envs = next((v for k, v in ENV_BY_CATEGORY.items() if k in cat), ["living_room", "office_desk", "kitchen", "bedroom"])
        choices = []
        for i in range(min(lc["candidates"], len(structs))):
            st = rnd.choice(STRUCTURES) if rnd.random() < floor else structs[i]
            if st in [c["structure"] for c in choices]:
                st = next((s for s in structs if s not in [c["structure"] for c in choices]), st)
            choices.append({"structure": st, "hook_type": hooks[i % len(hooks)], "emotion": rnd.choice(EMOTIONS),
                            "environment": rnd.choice(envs + ["studio_gradient"])})
        return {"format_choices": choices, "script_candidates": reset([])}

    def fan_out_scripts(self, state):
        lo, hi = self.cfg["output"]["target_length_sec"]
        return [Send("write_script", {"assignment": a, "product": state["product"], "language": state["language"],
                                      "target_sec": round((lo + hi) / 2), "rejections": self.rejections()})
                for a in state["format_choices"]]

    def write_script(self, payload):
        m = Meter()
        prod = payload["product"]
        prompt = (f"ASSIGNMENT_JSON: {j(payload['assignment'])}\nPRODUCT_FACTS_JSON: {j(prod)}\n"
                  f"TARGET_SEC_JSON: {payload['target_sec']}\nLANGUAGE_JSON: {j(payload['language'])}\n"
                  f"AVOID (past human rejections): {j(payload['rejections'])}\n"
                  f"Write the script in language '{payload['language']}' (captions in the same language).")
        try:
            s = self.c.llm.json(prompt, P.SCRIPT_WRITER, "writer", meter=m, task="script")
            s.update({k: payload["assignment"][k] for k in ("structure", "hook_type", "emotion", "environment")})
            s.setdefault("rev", 0)
            s["prompt_version"] = P.PROMPT_VERSION
            return {"script_candidates": [s], "budget": m.delta}
        except Exception as e:
            return {"errors": [f"write_script failed: {e}"], "budget": m.delta}

    def tournament(self, state):
        m = Meter()
        cands = [c for c in state.get("script_candidates", []) if c.get("beats")]
        if not cands:
            return {"status": "failed", "errors": ["no script candidates produced"]}
        while len(cands) > 1:
            nxt = []
            for i in range(0, len(cands) - 1, 2):
                a, b = cands[i], cands[i + 1]
                r = self.c.llm.json(f"PRODUCT_FACTS_JSON: {j(state['product'])}\nSCRIPT_A_JSON: {j(a)}\nSCRIPT_B_JSON: {j(b)}",
                                    P.PAIRWISE_JUDGE, "critic", meter=m, task="pairwise")
                nxt.append(a if r.get("winner", "A") == "A" else b)
            if len(cands) % 2:
                nxt.append(cands[-1])
            cands = nxt
        return {"script": cands[0], "budget": m.delta}

    def route_after_tournament(self, state):
        return "report_failure" if state.get("status") == "failed" else "script_evaluate"

    def script_evaluate(self, state):
        m = Meter()
        s, prod = state["script"], state["product"]
        r = self.c.llm.json(
            f"SCRIPT_JSON: {j(s)}\nPRODUCT_FACTS_JSON: {j(prod)}\nPAST_SUMMARIES_JSON: {j(self.past_summaries(s.get('summary', '')))}",
            P.RUBRIC_CRITIC, "critic", meter=m, task="critic")
        scores = {k: float(r.get("scores", {}).get(k, 5)) for k in RUBRIC}
        claim_issues = compliance.check_claims(s, prod)
        edits = list(r.get("edits", []))
        if claim_issues:
            scores["claims_supported"] = min(scores["claims_supported"], 4.0)
            edits += [{"item": "claims_supported", "edit": i} for i in claim_issues]
        w = self.rubric_weights()
        score = sum(scores[k] * w.get(k, 1) for k in RUBRIC) / sum(w.get(k, 1) for k in RUBRIC)
        floor_ok = min(scores.values()) >= self.cfg["loops"]["script"]["min_item"]
        art = dict(s, critic_scores=scores)
        loop = record_eval(state, "script", {"score": score, "floor_ok": floor_ok, "feedback": edits, "artifact": art})
        loop["last_scores"] = scores
        return {"loops": {"script": loop}, "budget": m.delta}

    def script_generate(self, state):
        m = Meter()
        fb = (state.get("loops") or {}).get("script", {}).get("feedback", [])
        s = self.c.llm.json(f"SCRIPT_JSON: {j(state['script'])}\nEDITS_JSON: {j(fb)}\nPRODUCT_FACTS_JSON: {j(state['product'])}",
                            P.REVISER, "writer", meter=m, task="revise")
        for k in ("structure", "hook_type", "emotion", "environment"):
            s.setdefault(k, state["script"].get(k))
        s["rev"] = max(s.get("rev", 0), state["script"].get("rev", 0) + 1)
        return {"script": s, "budget": m.delta}

    def finalize_script(self, state):
        best = (state.get("loops") or {}).get("script", {}).get("best") or state["script"]
        return {"script": best}

    def novelty_guard(self, state):
        sim, key = self.c.store.max_similarity(("scripts_history",), state["script"].get("summary", "") + " " +
                                               compliance.text_of(state["script"]))
        upd = {"qa": {"novelty_similarity": round(sim, 3), "novelty_nearest": key}}
        nc = self.cfg["loops"]["novelty"]
        if sim > nc["max_similarity"] and (state.get("attempts") or {}).get("novelty", 0) >= nc["max_retries"]:
            upd["errors"] = [f"novelty guard: best script still {sim:.0%} similar to past video {key} "
                             f"after {nc['max_retries']} retries — refusing to publish a near-duplicate"]
        return upd

    def route_after_novelty(self, state):
        nc = self.cfg["loops"]["novelty"]
        if state["qa"]["novelty_similarity"] <= nc["max_similarity"]:
            return "compliance_precheck"
        if (state.get("attempts") or {}).get("novelty", 0) < nc["max_retries"]:
            return "novelty_retry"
        return "report_failure"

    def novelty_retry(self, state):
        return {"excluded_formats": [state["script"].get("structure")], "attempts": {"novelty": 1},
                "loops": {"script": {"history": [], "best": None, "best_score": -1, "feedback": []}}}

    def compliance_precheck(self, state):
        issues = compliance.precheck(state["script"], state["product"], self.cfg)
        if not issues:
            return {"compliance": {"precheck": "pass"}}
        loop = dict((state.get("loops") or {}).get("script", {}))
        loop["feedback"] = [{"item": "compliance", "edit": f"Fix: {i}"} for i in issues]
        return {"compliance": {"precheck": "fail", "issues": issues}, "attempts": {"precheck": 1}, "loops": {"script": loop}}

    def route_after_precheck(self, state):
        if state["compliance"]["precheck"] == "pass":
            return "shots_generate"
        if any("excluded category" in i for i in state["compliance"].get("issues", [])):
            return "report_failure"
        return "script_generate" if state["attempts"].get("precheck", 0) <= 2 else "report_failure"

    def shots_generate(self, state):
        m = Meter()
        loop = (state.get("loops") or {}).get("shots", {})
        prev = loop.get("best")
        prompt = (f"SCRIPT_JSON: {j(state['script'])}\nALLOWED_JSON: {j(SH.allowed_summary())}\n"
                  f"TARGET_LEN_JSON: {j(self.cfg['output']['target_length_sec'])}\n")
        if loop.get("feedback"):
            prompt += f"PREVIOUS_SHOT_LIST_JSON: {j(prev)}\nFIX_THESE_ERRORS_JSON: {j(loop['feedback'])}\n"
        sl = self.c.llm.json(prompt, P.SHOT_PLANNER, "writer", meter=m, task="shots")
        return {"shot_list": sl, "budget": m.delta}

    def shots_evaluate(self, state):
        res = SH.validate(state.get("shot_list") or {}, tuple(self.cfg["output"]["target_length_sec"]))
        return {"loops": {"shots": record_eval(state, "shots", res)}}

    def save_shots(self, state):
        loop = state["loops"]["shots"]
        sl = loop.get("best") or state.get("shot_list")
        if not loop.get("floor_ok") and SH.validate(sl, tuple(self.cfg["output"]["target_length_sec"]))["feedback"]:
            return {"status": "failed", "errors": [f"shot list invalid after retries: {loop.get('feedback')}"]}
        prod = state["product"]
        color = next((COLOR_NAMES[c.lower()] for c in prod.get("colors", []) if c.lower() in COLOR_NAMES), None)
        sl["product"].update({k: v for k, v in {
            "model_hint": prod.get("model_hint") or sl["product"].get("model_hint", "box"),
            "size_cm": prod.get("size_cm") or sl["product"].get("size_cm", 15),
            "color": list(color) if color else sl["product"].get("color", [0.1, 0.1, 0.1]),
            "glb": str((Path(self.cfg["root"]) / prod["model_glb"]).resolve()) if prod.get("model_glb") else "",
        }.items()})
        path = self.run_dir(state) / "shots.json"
        SH.save(sl, self.cfg, path)
        (self.run_dir(state) / "script.json").write_text(j(state["script"]), encoding="utf-8")
        return {"shot_list": sl, "shot_list_path": str(path), "shots_to_rebuild": [s["id"] for s in sl["shots"]],
                "renders": reset({"draft": {}, "final": {}})}

    def dispatch_draft(self, state):
        if state.get("status") == "failed":
            return "report_failure"
        if not B.ok(self.cfg, state.get("budget"), "render_minutes"):
            return "report_failure"
        todo = set(state.get("shots_to_rebuild") or [])
        return [Send("render_draft", self._render_payload(state, s, "draft", True))
                for s in state["shot_list"]["shots"] if s["id"] in todo]

    def _render_payload(self, state, shot, quality, keys_only):
        return {"shot": shot, "quality": quality, "keyframes_only": keys_only, "shot_list_path": state["shot_list_path"],
                "env": state["shot_list"]["environment"], "out": str(self.run_dir(state) / "render" / quality / shot["id"])}

    def _render(self, p):
        r = render.render_shot(self.cfg, p["shot_list_path"], p["shot"], p["env"], Path(p["out"]), p["quality"], p["keyframes_only"])
        upd = {"renders": {p["quality"]: {p["shot"]["id"]: r}}, "budget": {"render_minutes": r.get("minutes", 0)}}
        if not r.get("ok"):
            upd["errors"] = [f"{p['shot']['id']} {p['quality']}: {r.get('error', '')[:300]}"]
        return upd

    def render_draft(self, p):
        return self._render(p)

    def render_final(self, p):
        return self._render(p)

    def visual_qa(self, state):
        """Vision check of draft keyframes; failing shots get a deterministic fix and are re-rendered."""
        m = Meter()
        drafts = state.get("renders", {}).get("draft", {})
        todo = state.get("shots_to_rebuild") or list(drafts)
        sl = state["shot_list"]
        fails, notes = [], {}
        for s in sl["shots"]:
            if s["id"] not in todo:
                continue
            r = drafts.get(s["id"], {})
            if not r.get("ok"):
                fails.append(s["id"])
                notes[s["id"]] = [{"type": "render_error", "detail": r.get("error", "")[:200]}]
                continue
            if r.get("placeholder"):
                continue  # nothing meaningful to look at
            res = self.c.llm.json(f"SHOT_JSON: {j(s)}\nNeeds product visible: {'product' in s['blocking']}",
                                  P.VISUAL_QA, "vision", images=r.get("keyframes", [])[:3], meter=m, task="visual_qa")
            if not res.get("pass", True):
                fails.append(s["id"])
                notes[s["id"]] = res.get("issues", [])
        if fails:
            for s in sl["shots"]:
                if s["id"] in fails:
                    self._fix_shot(s, notes.get(s["id"], []))
            SH.save(sl, self.cfg, Path(state["shot_list_path"]))
        return {"qa": {**(state.get("qa") or {}), "draft_fails": fails, "draft_notes": notes}, "shot_list": sl,
                "shots_to_rebuild": fails, "attempts": {"qa": 1}, "budget": m.delta}

    @staticmethod
    def _fix_shot(shot, issues):
        types = {i.get("type") for i in issues}
        if "render_error" in types:
            shot["camera"] = {"preset": "static_medium", "target": shot["camera"].get("target", "scene")}
            for a in shot["actions"]:
                a["anim"] = "sit" if a["actor"] == "product" else "idle"
        if "product_not_visible" in types:
            shot["camera"] = {"preset": "push_in_closeup", "target": "product"}
        if types & {"camera", "framing"}:
            shot["camera"]["preset"] = "static_medium"
        if "clipping" in types:
            for k in shot["blocking"]:
                if k != "product":
                    shot["blocking"][k] = "left" if shot["blocking"][k] != "left" else "center"
        if types & {"empty_frame", "lighting"}:
            shot["camera"] = {"preset": "wide_establish", "target": "scene"}

    def route_after_qa(self, state):
        fails = state["qa"].get("draft_fails", [])
        if not fails:
            return "voice"
        if state["attempts"].get("qa", 0) <= self.cfg["loops"]["qa"]["max_iters"]:
            return [Send("render_draft", self._render_payload(state, s, "draft", True))
                    for s in state["shot_list"]["shots"] if s["id"] in fails]
        return "report_failure"

    def voice(self, state):
        rd = self.run_dir(state) / "audio"
        segs = {}
        for s in state["shot_list"]["shots"]:
            dur = s["t"][1] - s["t"][0]
            info = V.synthesize(self.cfg, s.get("vo", ""), state["language"], rd / f"{s['id']}.wav", fallback_sec=dur)
            if info["duration"] > dur + 0.4:
                info["warning"] = f"VO {info['duration']:.1f}s longer than shot {dur:.1f}s"
            segs[s["id"]] = {**info, "start": s["t"][0]}
        return {"audio": segs, "renders": {"final": {}}}

    def dispatch_final(self, state):
        return [Send("render_final", self._render_payload(state, s, "final", False)) for s in state["shot_list"]["shots"]]

    def compose_video(self, state):
        rd = self.run_dir(state)
        sl = state["shot_list"]
        finals = state["renders"].get("final", {})
        missing = [s["id"] for s in sl["shots"] if not finals.get(s["id"], {}).get("ok")]
        if missing:
            return {"status": "failed", "errors": [f"final render failed for {missing}"]}
        total = sl["shots"][-1]["t"][1]
        video = compose.concat_shots([finals[s["id"]]["video"] for s in sl["shots"]], rd,
                                     tuple(self.cfg["output"]["resolution"]), self.cfg["output"]["fps"])
        vo = compose.build_vo([(a["path"], a["start"]) for a in state["audio"].values()], total, rd / "vo.wav")
        ass = rd / "captions.ass"
        compose.write_ass(sl["shots"], self.cfg["affiliate"]["onscreen_label"], total, ass)
        final = compose.final_mux(rd, video, vo, ass, Path(self.cfg["paths"]["inbox"]) / "music", total)
        return {"final_video": str(final)}

    def route_after_compose(self, state):
        return "report_failure" if state.get("status") == "failed" else "package_metadata"

    def package_metadata(self, state):
        m = Meter()
        prod, rd = state["product"], self.run_dir(state)
        md = self.c.llm.json(f"SCRIPT_JSON: {j(state['script'])}\nPRODUCT_FACTS_JSON: {j(prod)}", P.METADATA_WRITER,
                             "writer", meter=m, task="metadata")
        tid = self.c.affiliate.assign_tracking_id(state["run_id"])
        url = self.c.affiliate.link(prod, tid)
        disc = self.cfg["affiliate"]["disclosure_line"]
        tags = " ".join(md.get("hashtags", []))
        yt_desc = f"{md.get('description', '')}\n\nGet it here: {url}\n\n#ad {disc}\n\n{tags}".strip()
        ig_caption = f"#ad {md.get('description', '')}\n\nLink in bio (or comment LINK and I'll DM it).\n{disc}\n\n{tags}".strip()
        meta = {"titles": md.get("titles", []), "youtube_title": (md.get("titles") or ["Untitled"])[0],
                "youtube_description": yt_desc, "instagram_caption": ig_caption,
                "pinned_comment": f"{md.get('pinned_comment', '')} {url} (#ad)".strip(), "hashtags": md.get("hashtags", []),
                "tracking_id": tid, "affiliate_url": url}
        (rd / "metadata.json").write_text(j(meta), encoding="utf-8")
        return {"metadata": meta, "budget": m.delta}

    def compliance_gate(self, state):
        res = compliance.gate(state, self.cfg)
        (self.run_dir(state) / "compliance.json").write_text(j(res), encoding="utf-8")
        return {"compliance": {**(state.get("compliance") or {}), "gate": res}}

    def route_after_gate(self, state):
        return "human_approval" if state["compliance"]["gate"]["pass"] else "report_failure"

    def human_approval(self, state):
        payload = {"run_id": state["run_id"], "video": state.get("final_video"), "product": state["product"].get("title"),
                   "script_summary": state["script"].get("summary"), "hook": state["script"].get("hook"),
                   "claims": [{"claim": c.get("claim"), "fact": state["product"]["features"][c["fact_index"]]}
                              for c in state["script"].get("claims", []) if isinstance(c.get("fact_index"), int)
                              and 0 <= c["fact_index"] < len(state["product"]["features"])],
                   "metadata": state.get("metadata"), "compliance_notes": state["compliance"]["gate"]["issues"],
                   "critic_score": (state.get("loops") or {}).get("script", {}).get("best_score")}
        self.c.db.x("INSERT OR REPLACE INTO pending_approvals VALUES (?,?,?)", (state["run_id"], j(payload), time.time()))
        decision = interrupt(payload)  # ← graph pauses here until `python run.py approve`
        if isinstance(decision, str):
            decision = {"action": decision}
        return {"approval": decision}

    def route_after_approval(self, state):
        return {"approve": "publish", "edit": "apply_edit"}.get(state["approval"].get("action"), "record_rejection")

    def apply_edit(self, state):
        notes = state["approval"].get("notes", "")
        self.c.db.x("DELETE FROM pending_approvals WHERE run_id=?", (state["run_id"],))
        return {"loops": {"script": {"history": [], "best": None, "best_score": -1,
                                     "feedback": [{"item": "human", "edit": notes}]},
                          "shots": {"history": [], "best": None, "best_score": -1, "feedback": []}},
                "attempts": reset({}), "qa": {}}

    def record_rejection(self, state):
        reason = state["approval"].get("notes") or "rejected without notes"
        self.c.store.put(("rejections",), state["run_id"], {"reason": reason, "summary": state["script"].get("summary"),
                                                             "structure": state["script"].get("structure")}, text=reason)
        self.c.db.x("DELETE FROM pending_approvals WHERE run_id=?", (state["run_id"],))
        return {"status": "rejected"}

    def publish(self, state):
        if (state.get("published") or {}).get("done"):
            return {}  # idempotent on resume
        rd = self.run_dir(state)
        md, s = state["metadata"], state["script"]
        post = rd / "post"
        post.mkdir(exist_ok=True)
        shutil.copy(state["final_video"], post / "video.mp4")
        (post / "youtube_title.txt").write_text(md["youtube_title"], encoding="utf-8")
        (post / "youtube_description.txt").write_text(md["youtube_description"], encoding="utf-8")
        (post / "instagram_caption.txt").write_text(md["instagram_caption"], encoding="utf-8")
        (post / "pinned_comment.txt").write_text(md["pinned_comment"], encoding="utf-8")
        yt_id = None
        yc = self.cfg["platforms"]["youtube"]
        if yc["enabled"] and yc["upload"]:
            yt_id = self.c.yt.upload(state["final_video"], md["youtube_title"], md["youtube_description"],
                                     [h.lstrip("#") for h in md.get("hashtags", [])], yc["privacy"])
        self.c.db.x("INSERT OR REPLACE INTO our_videos VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                    (state["run_id"], state["product_id"], s.get("structure"), s.get("hook_type"), s.get("emotion"),
                     state["shot_list"]["environment"]["preset"], state["language"], md["tracking_id"], s.get("prompt_version"),
                     j((state.get("loops") or {}).get("script", {}).get("last_scores", s.get("critic_scores", {}))),
                     yt_id, time.time(), j({}), "published" if yt_id else "ready_to_post"))
        self.c.kg.add_our_video(state["run_id"], state["product_id"], s)
        self.c.store.put(("scripts_history",), state["run_id"], {"summary": s.get("summary"), "structure": s.get("structure"),
                                                                  "hook": s.get("hook")},
                         text=s.get("summary", "") + " " + compliance.text_of(s))
        self.c.db.x("UPDATE products SET last_used=? WHERE id=?", (time.time(), state["product_id"]))
        self.c.db.x("DELETE FROM pending_approvals WHERE run_id=?", (state["run_id"],))
        return {"published": {"done": True, "youtube_id": yt_id, "post_folder": str(post)}, "status": "published"}

    def report_failure(self, state):
        rd = self.run_dir(state) if state.get("run_id") else Path(self.cfg["paths"]["runs"])
        errs = state.get("errors", [])
        (rd / "FAILED.md").write_text("# Run failed\n\n" + "\n".join(f"- {e}" for e in errs[-20:]) + "\n", encoding="utf-8")
        return {"status": "failed"}


def build_production_graph(ctx: Ctx, checkpointer=None):
    n = ProductionNodes(ctx)
    g = StateGraph(ProductionState)
    retry = default_retry()
    for name in ["pick_product", "choose_formats", "write_script", "tournament", "finalize_script", "novelty_guard",
                 "novelty_retry", "compliance_precheck", "save_shots", "render_draft", "render_final", "voice",
                 "package_metadata", "compliance_gate", "human_approval", "apply_edit", "record_rejection", "publish",
                 "report_failure"]:
        add_node(g, name, getattr(n, name), retry=retry if name in ("write_script", "tournament", "package_metadata") else None)
    add_node(g, "visual_qa", n.visual_qa, defer=True)
    add_node(g, "compose_video", n.compose_video, defer=True)

    g.add_edge(START, "pick_product")
    g.add_conditional_edges("pick_product", n.route_after_pick, ["choose_formats", END])
    g.add_conditional_edges("choose_formats", n.fan_out_scripts, ["write_script"])
    g.add_edge("write_script", "tournament")
    g.add_conditional_edges("tournament", n.route_after_tournament, ["script_evaluate", "report_failure"])
    # L1 script refine loop: evaluate ⇄ generate, exits to finalize_script (best-so-far on give-up)
    add_refine_loop(g, ctx.cfg, "script", n.script_generate, n.script_evaluate, on_accept="finalize_script", retry=retry)
    g.add_edge("finalize_script", "novelty_guard")
    g.add_conditional_edges("novelty_guard", n.route_after_novelty, ["compliance_precheck", "novelty_retry", "report_failure"])
    g.add_edge("novelty_retry", "choose_formats")
    g.add_conditional_edges("compliance_precheck", n.route_after_precheck, ["shots_generate", "script_generate", "report_failure"])
    # L1 shot-plan refine loop: generate ⇄ validate
    add_refine_loop(g, ctx.cfg, "shots", n.shots_generate, n.shots_evaluate, on_accept="save_shots", retry=retry)
    g.add_conditional_edges("save_shots", n.dispatch_draft, ["render_draft", "report_failure"])
    g.add_edge("render_draft", "visual_qa")
    g.add_conditional_edges("visual_qa", n.route_after_qa, ["render_draft", "voice", "report_failure"])
    g.add_conditional_edges("voice", n.dispatch_final, ["render_final"])
    g.add_edge("render_final", "compose_video")
    g.add_conditional_edges("compose_video", n.route_after_compose, ["package_metadata", "report_failure"])
    g.add_edge("package_metadata", "compliance_gate")
    g.add_conditional_edges("compliance_gate", n.route_after_gate, ["human_approval", "report_failure"])
    g.add_conditional_edges("human_approval", n.route_after_approval, ["publish", "apply_edit", "record_rejection"])
    g.add_edge("apply_edit", "script_generate")
    g.add_edge("publish", END)
    g.add_edge("record_rejection", END)
    g.add_edge("report_failure", END)
    return g.compile(checkpointer=checkpointer)
