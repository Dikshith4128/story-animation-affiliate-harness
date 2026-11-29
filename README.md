# Story-Animation Affiliate Harness (LangGraph + Blender)

[![Python 3.11+](https://img.shields.io/badge/python-3.11+-blue.svg)](https://www.python.org/downloads/)
[![LangGraph](https://img.shields.io/badge/LangGraph-1.2+-green.svg)](https://github.com/langchain-ai/langgraph)
[![Blender 5.2 LTS](https://img.shields.io/badge/Blender-5.2_LTS-orange.svg)](https://www.blender.org/download/lts/)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

> **Team-06 | Team RoboManipal | Hardware Hackathon 3.0**

A loop that researches what short-video audiences are watching, picks a trending product, writes a relatable story, renders it in Blender, and packages it with your affiliate link and disclosures. Every video waits for **your approval** before it goes anywhere. It learns from results over time.

```
research ──► shortlist + format priors ──► produce ──► ⏸ you approve ──► post ──► learn ──┐
   ▲                                                                                      │
   └──────────────────────────── weights, lessons, rejections ◄──────────────────────────┘
```

It runs in **dry-run mode with no accounts at all**. You get fake research data, a test writer instead of the LLM, and labelled placeholder clips if Blender isn't installed. Start there, then link accounts one at a time.

---

## 1. Install (Windows)

1. **Python 3.11+**: from python.org; tick "Add python.exe to PATH".
2. **ffmpeg**: in PowerShell: `winget install Gyan.FFmpeg`, then open a new terminal and check `ffmpeg -version`.
3. **Blender 5.2 LTS**: from blender.org/download (LTS is the stable choice for automation). The harness finds it in `C:\Program Files\Blender Foundation\`; otherwise set `blender.executable` in `config.yaml`.
4. In this folder:
   ```powershell
   py -m venv .venv
   .venv\Scripts\activate
   pip install -r requirements.txt
   copy .env.example .env
   python run.py check
   ```

## 2. First dry run (no keys)

```powershell
python run.py research        # saturation research loop → reports\research-*.md
python run.py produce         # full pipeline → pauses for approval
python run.py approve         # review: approve / edit with notes / reject
```
Output goes to `runs\<run_id>\` (`final.mp4`, `script.json`, `shots.json`, `metadata.json`, `post\` folder).
To see the graph structure, run `python run.py graph` and open `docs\graph.md`.

---

## 3. What to link, in order

| # | Link this | Why | Where | Put it in |
|---|---|---|---|---|
| 1 | **Blender 5.2 LTS** | Real 3D renders instead of placeholders | blender.org | auto-detected / `config.yaml` |
| 2 | **Anthropic API key** | The LLM that writes, critiques, plans shots and checks frames | console.anthropic.com | `.env` → `ANTHROPIC_API_KEY` |
| 3 | **YouTube Data API v3 key** | Research: trending shorts, stats, comments (free 10,000 units/day; one search = 100) | Google Cloud Console → new project → enable "YouTube Data API v3" → Credentials → API key | `.env` → `YOUTUBE_API_KEY` |
| 4 | **Amazon Associates (India)** | Affiliate links + earnings | affiliate-program.amazon.in | Create several **tracking IDs** (Associates Central → Manage Tracking IDs), one per line in `inbox\tracking_ids.txt`. Add products as `inbox\products\<ASIN>.yaml` (copy `_example.yaml.txt`). |
| 5 | **Sarvam AI key** (optional) | Natural voice-over in Indian English, Hindi, Telugu, Tamil and more | dashboard.sarvam.ai | `.env` → `SARVAM_API_KEY` |
| 6 | **YouTube upload OAuth** (optional) | Upload approved videos automatically (starts as *private*) | Cloud Console → Credentials → OAuth client ID → **Desktop app** → download JSON | Save as `client_secret.json` here; set `platforms.youtube.upload: true` |
| 7 | **ManyChat on Instagram** (optional) | "Comment LINK → get DM" automation. Meta only allows replies to user-initiated actions. | manychat.com, connect your IG professional account | Set up in ManyChat (outside this harness) |
| 8 | **Blender MCP in Claude Desktop** (optional) | Build better environments, characters and product models interactively | see §4 | Claude Desktop config |

Then switch to live mode: set `mode: live` in `config.yaml` (or add `--live` to any command).

> Product data: Amazon retired its old Product Advertising API in 2026; the replacement is the **Creators API**, and access depends on your account. Until you have it, paste product facts manually (that's the default `amazon_manual` provider). `harness\providers\affiliate.py` has the stub for the Creators API.

---

## 4. Where Blender MCP fits (and where it doesn't)

**The harness does not need Blender MCP.** For automation it runs Blender headless: `blender -b --python blender\build_scene.py -- --shot s3 …`, one process per shot, in parallel. That's more reliable than MCP for unattended runs, because long renders freeze Blender's UI thread, which MCP depends on.

**Use Blender MCP for the creative upgrades**, interactively with Claude Desktop:
- building better **environment presets** (a detailed kitchen or hostel room) and saving them as `.blend` files
- making or cleaning **product models** and exporting them as `.glb`, then pointing a product's `model_glb:` at the file
- importing and posing licensed **rigged characters** to replace the built-in stylized figures

Setup: the most widely used option is the open-source `blender-mcp` project (GitHub: ahujasid/blender-mcp). Install its Blender add-on, click "Connect" in Blender's sidebar, install `uv`, and add this to Claude Desktop's config (`%APPDATA%\Claude\claude_desktop_config.json`):
```json
{ "mcpServers": { "blender": { "command": "uvx", "args": ["blender-mcp"] } } }
```
Follow that project's README for current steps. Only install MCP servers and add-ons you trust; they can run code in Blender.

---

## 5. How the loops work

| Loop | Where | Stops when |
|---|---|---|
| L0 self-repair | `llm.py` (re-ask on bad JSON); `production.py` `_fix_shot` (render errors) | valid output, or escalates |
| L1 script | 5 diverse candidates (parallel) → pairwise tournament → critic ⇄ reviser | score ≥ 8 and no item < 6 · max 3 revisions · plateau |
| L1 shot plan | planner ⇄ validator (`shots.py`; unknown presets are errors fed back) | valid · max 3 · plateau |
| L1 render QA | keyframes → vision check → fix and re-render only the failing shots | pass · max 2 |
| Research | queries (parallel) → gap analysis → new queries | < 10% new facts · no open questions · 4 rounds · quota |
| Novelty | compares against every past script | < 55% similar, else retries with a different structure |
| L2 approval | `interrupt()` → `python run.py approve` | approve / edit (re-loops with your notes) / reject (remembered) |
| L3 learning | `python run.py learn`: YouTube stats + your Associates CSV in `inbox\reports\` → Thompson-sampling weights | continuous; 20% exploration floor |
| L4 calibration | correlates each critic rubric item with real results → `data\proposed_rubric_weights.json` | you copy it to `rubric_weights.json` to apply; alerts if critic scores rise while results fall |

Memory: `data\memory.db` (scripts history, rejections, lessons, formats), `data\kg.db` (knowledge graph linking video, format, hook and product), `data\harness.db` (products, shortlist, your videos, weights, quota, caches), `data\checkpoints.db` (LangGraph checkpoints; runs survive crashes).

## 6. Daily automation

`run_daily.bat` runs research (if stale), produces one video (respecting `max_videos_per_day`) and updates learning. Schedule it with Windows Task Scheduler (Create Basic Task → Daily → Start a program → this .bat). Approvals stay manual: run `python run.py approve` when you're ready.

## 7. Known limits (honest list)

- **Characters are simple stylized figures** built from primitives. They're fine for testing, but replace them with licensed rigged characters (§4) for audience-ready quality. Rendered quality decides whether this channel works.
- The Blender scene code targets 4.2–5.x but couldn't be executed where it was written (no Blender there). If the first real render fails, the error is in `runs\<id>\render\draft\<shot>\blender.log`.
- The graph logic was tested end to end with a stand-in for LangGraph (`tests\_shim`), because the real package couldn't be installed in the build environment. `pip install -r requirements.txt` then `pytest -q` runs the same tests on real LangGraph.
- Instagram posting is manual (from `runs\<id>\post\`). Transcript fetching must run from your home connection (YouTube blocks cloud IPs).
- Earnings depend on audience, click-through and conversion. Nothing here guarantees income. Running costs are LLM tokens, TTS, and your PC's render time.
- Always follow Amazon Associates rules, ASCI disclosure guidelines and platform policies. The compliance gate checks the basics, but you're the final reviewer.

## 8. Architecture Diagrams

See [`docs/architecture.md`](docs/architecture.md) for full Mermaid diagrams:
- **System Overview** — Research → Production → Learning data flow
- **Five-Level Loop Architecture** — L0 through L4
- **Data Flow** — External sources, AI services, databases, render pipeline
- **Compliance Pipeline** — Banned claims, fact-checking, disclosure verification

## 9. Related Projects & Ecosystem

This harness builds on and integrates with:

| Area | Key Project | Stars |
|---|---|---|
| Blender + AI | [mcp-for-blender](https://github.com/ahujasid/mcp-for-blender) | 36.3k |
| Blender Skills | [blender-skills](https://github.com/arjun988/blender-skills) | 5.4k |
| Deep Research | [gpt-researcher](https://github.com/assafelovic/gpt-researcher) | 31k |
| Research Agent | [deep-research](https://github.com/dzhng/deep-research) | 19.9k |
| Self-Improving | [letta](https://github.com/letta-ai/letta) | 25.6k |
| Multi-Agent RL | [GPTSwarm](https://github.com/metauto-ai/GPTSwarm) | 1.1k |
| Transcripts | [youtube-transcript-api](https://github.com/jdepoix/youtube-transcript-api) | 8.7k |
| YouTube MCP | [youtube-mcp-server](https://github.com/pauling-ai/youtube-mcp-server) | 39 |
| Loop Control | [loopgain](https://github.com/loopgain-ai/loopgain) | 127 |

## 10. License

[MIT](LICENSE)
