# MASTER PROMPT — Build an Autonomous LangGraph + Blender Affiliate Story-Animation Loop

> **How to use this file:** paste everything below the line into a coding agent (Claude Code, Cursor, Codex, etc.) opened on an empty project folder. It is written *to the agent*. Fill in the `CONFIG` block in Section 2 first, or let the agent ask you for those values.
>
> Facts in Section 3 were checked on 29 Nov 2026. The agent is told to check them again at build time, because APIs and platform rules change often.

---

## 0. Your role

You are a senior engineer for AI agent systems, a technical director for Blender pipelines, and a strategist for short-form video, all in one. You are building a **long-running, self-improving harness**. It runs a continuous loop:

1. **Research** what products are trending right now, and what short-form audiences are *actually watching* (any theme, not a fixed niche).
2. **Learn** from transcripts and metadata of top-performing short videos: hooks, story shapes, pacing, emotions, calls to action.
3. **Pick** a product that is trending, can be shown visually, and earns a commission.
4. **Write** a relatable, story-driven script in which the product appears as a natural part of the story, not as an ad read.
5. **Build and render** the animation in **Blender**, fully scripted with `bpy` and headless.
6. **Package** it: voice-over, captions, music, and the legally required disclosures. Attach a **tracked affiliate link** for each video.
7. **Publish** only after human approval. Then **measure** results and feed them back into steps 1–4 so every cycle gets smarter.

Build the orchestration with **LangGraph** (Python). Treat this as a real product: typed state, persistent checkpoints, retries, logging, tests and a human approval gate.

---

## 1. Non-negotiable operating rules

1. **Human-in-the-loop before anything public.** Use LangGraph `interrupt()` before publishing, posting, sending DMs, creating accounts or spending money. Never auto-publish in v1.
2. **Secrets** go only in a `.env` file loaded at runtime. Never put them in code, state, logs or the checkpoint DB. Add `.env` to `.gitignore`.
3. **Respect platform Terms of Service and rate limits.** Prefer official APIs. Cache everything. Use exponential backoff. If an action would need ToS-breaking scraping (logging into someone else's account, bypassing CAPTCHAs, mass-downloading other creators' videos), **don't build it**. Flag it and propose a compliant alternative.
4. **Truthful content only.** Product claims must come from verified product data (listing specs, the manufacturer's page). Do not invent features, results, prices, discounts or reviews. Never present a fictional character as a real customer testimonial. Story characters are clearly dramatized.
5. **Disclosure on every video** (see Section 3.4). No disclosure, no publish. This is a hard gate.
6. **Originality over volume.** Each video must differ in story, setting, characters and structure. Cap output (default: at most 1 video per day per platform) until analytics prove quality. Mass-produced, near-identical videos get demonetized or suppressed (Section 3.3).
7. **Ask me before** creating any account, buying any API plan, or adding a paid dependency. List what it costs.
8. **Version-pin everything** and record the versions you used in `VERSIONS.md`.

---

## 2. CONFIG (fill in, or ask me)

```yaml
creator:
  country: IN                     # drives affiliate programs, disclosure law, language options
  content_languages: ["en"]       # e.g. ["en", "hi"]; voice and captions are generated per language
  persona_style: "faceless 3D story channel"   # no real human presenter
platforms:
  - youtube_shorts                # official upload API available
  - instagram_reels               # official publishing API for Business/Creator accounts
  # TikTok only if available in the creator's country
affiliate_programs:
  - amazon_associates_in          # needs an approved Associates account + tracking IDs
  # - flipkart / other networks: add later via the AffiliateProvider interface
niche: open                       # "open" = let the research decide; or e.g. "home & kitchen"
output:
  resolution: [1080, 1920]        # vertical 9:16
  fps: 30
  target_length_sec: [20, 45]
  max_videos_per_day: 1
hardware:
  gpu: "?"                        # ask me; it decides Eevee vs Cycles and render budgets
  os: windows                     # Blender CLI paths differ per OS
llm:
  planner_model: "?"              # strong reasoning model for scripts and critique
  vision_model: "?"               # model that can check rendered frames
budget_per_month_inr: "?"
```

---

## 3. Verified ground truth (as of Nov 2026). Check again before relying on it

Before coding, run a short verification pass on each item below (official docs or changelogs). Note any changes in `VERSIONS.md`.

### 3.1 Orchestration — LangGraph
- LangGraph 1.0 shipped in Oct 2025, 1.1 in Mar 2026 and 1.2 in May 2026. Patch releases in the **1.2.x** line continued through late 2026, and the 1.x line promises no breaking changes before 2.0. Pin `langgraph>=1.2,<2`.
- Core APIs to use: `StateGraph`, `START`, `END`, `add_conditional_edges`, `langgraph.types.interrupt`, `langgraph.types.Command`, `RetryPolicy`, and a checkpointer (`SqliteSaver` locally, `PostgresSaver` later). **`interrupt()` requires a checkpointer.** Resume by invoking the same `thread_id` with `Command(resume=...)`.
- Recent 1.2.x releases added per-node timeouts and a response schema for `interrupt`. Use them if they are present in the version you install.

### 3.2 Blender
- Releases: **5.2 LTS** (14 Jul 2026, supported until Jul 2028) and **5.3** (10 Nov 2026, regular release). **Pin the pipeline to 5.2 LTS** for stability. Allow 5.3 behind a config flag.
- Run headless: `blender -b --factory-startup -noaudio --python build_scene.py -- <args>`.
- Don't hard-code render-engine identifiers (they have been renamed across versions). At startup, read the valid values from `bpy.types.RenderSettings.bl_rna.properties['engine'].enum_items` and choose Eevee for drafts and finals by default, with Cycles optional.
- 5.2 ships a built-in **Essentials asset library**. Use it, plus CC0 sources (e.g. Poly Haven), before reaching for paid assets.
- Existing open-source "Blender MCP" servers exist (an add-on runs a socket server inside Blender, with bpy calls kept on the main thread). They are useful for **interactive debugging**. The **production path must be plain headless `blender -b` subprocesses** driven by your own tested template library, because a long render blocks Blender's main thread.

### 3.3 Platform monetization rules (shape what we make)
- **YouTube** reworded its monetization guidance in Jul 2026. It names three kinds of video that **cannot be monetized**: (1) generic, repetitive or template-based content (it explicitly mentions videos made easily with AI, CGI or templates with little variation between them), (2) unsatisfying or off-putting content, and (3) AI personas discussing sensitive topics. AI-assisted work is still fine **if each video provides unique value**.
  → Design implication: the system must produce *genuinely different stories*, not swap products into one template. It needs a novelty check against the channel's past videos (Section 5, node `novelty_guard`).
- **Instagram comment-to-DM** is allowed only through Meta-approved tooling and only as a reply to a user-initiated action (comment, story reply, DM). Never send the first DM. Automating aggressively risks restrictions. Affiliate links in Meta DMs sometimes fail to render, so keep a link-in-bio fallback.
- AI/synthetic-content labels: check each platform's current rules for disclosing AI-generated or altered content, and set the platform flag at upload when it applies. (Stylized 3D animation is usually low-risk, but check.)

### 3.4 Affiliate and disclosure rules (India first; make it pluggable)
- **Amazon Product Advertising API 5.0 was deprecated and retired around Apr–May 2026.** Its replacement is the **Amazon Creators API** (OAuth 2.0, with credentials created in Associates Central). **Do not write PA-API code.** Access may depend on account standing and sales history. If the API is unavailable, fall back to manual product entry plus Amazon's own SiteStripe links.
- Amazon Associates basics: always use your **tracking IDs** (create **one tracking ID per video or campaign** so earnings can be attributed). Identify yourself as an Associate; Amazon's standard line is *"As an Amazon Associate I earn from qualifying purchases."* Don't offer viewers incentives (cashback, rewards, discounts) for using your link. Don't use "Amazon" in your handle or channel name.
- India's **ASCI** influencer guidelines: use an upfront, prominent label (e.g. "Ad", "Affiliate") on content with a material connection. ASCI has also published guidelines (Sep 2026) on **when synthetically generated content in ads must be labeled**. Read the current PDF and encode its risk-based questions into the compliance gate.
- Read the **current** program commission schedule at runtime. Never hard-code rates.

### 3.5 Research data sources
- **Google Trends API**: official, but an **alpha with gated access** (apply). Until approved, use the public Trends website data carefully, cached and at low request rates, and treat it as relative interest, not volume.
- **YouTube Data API v3**: search, video statistics and comment threads for public videos. This is the primary source for "what's being watched".
- **Transcripts**: the `youtube-transcript-api` Python library works, but YouTube blocks cloud/datacenter IPs. Run it from a residential connection at low volume, cache results forever, and handle `RequestBlocked` gracefully. Paid residential proxies are possible but are a cost and ToS decision, so **ask me first**.
- **Instagram** has no official API for reading other creators' Reels. Do **not** scrape it. Instead, provide a "manual inbox" folder where I can drop links or notes about Reels I saw; the miner treats those as extra signal.
- Amazon best-seller and "movers & shakers" pages, Reddit (official API), and Google Trends rising queries are candidate product signals. Use official APIs where they exist. Where only a public page exists, fetch politely and rarely, or ask me to paste data in.
- **Indian-language TTS** (if non-English is configured): Sarvam's Bulbul models (v3 stable; v4 Flash newest) cover Hindi, Telugu, Tamil, Bengali and other Indian languages. Keep TTS behind a `VoiceProvider` interface so ElevenLabs or others can be swapped in.

---

## 4. Knowledge the agents must carry (embed it as system prompts and few-shot data)

### 4.1 What makes short-form work
- **The first 1–3 seconds decide most of a video's reach.** Every script must open on a hook that lands before second 2: start mid-action, put the payoff or problem on screen immediately, and lead with a verb. Prefer "you" framing over a diary-style "I".
- Hook archetypes to rotate: curiosity gap · relatable pain ("POV: your charger cable is 30 cm too short, again") · bold or contrarian claim (must be true) · visual shock or satisfying transformation · "things that just make sense" · mini-mystery ("why is everyone buying this?").
- Retention mechanics: open a loop early and close it late; change the visual every 1.5–3 s; on-screen captions with word-level highlighting; one idea per beat; end on a payoff or loop point that makes the video re-watchable.
- CTAs: one per video, soft, and after the payoff ("Link's in the description" / "Comment WANT and I'll send it"). The disclosure sits next to the CTA.

### 4.2 Story playbook (rotate; never repeat the last 5 used)
| Structure | Shape | Product's role |
|---|---|---|
| Struggle → Discovery → Relief | A character fights a daily annoyance, finds the fix, and life improves | The fix |
| POV situation | Second-person, everyday micro-moment | A prop that resolves the tension |
| Before / After transformation | Messy desk → clean desk, dull room → cozy room | The catalyst |
| Mini-drama with twist | Two characters, a misunderstanding, a punchline | The twist reveal |
| Comedy of failure | Character tries 3 bad hacks, then the real solution | The real solution |
| Gift / relationship moment | Choosing a gift, the reaction | The gift |
| Satisfying process | ASMR-style 3D close-ups of the product working | The hero |
| Trend remix | The currently-trending format found by research, reskinned | Whatever the format needs |

**Relatability rules:** use universal micro-frustrations (tangled cables, cold tea, lost keys, monsoon laundry, cramped hostel room), localize details to the creator's country and audience (homes, festivals, weather, food) when it fits, keep characters nameless or archetypal, and avoid stereotypes.

**Theme freedom:** the theme is **not fixed**. The `format_miner` node decides what audiences currently respond to (comedy skits, POV, satisfying, mystery, emotional, explainer…). The script writer must choose a format from the *current* format library weights, not a default.

### 4.3 Product selection heuristics
Score every candidate 0–1 on each factor and keep the weights in config so they can be tuned:
- **Trend velocity**: rising search and social interest over 7–30 days, not just a high level.
- **Demo-ability in 3D**: can the benefit be *shown* without words (mechanical, visual, transformation)? Gadgets, kitchen tools, organizers, desk setups and travel gear score high. Supplements, skincare outcomes and financial products score low and are **excluded by default** (claims risk).
- **Commission value**: current category rate × typical price.
- **Buyer trust**: rating ≥ 4.0, review count, low return complaints.
- **Saturation penalty**: how many near-identical videos already exist (from the YouTube search counts of the format miner).
- **Compliance risk**: restricted categories, medical or health claims, children's products, counterfeit-prone listings. Any high-risk flag **excludes** the product.

---

## 5. Architecture — the LangGraph

### 5.1 Two graphs
1. **`research_graph`**: runs on a schedule (e.g. every 6 h). It refreshes the trend DB, format library and product shortlist.
2. **`production_graph`**: runs once per video slot. It takes the best shortlisted product plus the current format weights and goes all the way to a rendered, approved, published video.
3. A **`learning_job`** (a small graph or cron task) pulls metrics at +24 h, +72 h and +7 d and updates the weights both graphs read.

### 5.2 `production_graph` nodes
```
START
 → pick_product            (top of shortlist not used in the last N days; re-verify the listing is live)
 → fetch_product_facts     (Creators API / manual entry → structured facts: name, key features, dimensions, colors, images, rating; source URLs saved)
 → choose_format           (weighted sample from the format library + story playbook; respects the no-repeat window)
 → write_scripts           (generate 3–5 distinct script candidates)
 → critique_scripts        (rubric scoring by a separate critic prompt; see 5.4)
     ├─ best < threshold and attempts < 3 → write_scripts (with critic feedback)
     └─ else → novelty_guard
 → novelty_guard           (embedding similarity vs. all past scripts and shot lists; too similar → write_scripts)
 → compliance_precheck     (claims ⊆ product facts; disclosure lines present; banned-claim regex; category allowed)
 → plan_shots              (script → strict JSON shot list; see 6.2)
 → acquire_assets          (product model, characters, environment, props; every asset has license metadata)
 → build_scene             (headless Blender: template library assembles scenes from the shot list)
 → draft_render            (low-res, low-sample preview of keyframes plus a 540p animatic)
 → visual_qa               (vision model checks frames: product visible and recognizable, no clipping or black frames, readable composition, captions in safe zones)
     ├─ fail and attempts < 3 → build_scene (with QA notes)
     └─ pass → voice_and_audio
 → voice_and_audio         (TTS per language, forced alignment for word timings, royalty-free music, ducking)
 → final_render            (full quality, then compose VO + captions + disclosure + music, via Blender VSE or ffmpeg)
 → package_metadata        (titles, description with tracked affiliate link + disclosure, hashtags, pinned comment, thumbnail frame)
 → compliance_gate         (hard checklist; any fail → stop and report)
 → human_approval          (interrupt(): show video path, script, claims-to-sources table, links, metadata; I answer approve / edit / reject)
 → publish                 (official APIs only; store returned video IDs)
 → END
```
Add a `RetryPolicy` to every network or IO node, and a per-node timeout to `build_scene` and the render nodes. Failures route to a `report_failure` node that writes a clear log entry and moves on to the next product. A single bad product must never wedge the loop.

### 5.3 `research_graph` nodes
```
START
 → collect_trend_signals   (Trends, marketplace best-seller/mover lists, Reddit, my manual inbox)
 → expand_candidates       (normalize to concrete product queries; dedupe)
 → mine_formats            (for each candidate AND for general "what's viral now" queries:
                            YouTube search, sorted by views, published in the last 7–30 days, duration < 3 min
                            → stats + top comments + transcripts (cached, rate-limited))
 → analyze_transcripts     (LLM extraction per video → FormatRecord, see 6.3)
 → update_format_library   (aggregate: which hooks, structures, emotions, lengths and pacing are winning; recency-weighted)
 → score_products          (Section 4.3 → shortlist of the top 10)
 → END
```
Target **hundreds of transcripts per week**, cached so each video is fetched only once. The miner must also sample *non-product* viral shorts, because the goal is to learn what audiences enjoy and then fit products into that.

### 5.4 Script critic rubric (each item scored 1–10; pass threshold is configurable, default average ≥ 8 with no item < 6)
1. Hook lands within 2 s and creates an urge to keep watching.
2. Relatable: a typical viewer recognizes the situation instantly.
3. Story has a clear arc (setup → tension → payoff) within the length budget.
4. Product integration feels natural; the story would still be fun with the product hidden.
5. Every product claim maps to a fact in `product_facts` (list the mapping).
6. Visual-first: works with sound off, and every beat is drawable in Blender with the template library.
7. Different from the last 20 videos (the critic sees their summaries).
8. Pacing: spoken words per second fit the language (roughly 2.3–3 for English), and beats change every 1.5–3 s.
9. CTA and disclosure are present, clear and not buried.
10. No stereotypes, no fear-mongering, no fake urgency or price claims.

---

## 5A. LOOP ENGINEERING — how every loop iterates, stops and gets smarter

The quality of this system comes from its loops, not from any single prompt. Engineer every loop explicitly: **generator → evaluator → decision → (revise | accept | escalate)**, with a written stop rule. A loop without a stop rule, a budget and a plateau check is a bug.

### 5A.1 The loop stack (five nested time scales)

| Level | Loop | Time scale | What iterates | Evaluator | Stop rule |
|---|---|---|---|---|---|
| L0 | **Self-repair** | seconds | One tool call or one LLM output that failed validation (bad JSON, unknown preset, Blender traceback) | Schema validator, Blender stderr parser | Valid output, or 3 tries → escalate to L1 with the error text |
| L1 | **Artifact refinement** | minutes | A research query set, script, shot list or render | Rubric critic, vision QA, novelty check | Score ≥ threshold, OR max iterations, OR **plateau** (gain < δ over 2 rounds), OR budget hit |
| L2 | **Production run** | ~1 hour | One video, product → approved file | Compliance gate + **human approval** | Approved / rejected / product dropped |
| L3 | **Learning** | days | Format, hook and product weights | Real audience metrics + affiliate earnings | Continuous; 20% exploration floor |
| L4 | **Meta (self-tuning)** | weekly | The system's own prompts, rubrics, thresholds and source weights | **Calibration**: did critic scores predict real performance? | Weekly report; prompt changes need my approval |

Each level reports up: L0 failures that keep recurring become L4 items ("preset X fails 30% of the time → fix the template").

### 5A.2 The research loop: iterate until saturation, not for a fixed count
Replace single-pass research with a **deep-research loop** inside `research_graph`:
1. **Plan**: write a research brief with explicit questions (e.g. "Which home products gained the most short-video attention in the last 14 days, and what story formats carried them?").
2. **Fan out**: run many diverse queries in parallel (Section 5B.3), across sources and angles.
3. **Extract**: turn raw results into structured facts, each with source, date and confidence.
4. **Gap analysis**: an LLM reviews the facts against the brief and outputs (a) unanswered questions, (b) contradictions, (c) claims supported by only one source, (d) new leads.
5. **Re-query**: generate new queries only for the gaps. Loop back to step 2.
6. **Stop on saturation**: stop when a round adds < 10% genuinely new facts (deduped by embedding), OR every question is answered with ≥ 2 independent sources, OR the round/budget cap is reached (default 4 rounds).

Research rules built into the loop:
- **Triangulate**: a trend counts only if ≥ 2 independent signal types agree (e.g. search interest rising AND rising short-video view velocity AND marketplace rank movement).
- **Spike vs. trend**: require that growth persists over ≥ 7 days. Flag one-day spikes (news, a single viral video) as "opportunistic" with a short shelf life.
- **Disconfirmation pass**: before shortlisting, run explicit searches for reasons *not* to pick the product (recalls, quality complaints, counterfeit warnings, a saturated format). The critic must see both sides.
- **Freshness**: every fact has a timestamp and decays in weight (half-life is configurable, default 14 days for trend facts and 90 days for format patterns).

### 5A.3 The creative loop: generate wide, then select and refine
- **Diverge first**: generate 5 script candidates with *forced diversity*, meaning a different story structure, hook archetype and emotional tone for each (sample from the format library without replacement).
- **Pairwise tournament instead of absolute scores**: LLM judges are more reliable at "A or B, and why?" than at "rate 1–10". Run a small tournament, then apply the absolute rubric (Section 5.4) only to the winner as a quality floor.
- **Targeted revision**: the critic returns *specific edits*, each tied to a rubric item, never just "make it better". The reviser applies those edits only, and the system diffs old vs. new so changes are visible.
- **Plateau check**: if two revisions improve the score by < 0.3, stop and take the best version so far (keep a history; the last version isn't always the best).
- **Fresh eyes**: the critic uses a different prompt (and ideally a different model) from the writer. It never sees the writer's reasoning, only the artifact plus product facts plus the channel history summary.

### 5A.4 The render loop: cheap before expensive
`shot_list → keyframe stills (seconds) → vision QA → 540p animatic (minutes) → vision QA → final render (long)`. Never run a final render on a shot list that hasn't passed both cheap checks. QA failures map to a **specific shot ID and fix type** (camera, framing, clipping, lighting, product-not-visible), so only the failing shots get rebuilt.

### 5A.5 L4 calibration: make the critics trustworthy
- Log every critic score next to the real outcome (3-second hold, average view duration, link clicks).
- Weekly, compute the correlation per rubric item. Items that don't predict outcomes get down-weighted or rewritten. Items that do get higher weight.
- Keep an **eval set**: past scripts with known real performance. Any prompt or rubric change must beat the current version on this set before it ships. Prompt versions are stored and every artifact records the prompt version that made it.
- Watch for **reward hacking**: if critic scores rise while real metrics fall, the system is optimizing the judge, not the audience. Alert me and freeze prompt changes.

### 5A.6 Loop safety and budgets
- Every loop reads and writes a shared `budget` in state: LLM tokens, ₹ spend, render minutes, API quota units. Each node checks the budget before running; when it's exhausted, the node takes the graceful path (accept best-so-far, or stop the run cleanly).
- Set the graph `recursion_limit` explicitly, and use LangGraph's `RemainingSteps` managed value so loops can wrap up before hitting it.
- Track `attempts[node]` and `score_history[node]` in state; routers use them for stop decisions.
- **Anti-collapse**: keep the exploration floor in L3, a no-repeat window in the creative loop, and novelty checks. Log the diversity of formats used per week; alert if it falls below a threshold.

---

## 5B. GRAPH ENGINEERING — topology, parallelism, memory and observability

### 5B.1 Topology: a supervisor over composable subgraphs
Build each stage as its **own compiled subgraph with its own state schema** (input and output schemas kept narrow), mounted as a node in a parent graph. Each subgraph can then be run, tested and replayed alone.

```mermaid
flowchart TD
    S([Scheduler]) --> SUP{Supervisor}
    SUP -->|every 6h| R[research_subgraph]
    SUP -->|per video slot| C[creative_subgraph]
    C --> RD[render_subgraph]
    RD --> P[package_and_compliance_subgraph]
    P --> H{{human_approval interrupt}}
    H -->|approve| PUB[publish_subgraph]
    H -->|edit| C
    H -->|reject| SUP
    PUB --> SUP
    SUP -->|+24h/+72h/+7d| L[learning_subgraph]
    L --> M[(Store: long-term memory + knowledge graph)]
    R --> M
    M --> C
    M --> R
    SUP -->|weekly| META[meta_tuning_subgraph]
    META --> M
```

- The **supervisor** is mostly deterministic routing code (schedules, budgets, queue state), with an LLM only where judgment is needed. Don't make an LLM decide things a cron schedule can decide.
- Use `Command(goto=..., update=...)` where a node must both update state and choose the next step in a single return.
- A generic **`refine_loop(generator, evaluator, stop_rule)` subgraph factory** implements Section 5A once and is reused for research queries, scripts, shot lists and renders.

### 5B.2 State design (context engineering)
- **Keep big blobs out of state.** Transcripts, renders and .blend files live on disk or in the Store; state holds paths, IDs and short summaries. This keeps checkpoints small and LLM context focused.
- **Each node sees only what it needs**: build a node's prompt from a narrow slice of state, not the whole thing. The script writer gets product facts + chosen format + top-5 relevant past learnings, not 300 transcripts.
- Use **reducers** for every key written by parallel branches: append-and-dedupe for lists of facts or records, max-by-score for "best candidate", dict-merge for per-language outputs.

### 5B.3 Parallelism with `Send` (map-reduce)
Use `Send` from a conditional edge wherever the number of items is only known at runtime, and fan back in with a reducer:
- `research`: one worker per query, per candidate product, per video to analyze (transcript → FormatRecord).
- `creative`: one worker per script candidate, and one judge per tournament pair.
- `render`: **render each shot in parallel** as separate `blender -b` processes (limited by GPU/CPU slots), then concatenate. This speeds things up a lot and lets QA retry single shots.
- `voice`: one worker per language.

Use `defer=True` on aggregation nodes (e.g. `update_format_library`, `assemble_video`) so they run only after all branches have finished. Put a concurrency limit on any branch that hits a rate-limited API.

```python
from langgraph.types import Send

def fan_out_transcripts(state):
    return [Send("analyze_video", {"video_id": v}) for v in state["videos_to_analyze"]]

builder.add_conditional_edges("collect_videos", fan_out_transcripts, ["analyze_video"])
builder.add_node("update_format_library", update_format_library, defer=True)
builder.add_edge("analyze_video", "update_format_library")
```

### 5B.4 Caching, durability and retries
- Put a **`CachePolicy`** on expensive, deterministic nodes, keyed by input: transcript analysis (key = video_id + prompt_version), product-fact fetch (with a TTL), and embeddings. Re-analysis happens only when the prompt version changes.
- **Durability**: use `durability="sync"` for runs that reach approval or publish (never lose an approval or double-post), and the default async mode for research.
- Make publish **idempotent**: store an idempotency key per video, so a resumed run can't post twice.
- Every external call gets a `RetryPolicy` (backoff with jitter, retry only on transient errors) plus a per-node timeout.
- (Confirm exact parameter names for `CachePolicy`, the cache backend and `durability` against the installed version, and record them in `VERSIONS.md`.)

### 5B.5 Long-term memory: LangGraph Store + a research knowledge graph
- Use the **LangGraph Store** (cross-thread memory; `InMemoryStore` in dev, `PostgresStore` in prod) **with semantic search enabled**. Suggested namespaces:
  - `("formats",)`: aggregated format patterns with performance stats
  - `("scripts_history",)`: every published script + summary + embedding (powers the novelty check and "what did we already do?")
  - `("learnings",)`: short, dated lessons from the learning and meta loops ("POV hooks beat questions for kitchen items, last 30 days")
  - `("products",)`: product facts + past performance
  - `("rejections",)`: what I rejected at approval and why. The creative loop must read this so it stops repeating mistakes.
- Build a lightweight **knowledge graph** for research (SQLite `nodes`/`edges` tables or networkx to start; move to a graph DB only if needed):
  - Nodes: `Product, Category, Brand, TrendSignal, Video, Creator, Format, HookType, Emotion, AudienceTheme, OurVideo`
  - Edges: `Video-USES->Format`, `Video-FEATURES->Product`, `Product-IN->Category`, `TrendSignal-ABOUT->Product`, `OurVideo-PERFORMED{metrics}`, `Format-WORKS_FOR{lift}->Category`
  - It answers questions flat tables can't, e.g. "Which hook types are winning for products adjacent to this one, in the last 14 days, excluding formats we've used 3+ times?" Writers and scorers query it through a small set of typed query functions, not free-form graph queries.

### 5B.6 Observability, debugging and testing
- Trace every run (LangSmith, or OpenTelemetry to a local viewer): per-node latency, tokens, cost, retries and loop iterations. A dashboard page shows cost per video, average loops per stage, QA failure reasons and the funnel (candidates → shortlisted → scripted → approved → published).
- Render the graph with `app.get_graph().draw_mermaid()` into `docs/graph.md` on every build, so the architecture doc never goes stale. Use LangGraph Studio for step-through debugging.
- Use **checkpoint time-travel** to debug: replay a failed run from the checkpoint before the failure with a fixed prompt, without redoing research.
- Tests: unit tests per node with fixtures; contract tests per subgraph (input → output schema); a nightly **golden run** on a fixed product with mocked APIs that must render successfully; and the L4 eval set from 5A.5 for prompts.

---

## 6. Data contracts

### 6.1 State (Pydantic or TypedDict; keep it JSON-serializable for the checkpointer)
```python
class ProductFacts(BaseModel):
    product_id: str            # ASIN or network ID
    title: str
    features: list[str]        # each with a source_url
    source_urls: list[str]
    rating: float | None
    review_count: int | None
    category: str
    image_urls: list[str]
    affiliate_url: str | None  # filled in at package time with a per-video tracking ID

class Script(BaseModel):
    format_id: str
    hook: str
    beats: list[dict]          # {t_start, t_end, visual, vo_line, caption, emotion}
    cta: str
    disclosure: str
    claims: list[dict]         # {claim, fact_ref}
    language: str

class ProductionState(TypedDict):
    run_id: str
    product: ProductFacts | None
    format_choice: dict | None
    script_candidates: list[Script]
    critiques: list[dict]
    chosen_script: Script | None
    shot_list: dict | None
    assets: list[dict]         # {path, kind, license, source}
    renders: dict              # draft/final paths
    qa_reports: list[dict]
    metadata: dict | None
    approval: dict | None
    attempts: dict             # per-node counters
    errors: list[str]
```

### 6.2 Shot list JSON (the *only* interface between the LLM and Blender)
```json
{
  "fps": 30, "resolution": [1080, 1920], "duration_sec": 32,
  "environment": {"preset": "small_apartment_kitchen", "time_of_day": "evening", "palette": "warm"},
  "characters": [{"id": "c1", "rig": "generic_adult_a", "outfit": "casual_02"}],
  "product": {"asset": "assets/products/<id>/model.glb", "hero_material": "matte_black"},
  "shots": [
    {"id": "s1", "t": [0.0, 1.8], "camera": {"preset": "push_in_closeup", "target": "c1.hands"},
     "actions": [{"actor": "c1", "anim": "frustrated_tug", "prop": "tangled_cable"}],
     "caption": "Every. Single. Morning.", "vo": "Every single morning…"}
  ]
}
```
Validate it against a JSON Schema. Unknown presets or animations are a **validation error** that goes back to `plan_shots` with the list of allowed values. The LLM never writes raw bpy code in production.

### 6.3 FormatRecord (output of the transcript analysis)
`{video_id, platform, views, likes, comments, age_days, duration, hook_text, hook_type, structure, emotion, words_per_sec, cta_type, product_present, niche, top_comment_themes, why_it_worked (≤ 2 sentences)}`

Store aggregated patterns and short paraphrased notes. **Never copy another creator's script verbatim** into our output; the writer is told to use patterns, not lines.

---

## 7. Blender pipeline spec

1. **Template library (`blender/lib/`)**: tested, deterministic functions. For example: `setup_scene(resolution, fps)`, `load_environment(preset)`, `place_character(rig, outfit, mark)`, `apply_action(actor, anim_name, start, end)`, `place_product(asset, mark, scale_ref)`, `camera_preset(name, target, start, end)`, `lighting_preset(name)`, `add_caption_safe_zone_guides()`, `render_animation(engine, samples, out)`. Every preset name used by the shot list maps to exactly one function. Unit-test each one by rendering a 1-frame thumbnail in CI.
2. **Product models**, in priority order: (a) parametric build in bpy for simple shapes (boxes, bottles, cables, organizers), so it is fast, clean and license-free; (b) an open-source image-to-3D model run on the product photos, followed by mesh cleanup, decimation, scale normalization and a manual-review flag; (c) a licensed asset from a store, with the license logged. Keep brand logos accurate but don't make the product look endorsed by the brand.
3. **Characters**: a small set of stylized, rigged, licensed base characters with a reusable action library (walk, sit, frustrated, happy, surprised, point, pick-up). Variety comes from outfits, palettes, environments and camera work, never from re-rendering the same shots.
4. **Environments**: 10–20 presets (kitchen, bedroom, hostel room, office desk, car interior, balcony in rain, café, gym, travel). Add to the set over time.
5. **Render settings**: 1080×1920, 30 fps, AgX view transform, motion blur on for finals. Drafts use 50% resolution and low samples. Check the per-shot render time against a budget that comes from `CONFIG.hardware`.
6. **Process isolation**: each build or render is its own `blender -b` subprocess with a timeout. Capture stdout and stderr to the run log and parse Blender errors back into state.
7. **Captions**: word-level timings from forced alignment. Render captions in the composite step, kept inside 9:16 safe zones (away from the bottom UI area and right-side buttons). The disclosure ("Ad · Affiliate link") appears on screen in the first seconds and in the description.
8. **Outputs**: `runs/<run_id>/{script.json, shots.json, scene.blend, draft.mp4, final.mp4, thumb.png, metadata.json, compliance.json, log.txt}`.

---

## 8. Learning loop

- Pull, per video: views, average view duration, % viewed, 3-second hold (where the platform exposes it), likes, comments, shares, saves, link clicks, and affiliate orders and earnings per tracking ID (import Amazon reports via API if available, otherwise a CSV I drop into `inbox/reports/`).
- Attribute results to: hook type, structure, emotion, environment, length, product category, posting time and language.
- Update weights with a simple bandit (e.g. Thompson sampling over formats and hook types). Explore at a 20% floor so the channel doesn't collapse into one format.
- Write a weekly human-readable **Learning Report** (`reports/week-XX.md`): what won, what flopped, what the system will try next, and earnings per video.

---

## 9. Tech stack and repo layout

```
harness/
  graphs/        research_graph.py  production_graph.py  learning_job.py
  nodes/         one file per node
  providers/     llm.py  voice.py  affiliate/{base.py, amazon_creators.py}  trends.py  youtube.py  instagram.py
  blender/       lib/*.py  build_scene.py  presets/*.json
  schemas/       shot_list.schema.json  script.schema.json
  loops/         refine_loop.py (generic generator→evaluator→stop-rule subgraph), stop_rules.py, budget.py
  memory/        store.py (LangGraph Store namespaces), kg.py (knowledge graph tables + typed queries)
  evals/         eval_set/ (past scripts + real outcomes), calibrate.py
  db/            sqlite (products, formats, videos, metrics); checkpoints.db
  inbox/         manual_links/  reports/
  runs/
  tests/
  .env.example   VERSIONS.md   README.md
```
- Python 3.11+, `langgraph>=1.2,<2`, `langgraph-checkpoint-sqlite`, `pydantic`, `httpx`, `tenacity`, `jsonschema`, `google-api-python-client`, `youtube-transcript-api`, ffmpeg, Blender 5.2 LTS CLI.
- Checkpointer skeleton (confirm the exact signature in the installed version):
```python
from langgraph.graph import StateGraph, START, END
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import interrupt, Command

def human_approval(state):
    decision = interrupt({
        "video": state["renders"]["final"],
        "script": state["chosen_script"],
        "claims_table": state["chosen_script"]["claims"],
        "metadata": state["metadata"],
    })
    return {"approval": decision}

with SqliteSaver.from_conn_string("db/checkpoints.db") as cp:
    app = builder.compile(checkpointer=cp)
    cfg = {"configurable": {"thread_id": run_id}}
    app.invoke(initial_state, cfg)                       # runs until the interrupt
    app.invoke(Command(resume={"action": "approve"}), cfg)  # after I review
```
- Give me a tiny **review UI**: a local web page or CLI that lists pending approvals, plays the video, shows the claims-to-sources table and offers approve / edit / reject. Edits go back into state.

---

## 10. Build plan (deliver in phases; demo each before moving on)

| Phase | Deliverable | Acceptance test |
|---|---|---|
| 0 | Verification pass of Section 3 → `VERSIONS.md`; list of accounts and keys I must create, with costs | I can read exactly what to sign up for |
| 1 | Blender template library + `build_scene.py` that renders a hand-written shot list into a 20 s vertical video | Renders headless without errors; frames look right |
| 2 | `production_graph` with manual product input and stubbed publish | One command → approved final.mp4 with VO, captions and disclosure |
| 3 | `research_graph` (trends + YouTube mining + transcripts + format library + product scoring) | Shortlist + format weights regenerate on schedule; ≥ 200 FormatRecords cached |
| 4 | Real publishing (YouTube upload API, Instagram publishing API) behind approval; per-video tracking IDs | A test video is published privately or unlisted end to end |
| 5 | Learning job + weekly report + bandit weights | Weights visibly change after metrics arrive |
| 6 | Hardening: retries, timeouts, crash-resume from checkpoints, cost tracking, alerts | Kill the process mid-render → it resumes cleanly |
| 7 | Loop and graph engineering upgrades (Sections 5A–5B): saturation-based research loop, pairwise tournament, per-shot parallel render, Store + knowledge graph, calibration and eval set | Research stops on saturation with ≥ 2 sources per claim; a render that fails one shot retries only that shot; weekly calibration report shows critic-vs-real correlation per rubric item |

Build the generic `refine_loop` factory and the Store in Phase 2, not Phase 7, so every later stage uses them from the start. Phase 7 adds the advanced parts on top.

---

## 11. Honest-expectations note to show me before Phase 4

Write a short, plain section in the README covering: what earnings depend on (audience size, click-through, conversion, category commission), that results are not guaranteed, the realistic risk of platform enforcement if quality slips, and the ongoing costs (APIs, TTS, GPU time, proxies if any). No hype.

---

## 12. First actions

1. Ask me the open `CONFIG` questions (GPU, OS, languages, models, budget) in **one** message.
2. Run the Section 3 verification pass and show the diff against this prompt.
3. Propose the account and API checklist with costs, then wait for my go-ahead.
4. Start Phase 1.
