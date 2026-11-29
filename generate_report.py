"""
Story-Animation Affiliate Harness (LangGraph + Blender)
Detailed PDF Report Generator — 13-point structure
Team-06 | Hardware Hackathon 3.0
"""
import os
from reportlab.lib.pagesizes import A4
from reportlab.lib.units import inch
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.colors import HexColor, white
from reportlab.lib.enums import TA_CENTER, TA_LEFT, TA_JUSTIFY
from reportlab.platypus import (
    SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image
)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
OUTPUT_PDF = os.path.join(BASE_DIR, "Project_Report.pdf")
PAGE_W, PAGE_H = A4
MARGIN = 1.0 * inch

# Colors
C1 = HexColor("#1565C0")  # primary blue
C2 = HexColor("#0D47A1")  # dark blue
CL = HexColor("#E3F2FD")  # light blue bg
CA = HexColor("#2196F3")  # accent
GT = HexColor("#424242")  # gray text
GL = HexColor("#F5F5F5")  # gray light
GB = HexColor("#BDBDBD")  # gray border
OR = HexColor("#FF6F00")  # orange accent


def build_styles():
    s = getSampleStyleSheet()
    s.add(ParagraphStyle("CT", parent=s["Title"], fontSize=34, leading=42, textColor=C2, alignment=TA_CENTER, spaceAfter=10, fontName="Helvetica-Bold"))
    s.add(ParagraphStyle("CS", parent=s["Normal"], fontSize=15, leading=22, textColor=GT, alignment=TA_CENTER, spaceAfter=6))
    s.add(ParagraphStyle("CD", parent=s["Normal"], fontSize=11, leading=16, textColor=GT, alignment=TA_CENTER, spaceAfter=4))
    s.add(ParagraphStyle("SN", parent=s["Normal"], fontSize=11, leading=14, textColor=CA, fontName="Helvetica-Bold", spaceAfter=2))
    s.add(ParagraphStyle("SH", parent=s["Heading1"], fontSize=20, leading=26, textColor=C2, fontName="Helvetica-Bold", spaceBefore=20, spaceAfter=10))
    s.add(ParagraphStyle("SH2", parent=s["Heading2"], fontSize=14, leading=18, textColor=C1, fontName="Helvetica-Bold", spaceBefore=14, spaceAfter=6))
    s.add(ParagraphStyle("BT", parent=s["Normal"], fontSize=10.5, leading=15, textColor=GT, alignment=TA_JUSTIFY, spaceAfter=6))
    s.add(ParagraphStyle("BL", parent=s["Normal"], fontSize=10.5, leading=15, textColor=GT, leftIndent=20, spaceAfter=4))
    s.add(ParagraphStyle("CP", parent=s["Normal"], fontSize=9, leading=12, textColor=GT, alignment=TA_CENTER, fontName="Helvetica-Oblique", spaceBefore=4, spaceAfter=10))
    return s


def sec(num, title, S):
    els = []
    els.append(Paragraph(f"Section {num}", S["SN"]))
    els.append(Paragraph(title, S["SH"]))
    ln = Table([[""]], colWidths=[PAGE_W - 2*MARGIN], rowHeights=[3])
    ln.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CA)]))
    els.append(ln)
    els.append(Spacer(1, 8))
    return els


def bul(text, S):
    return Paragraph(f"&bull;&nbsp;&nbsp;{text}", S["BL"])


def mtbl(headers, rows, cw=None):
    th = ParagraphStyle("TH", fontSize=9.5, leading=12, textColor=white, fontName="Helvetica-Bold", alignment=TA_CENTER)
    tc = ParagraphStyle("TC", fontSize=9, leading=12, textColor=GT, alignment=TA_LEFT)
    data = [[Paragraph(f"<b>{h}</b>", th) for h in headers]]
    for row in rows:
        data.append([Paragraph(str(c), tc) for c in row])
    t = Table(data, colWidths=cw, repeatRows=1)
    cmds = [
        ("BACKGROUND", (0, 0), (-1, 0), C1), ("TEXTCOLOR", (0, 0), (-1, 0), white),
        ("GRID", (0, 0), (-1, -1), 0.5, GB), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("TOPPADDING", (0, 0), (-1, -1), 6), ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
        ("LEFTPADDING", (0, 0), (-1, -1), 8), ("RIGHTPADDING", (0, 0), (-1, -1), 8),
    ]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), CL))
    t.setStyle(TableStyle(cmds))
    return t


def hf(canvas_obj, doc):
    canvas_obj.saveState()
    canvas_obj.setStrokeColor(CA)
    canvas_obj.setLineWidth(1.5)
    canvas_obj.line(MARGIN, PAGE_H - MARGIN + 15, PAGE_W - MARGIN, PAGE_H - MARGIN + 15)
    canvas_obj.setFont("Helvetica", 8)
    canvas_obj.setFillColor(GT)
    canvas_obj.drawString(MARGIN, PAGE_H - MARGIN + 20, "Story-Animation Affiliate Harness | LangGraph + Blender")
    canvas_obj.drawRightString(PAGE_W - MARGIN, PAGE_H - MARGIN + 20, "Team-06")
    canvas_obj.line(MARGIN, MARGIN - 15, PAGE_W - MARGIN, MARGIN - 15)
    canvas_obj.drawString(MARGIN, MARGIN - 28, "LangGraph + Blender Affiliate Harness")
    canvas_obj.drawRightString(PAGE_W - MARGIN, MARGIN - 28, f"Page {doc.page}")
    canvas_obj.restoreState()


def fp(c, d):
    pass


def build():
    doc = SimpleDocTemplate(OUTPUT_PDF, pagesize=A4, topMargin=MARGIN+10, bottomMargin=MARGIN, leftMargin=MARGIN, rightMargin=MARGIN)
    S = build_styles()
    story = []

    # ═══ COVER ═══
    story.append(Spacer(1, 1.5*inch))
    bar = Table([[""]], colWidths=[4*inch], rowHeights=[6])
    bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CA)]))
    bar.hAlign = "CENTER"
    story.append(bar)
    story.append(Spacer(1, 20))
    story.append(Paragraph("STORY-ANIMATION<br/>AFFILIATE HARNESS", S["CT"]))
    story.append(Paragraph("LangGraph + Blender Autonomous Video Pipeline", S["CS"]))
    story.append(Spacer(1, 10))
    sep = Table([[""]], colWidths=[2*inch], rowHeights=[1.5])
    sep.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), GB)]))
    sep.hAlign = "CENTER"
    story.append(sep)
    story.append(Spacer(1, 15))
    story.append(Paragraph("Hardware Hackathon 3.0", S["CS"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("Project Report", S["CD"]))
    story.append(Spacer(1, 40))

    cs = ParagraphStyle("", fontSize=10, textColor=GT, alignment=TA_CENTER)
    cg = ParagraphStyle("", fontSize=10, textColor=C2, alignment=TA_CENTER)
    team = [
        [Paragraph("<b>Team</b>", cg), Paragraph("<b>Team-06</b>", cs)],
        [Paragraph("<b>Members</b>", cg), Paragraph("Dikshith", cs)],
        [Paragraph("<b>Event</b>", cg), Paragraph("Hardware Hackathon 3.0", cs)],
    ]
    tt = Table(team, colWidths=[1.8*inch, 3.5*inch])
    tt.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, GB), ("BACKGROUND", (0, 0), (0, -1), CL),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 8), ("BOTTOMPADDING", (0, 0), (-1, -1), 8),
    ]))
    tt.hAlign = "CENTER"
    story.append(tt)
    story.append(Spacer(1, 50))
    story.append(Paragraph("November 2026", S["CD"]))
    story.append(PageBreak())

    # ═══ TOC ═══
    story.append(Paragraph("Table of Contents", S["SH"]))
    story.append(Spacer(1, 10))
    toc = ParagraphStyle("TOC", fontSize=11, leading=18, textColor=GT, leftIndent=20, spaceAfter=2)
    for n, t in [("1.", "Title of the Project"), ("2.", "Problem Statement"), ("3.", "Objective"),
                 ("4.", "Existing Work"), ("5.", "Gap Analysis"), ("6.", "Novelty"),
                 ("7.", "Project Description"), ("8.", "List of Components and Software Used"),
                 ("9.", "Methodology"), ("10.", "Workflow"), ("11.", "Pic of the Project / Prototype"),
                 ("12.", "Demo Video"), ("13.", "GitHub Repository")]:
        story.append(Paragraph(f'<b>{n}</b>&nbsp;&nbsp;&nbsp;{t}', toc))
    story.append(PageBreak())

    # ═══ 1 TITLE ═══
    story.extend(sec(1, "Title of the Project", S))
    story.append(Paragraph('<font size="18" color="#0D47A1"><b>Story-Animation Affiliate Harness</b></font>',
        ParagraphStyle("", fontSize=18, alignment=TA_CENTER, spaceAfter=10)))
    story.append(Paragraph("(LangGraph + Blender)", ParagraphStyle("", fontSize=14, alignment=TA_CENTER, textColor=CA, spaceAfter=6)))
    story.append(Paragraph(
        "An autonomous, self-improving loop that researches trending products, writes relatable stories, "
        "renders them as 3D animations in Blender, and packages them with affiliate links and legal "
        "disclosures -- all with human approval before anything goes public.",
        ParagraphStyle("", fontSize=11, alignment=TA_CENTER, textColor=GT, fontName="Helvetica-Oblique", spaceAfter=12)))

    # ═══ 2 PROBLEM STATEMENT ═══
    story.extend(sec(2, "Problem Statement", S))
    story.append(Paragraph(
        "The short-form video content market is booming, yet creators face several critical barriers "
        "to sustainable monetization through affiliate marketing:", S["BT"]))
    for p in [
        "<b>Content-Commerce Gap:</b> Most affiliate marketing relies on generic product reviews or simple "
        "unboxing videos. Audiences scroll past these instantly. Engaging, story-driven content that naturally "
        "integrates products is extremely time-consuming to produce manually.",
        "<b>Trend Research Overload:</b> Identifying what products are trending AND what video formats "
        "audiences currently respond to requires monitoring YouTube, Google Trends, Amazon best-sellers, "
        "and social platforms simultaneously -- a full-time job in itself.",
        "<b>3D Animation Barrier:</b> High-quality faceless animated content (which avoids creator burnout "
        "and camera shyness) requires Blender expertise, scene building, rendering, and compositing -- "
        "skills most creators lack.",
        '<b>"Data Fatigue" in Creation:</b> Creators produce content based on intuition rather than data. '
        "They don't systematically learn what hooks, story structures, emotions, and pacing drive "
        "retention and conversions.",
        "<b>Compliance Risk:</b> Amazon Associates rules, ASCI disclosure guidelines (India), and platform "
        "monetization policies are complex and change frequently. A single violation can result in account "
        "termination or demonetization.",
        "<b>Volume vs. Quality Trap:</b> YouTube's Jul 2026 monetization guidance explicitly penalizes "
        "generic, repetitive, or template-based AI content. Mass-producing near-identical videos gets "
        "demonetized or suppressed.",
    ]:
        story.append(bul(p, S))

    # ═══ 3 OBJECTIVE ═══
    story.extend(sec(3, "Objective", S))
    story.append(Paragraph(
        "To build a <b>long-running, self-improving autonomous harness</b> that continuously:", S["BT"]))
    for o in [
        "<b>Researches</b> what products are trending and what short-form audiences are actually watching (any theme, not a fixed niche).",
        "<b>Learns</b> from transcripts and metadata of top-performing short videos: hooks, story shapes, pacing, emotions, calls to action.",
        "<b>Picks</b> a product that is trending, can be shown visually in 3D, and earns a commission.",
        "<b>Writes</b> a relatable, story-driven script where the product appears as a natural part of the story, not an ad read.",
        "<b>Renders</b> the animation in Blender, fully scripted with bpy and headless -- no manual 3D work needed.",
        "<b>Packages</b> it: voice-over (Sarvam AI TTS), captions, music, and legally required disclosures with tracked affiliate links.",
        "<b>Publishes</b> only after human approval, then <b>measures</b> results and feeds them back so every cycle gets smarter.",
    ]:
        story.append(bul(o, S))
    story.append(PageBreak())

    # ═══ 4 EXISTING WORK ═══
    story.extend(sec(4, "Existing Work", S))
    story.append(Paragraph(
        "The current landscape of AI-assisted content creation and affiliate marketing tools:", S["BT"]))
    story.append(mtbl(
        ["Tool / Approach", "What It Does", "Weakness"],
        [
            ["Manual Affiliate YouTubers", "Human creators research, script, film, edit product videos", "Time-intensive, not scalable, burnout, requires camera presence"],
            ["AI Video Generators (Synthesia, HeyGen)", "Generate talking-head videos from text prompts", "Template-based, repetitive, penalized by YouTube's Jul 2026 policy"],
            ["Blender + Manual Workflow", "Professional 3D animation for product showcases", "Requires deep Blender expertise, no automation, no research loop"],
            ["LangChain/LangGraph Agents", "Generic AI agent frameworks for multi-step tasks", "No built-in video pipeline, no Blender integration, no affiliate compliance"],
            ["Amazon Associates Dashboards", "Track clicks and earnings from affiliate links", "No content creation, no trend research, no automation"],
        ],
        cw=[1.5*inch, 2.2*inch, 2.5*inch]
    ))

    # ═══ 5 GAP ANALYSIS ═══
    story.extend(sec(5, "Gap Analysis", S))
    story.append(Paragraph(
        "No existing tool combines all three critical capabilities: <b>data-driven trend research</b>, "
        "<b>automated 3D animation rendering</b>, and <b>self-improving learning from real audience "
        "metrics</b>. The specific gaps:", S["BT"]))
    story.append(mtbl(
        ["Gap", "Industry Status", "Our Solution"],
        [
            ["Research + Creation Integration", "Research and content creation exist in separate tools", "Unified LangGraph pipeline: research feeds directly into script generation"],
            ["Story-Driven Affiliate Content", "Most affiliate content is review/unboxing format", "8 story structures (struggle-relief, POV, before/after, comedy, etc.) rotated with novelty checks"],
            ["Automated 3D Rendering", "Requires manual Blender work per video", "Headless Blender pipeline with template library, per-shot parallel rendering"],
            ["Compliance Automation", "Manual compliance checking, error-prone", "Programmatic compliance gate: banned-claim regex, disclosure verification, category exclusions"],
            ["Self-Improving Loop", "Static content strategies, no feedback loop", "Thompson-sampling bandit over formats/hooks/emotions, L4 calibration correlating critic scores with real metrics"],
            ["Originality Enforcement", "AI tools produce repetitive content", "Embedding-based novelty guard (max 55% similarity to past scripts), forced diversity in candidate generation"],
        ],
        cw=[1.4*inch, 2.0*inch, 2.8*inch]
    ))
    story.append(PageBreak())

    # ═══ 6 NOVELTY ═══
    story.extend(sec(6, "Novelty", S))
    story.append(Paragraph("The core innovations of this harness:", S["BT"]))

    story.append(Paragraph("<b>1. Five-Level Loop Architecture</b>", S["SH2"]))
    story.append(mtbl(
        ["Level", "Loop", "Time Scale", "What Iterates", "Stop Rule"],
        [
            ["L0", "Self-repair", "Seconds", "One bad LLM output or Blender traceback", "Valid output, or 3 tries then escalate"],
            ["L1", "Artifact refinement", "Minutes", "Script, shot list, or render", "Score >= threshold, max iters, plateau, or budget hit"],
            ["L2", "Production run", "~1 hour", "One video end-to-end", "Human approve / edit / reject"],
            ["L3", "Learning", "Days", "Format, hook, product weights", "Continuous; 20% exploration floor"],
            ["L4", "Meta (self-tuning)", "Weekly", "Prompts, rubrics, thresholds", "Weekly report; your approval needed"],
        ],
        cw=[0.4*inch, 1.1*inch, 0.8*inch, 1.8*inch, 2.1*inch]
    ))
    story.append(Spacer(1, 6))

    story.append(Paragraph("<b>2. Saturation-Based Deep Research</b>", S["SH2"]))
    story.append(Paragraph(
        "Instead of fixed query counts, the research loop runs until saturation: &lt; 10% new facts "
        "per round (deduped by embedding), every question answered by 2+ independent sources, or "
        "4-round budget cap. Includes triangulation (2+ signal types must agree), spike vs. trend "
        "detection (7+ day persistence), and disconfirmation passes.", S["BT"]))

    story.append(Paragraph("<b>3. Pairwise Tournament Script Selection</b>", S["SH2"]))
    story.append(Paragraph(
        "Instead of absolute scoring (unreliable with LLMs), generates 5 diverse script candidates with "
        "forced diversity, runs a pairwise tournament ('A or B, and why?'), then applies the 10-item "
        "rubric only to the winner as a quality floor.", S["BT"]))

    story.append(Paragraph("<b>4. Per-Shot Parallel Rendering</b>", S["SH2"]))
    story.append(Paragraph(
        "Each shot renders as a separate <font face='Courier'>blender -b</font> subprocess with its "
        "own timeout, running in parallel (configurable max_parallel). QA failures map to specific "
        "shot IDs, so only failing shots get rebuilt -- never the entire video.", S["BT"]))

    story.append(Paragraph("<b>5. L4 Calibration &amp; Reward Hacking Detection</b>", S["SH2"]))
    story.append(Paragraph(
        "Weekly correlation of each critic rubric item with real audience metrics. Items that don't "
        "predict outcomes get down-weighted. Alert on reward hacking: if critic scores rise while "
        "real metrics fall, the system is optimizing the judge, not the audience.", S["BT"]))

    story.append(Paragraph("<b>6. Knowledge Graph for Research</b>", S["SH2"]))
    story.append(Paragraph(
        "SQLite-backed knowledge graph linking Product, Category, Video, Format, HookType, Emotion, "
        "and OurVideo nodes with typed edges. Answers queries flat tables can't: 'Which hook types "
        "are winning for products adjacent to this one, in the last 14 days, excluding formats "
        "we've used 3+ times?'", S["BT"]))
    story.append(PageBreak())

    # ═══ 7 PROJECT DESCRIPTION ═══
    story.extend(sec(7, "Project Description", S))
    story.append(Paragraph(
        "The Story-Animation Affiliate Harness is an autonomous content pipeline built with "
        "<b>LangGraph</b> (Python) and <b>Blender</b> (headless 3D rendering). It operates as a "
        "continuous loop:", S["BT"]))
    story.append(Paragraph(
        '<font face="Courier" size="9">research --> shortlist + format priors --> produce --> '
        'you approve --> post --> learn --+<br/>'
        '&nbsp;&nbsp;^&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;'
        '&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;|<br/>'
        '&nbsp;&nbsp;+-- weights, lessons, rejections &lt;----------------------------------+</font>',
        ParagraphStyle("", fontSize=9, leading=12, spaceAfter=10, alignment=TA_LEFT)))

    story.append(Paragraph("<b>Two LangGraph Graphs:</b>", S["SH2"]))
    story.append(Paragraph(
        "<b>research_graph:</b> Runs on schedule (every 6h). Refreshes trend DB via YouTube Data API v3, "
        "Google Trends, Amazon best-sellers. Mines transcripts of top-performing shorts. Extracts "
        "FormatRecords (hook type, structure, emotion, pacing). Scores products on trend velocity, "
        "demo-ability in 3D, commission value, buyer trust, and saturation penalty. Outputs a ranked "
        "shortlist of top 10 products.", S["BT"]))
    story.append(Paragraph(
        "<b>production_graph:</b> Runs once per video slot. Picks top product, fetches verified facts, "
        "chooses format via weighted sampling, generates 5 diverse scripts, runs pairwise tournament + "
        "rubric critic, checks novelty (embedding similarity &lt; 55%), runs compliance precheck, plans "
        "shots as strict JSON, renders in Blender (keyframes -> vision QA -> 540p animatic -> final), "
        "generates voice-over + captions + music, packages metadata with tracked affiliate link, runs "
        "compliance hard gate, pauses for human approval, then publishes.", S["BT"]))

    story.append(Paragraph("<b>Dry-Run Mode:</b>", S["SH2"]))
    story.append(Paragraph(
        "The entire system runs in dry-run mode with no accounts, no API keys, and no Blender installed. "
        "Fake research data, a test writer instead of the LLM, and labelled placeholder clips. Start "
        "there, then link accounts one at a time.", S["BT"]))
    story.append(PageBreak())

    # ═══ 8 COMPONENTS & SOFTWARE ═══
    story.extend(sec(8, "List of Components and Software Used", S))
    story.append(Paragraph("<b>Core Software Stack</b>", S["SH2"]))
    story.append(mtbl(
        ["Component", "Technology", "Details"],
        [
            ["Orchestration", "LangGraph >= 1.2, &lt; 2", "StateGraph, Send (map-reduce parallelism), interrupt() for human approval, SqliteSaver checkpointer"],
            ["3D Rendering", "Blender 5.2 LTS", "Headless via blender -b, bpy scripting, Eevee/Cycles engines, per-shot subprocess isolation"],
            ["LLM Provider", "Anthropic Claude API", "Writer: claude-sonnet-5-5, Critic: claude-opus-5-5, Fast: claude-haiku-5-5, Vision: claude-sonnet-5-5"],
            ["Voice / TTS", "Sarvam AI (Bulbul v3)", "Indian English, Hindi, Telugu, Tamil, Kannada, Bengali, Malayalam, Marathi, Bengali"],
            ["Video Compositing", "FFmpeg", "Audio mixing, caption overlay, final encoding"],
            ["Research Data", "YouTube Data API v3", "Search, video statistics, comment threads (free 10,000 units/day)"],
            ["Trend Signals", "Google Trends + Amazon", "Rising queries, best-sellers, movers-and-shakers"],
            ["Transcript Mining", "youtube-transcript-api", "Cached transcripts for format extraction (residential IP required)"],
            ["Affiliate", "Amazon Associates (India)", "Manual product entry (amazon_manual) or Creators API stub"],
            ["Database", "SQLite (4 databases)", "harness.db, memory.db, kg.db (knowledge graph), checkpoints.db"],
            ["Data Validation", "Pydantic >= 2.7, jsonschema", "Typed state, shot list JSON Schema validation"],
            ["Language", "Python 3.11+", "Async scheduling, subprocess management, HTTP client"],
        ],
        cw=[1.3*inch, 1.7*inch, 3.2*inch]
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>External Services (linked incrementally)</b>", S["SH2"]))
    story.append(mtbl(
        ["#", "Service", "Purpose", "Config Location"],
        [
            ["1", "Blender 5.2 LTS", "Real 3D renders instead of placeholders", "Auto-detected / config.yaml"],
            ["2", "Anthropic API key", "LLM for scripts, critique, shot planning, frame checking", ".env -> ANTHROPIC_API_KEY"],
            ["3", "YouTube Data API v3 key", "Research: trending shorts, stats, comments", ".env -> YOUTUBE_API_KEY"],
            ["4", "Amazon Associates (India)", "Affiliate links + earnings", "inbox/tracking_ids.txt + inbox/products/*.yaml"],
            ["5", "Sarvam AI key (optional)", "Natural voice-over in Indian languages", ".env -> SARVAM_API_KEY"],
            ["6", "YouTube upload OAuth (optional)", "Auto-upload approved videos (starts private)", "client_secret.json"],
            ["7", "Blender MCP in Claude Desktop (optional)", "Interactive environment/character building", "Claude Desktop config"],
        ],
        cw=[0.3*inch, 1.8*inch, 2.2*inch, 1.9*inch]
    ))
    story.append(PageBreak())

    # ═══ 9 METHODOLOGY ═══
    story.extend(sec(9, "Methodology", S))

    story.append(Paragraph("<b>9.1 Development Approach</b>", S["SH2"]))
    story.append(Paragraph(
        "The system was built in a phased approach, with each phase demo'd before proceeding:", S["BT"]))
    story.append(mtbl(
        ["Phase", "Deliverable", "Acceptance Test"],
        [
            ["0", "Verification pass of ground truth -> VERSIONS.md", "Exact list of accounts and costs to sign up for"],
            ["1", "Blender template library + build_scene.py", "Renders headless without errors; frames look right"],
            ["2", "production_graph with manual product input", "One command -> approved final.mp4 with VO, captions, disclosure"],
            ["3", "research_graph (trends + YouTube + transcripts + scoring)", "Shortlist + format weights regenerate; >= 200 FormatRecords cached"],
            ["4", "Real publishing (YouTube/Instagram APIs) behind approval", "Test video published privately end-to-end"],
            ["5", "Learning job + weekly report + bandit weights", "Weights visibly change after metrics arrive"],
            ["6", "Hardening: retries, timeouts, crash-resume, cost tracking", "Kill process mid-render -> resumes cleanly"],
            ["7", "Advanced loops: saturation research, tournament, parallel render, KG, calibration", "Research stops on saturation; failing shot retries only that shot"],
        ],
        cw=[0.5*inch, 2.5*inch, 3.2*inch]
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>9.2 Non-Negotiable Operating Rules</b>", S["SH2"]))
    for r in [
        "<b>Human-in-the-loop:</b> LangGraph interrupt() before publishing, posting, sending DMs, creating accounts or spending money. Never auto-publish.",
        "<b>Secrets in .env only:</b> Never in code, state, logs, or checkpoint DB.",
        "<b>Platform ToS respect:</b> Official APIs preferred. Cache everything. Exponential backoff. No ToS-breaking scraping.",
        "<b>Truthful content only:</b> Product claims must come from verified product data. No invented features, prices, or testimonials.",
        "<b>Disclosure on every video:</b> No disclosure = no publish. Hard gate.",
        "<b>Originality over volume:</b> Max 1 video/day/platform until analytics prove quality. Novelty checks prevent repetition.",
    ]:
        story.append(bul(r, S))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>9.3 Script Critic Rubric (10-item, each scored 1-10)</b>", S["SH2"]))
    story.append(mtbl(
        ["#", "Criterion", "Description"],
        [
            ["1", "Hook", "Lands within 2 seconds and creates urge to keep watching"],
            ["2", "Relatable", "Typical viewer recognizes the situation instantly"],
            ["3", "Arc", "Clear setup -> tension -> payoff within length budget"],
            ["4", "Integration", "Product feels natural; story works even with product hidden"],
            ["5", "Claims Supported", "Every product claim maps to a fact in product_facts"],
            ["6", "Visual-First", "Works with sound off; every beat drawable in Blender"],
            ["7", "Novelty", "Different from the last 20 videos"],
            ["8", "Pacing", "~2.3-3 words/sec English; beats change every 1.5-3s"],
            ["9", "CTA + Disclosure", "Present, clear, and not buried"],
            ["10", "Respectful", "No stereotypes, fear-mongering, fake urgency or price claims"],
        ],
        cw=[0.3*inch, 1.3*inch, 4.6*inch]
    ))
    story.append(Paragraph("<i>Pass threshold: average >= 8.0 with no item &lt; 6. Max 3 revision rounds. Plateau check: gain &lt; 0.3 over 2 rounds = stop.</i>", S["BT"]))
    story.append(PageBreak())

    # ═══ 10 WORKFLOW ═══
    story.extend(sec(10, "Workflow", S))
    story.append(Paragraph("<b>Production Graph Flow (per video):</b>", S["SH2"]))
    for step in [
        "<b>pick_product:</b> Top of shortlist not used in last N days; re-verify listing is live.",
        "<b>fetch_product_facts:</b> Creators API or manual entry -> structured facts (name, features, dimensions, rating, images, source URLs).",
        "<b>choose_format:</b> Weighted sample from format library + story playbook; respects no-repeat window of 5.",
        "<b>write_scripts:</b> Generate 5 diverse candidates with forced diversity (different structure, hook, emotion for each).",
        "<b>critique_scripts:</b> Pairwise tournament then 10-item rubric scoring by separate critic model (claude-opus-5-5). Best &lt; threshold and attempts &lt; 3 -> loop back with feedback.",
        "<b>novelty_guard:</b> Embedding similarity vs all past scripts. Too similar (&gt; 55%) -> rewrite with different structure.",
        "<b>compliance_precheck:</b> Claims must be subset of product facts. Disclosure present. Banned-claim regex. Category check.",
        "<b>plan_shots:</b> Script -> strict JSON shot list validated against JSON Schema. Unknown presets = validation error fed back.",
        "<b>build_scene:</b> Headless Blender assembles scenes from shot list using template library.",
        "<b>draft_render:</b> Low-res keyframe stills + 540p animatic preview. Each shot = separate blender -b subprocess.",
        "<b>visual_qa:</b> Vision model (claude-sonnet-5-5) checks frames: product visible, no clipping, readable composition. Fail -> rebuild only failing shots (max 2 retries).",
        "<b>voice_and_audio:</b> Sarvam AI TTS per language, forced alignment for word timings, royalty-free music with ducking.",
        "<b>final_render:</b> Full quality render, then compose VO + captions + disclosure + music via Blender VSE / ffmpeg.",
        "<b>package_metadata:</b> Titles, description with tracked affiliate link + disclosure, hashtags, pinned comment, thumbnail.",
        "<b>compliance_gate:</b> Hard checklist. Any fail -> stop and report.",
        "<b>human_approval:</b> interrupt(): show video, script, claims-to-sources table, links, metadata. You answer approve / edit / reject.",
        "<b>publish:</b> Official APIs only; store returned video IDs. Videos start as private.",
    ]:
        story.append(bul(step, S))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Research Graph Flow (every 6 hours):</b>", S["SH2"]))
    for step in [
        "<b>plan_research:</b> Write research brief with explicit questions. Fan out diverse queries.",
        "<b>run_query (parallel via Send):</b> YouTube search, sorted by views, last 7-30 days, duration &lt; 3 min.",
        "<b>gap_analysis:</b> LLM reviews facts against brief. Outputs unanswered questions, contradictions, single-source claims, new leads.",
        "<b>Re-query loop:</b> Generate new queries only for gaps. Stop on saturation (&lt; 10% new facts) or 4-round cap.",
        "<b>analyze_video (parallel via Send):</b> Transcript extraction -> FormatRecord (hook, structure, emotion, pacing, CTA type).",
        "<b>update_format_library:</b> Aggregate which hooks, structures, emotions are winning. Recency-weighted.",
        "<b>score_products:</b> Trend velocity (30%) + demo-ability (25%) + commission (15%) + trust (15%) + saturation penalty (15%) -> top 10 shortlist.",
    ]:
        story.append(bul(step, S))
    story.append(PageBreak())

    # ═══ 11 PICTURES ═══
    story.extend(sec(11, "Pic of the Project / Prototype", S))
    story.append(Paragraph(
        "The project is a software system. Visual outputs include the LangGraph architecture diagram, "
        "rendered 3D animation frames, and the CLI approval interface.", S["BT"]))
    story.append(Spacer(1, 8))
    story.append(Paragraph("<b>System Architecture (Mermaid Diagram from production_graph):</b>", S["SH2"]))
    story.append(Paragraph(
        '<font face="Courier" size="8">'
        "START -> pick_product -> fetch_product_facts -> choose_format -> write_scripts<br/>"
        "-> critique_scripts --(best &lt; threshold)--> write_scripts (loop)<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;--(pass)--> novelty_guard -> compliance_precheck -> plan_shots<br/>"
        "-> build_scene -> draft_render -> visual_qa --(fail)--> build_scene (loop)<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;--(pass)--> voice_and_audio -> final_render<br/>"
        "-> package_metadata -> compliance_gate -> human_approval -> publish -> END"
        "</font>",
        ParagraphStyle("", fontSize=8, leading=11, spaceAfter=12, backColor=GL,
                       leftIndent=8, rightIndent=8, borderWidth=0.5, borderColor=GB, borderPadding=8)))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>CLI Interface:</b>", S["SH2"]))
    story.append(Paragraph(
        '<font face="Courier" size="9">'
        "$ python run.py check&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# verify tools, keys, Blender<br/>"
        "$ python run.py research&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# research loop -> shortlist<br/>"
        "$ python run.py produce&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# full pipeline -> pauses for approval<br/>"
        "$ python run.py approve&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# review: approve / edit / reject<br/>"
        "$ python run.py learn&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# pull metrics, update weights<br/>"
        "$ python run.py loop&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# research + produce (daily automation)<br/>"
        "$ python run.py graph&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# write Mermaid diagrams to docs/<br/>"
        "$ python run.py status&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# pending approvals + recent videos"
        "</font>",
        ParagraphStyle("", fontSize=9, leading=13, spaceAfter=10, backColor=GL,
                       leftIndent=8, rightIndent=8, borderWidth=0.5, borderColor=GB, borderPadding=8)))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>Output Structure (per run):</b>", S["SH2"]))
    story.append(Paragraph(
        '<font face="Courier" size="9">'
        "runs/&lt;run_id&gt;/<br/>"
        "&nbsp;&nbsp;script.json&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# chosen script with beats, claims, CTA<br/>"
        "&nbsp;&nbsp;shots.json&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# strict JSON shot list (Blender interface)<br/>"
        "&nbsp;&nbsp;scene.blend&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# Blender scene file (optional save)<br/>"
        "&nbsp;&nbsp;draft.mp4&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# 540p animatic preview<br/>"
        "&nbsp;&nbsp;final.mp4&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# full-quality rendered video<br/>"
        "&nbsp;&nbsp;thumb.png&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# thumbnail frame<br/>"
        "&nbsp;&nbsp;metadata.json&nbsp;&nbsp;&nbsp;# titles, description, affiliate link, hashtags<br/>"
        "&nbsp;&nbsp;compliance.json&nbsp;# compliance check results<br/>"
        "&nbsp;&nbsp;log.txt&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;# full run log"
        "</font>",
        ParagraphStyle("", fontSize=9, leading=13, spaceAfter=10, backColor=GL,
                       leftIndent=8, rightIndent=8, borderWidth=0.5, borderColor=GB, borderPadding=8)))
    story.append(PageBreak())

    # ═══ 12 DEMO VIDEO ═══
    story.extend(sec(12, "Demo Video", S))
    demo_box = Table(
        [[Paragraph(
            "<b>Demo Video:</b><br/>"
            "Available on the GitHub repository<br/><br/>"
            "The demo covers:<br/>"
            "&bull; Dry-run mode: full pipeline with no API keys or Blender<br/>"
            "&bull; Research loop producing shortlist and format library<br/>"
            "&bull; Production pipeline: script generation, Blender rendering, compositing<br/>"
            "&bull; Human approval CLI: approve / edit with notes / reject<br/>"
            "&bull; Learning loop updating weights from real metrics<br/>"
            "&bull; Daily automation via run_daily.bat + Windows Task Scheduler",
            ParagraphStyle("", fontSize=10, leading=15, textColor=GT)
        )]],
        colWidths=[PAGE_W - 2*MARGIN - 20]
    )
    demo_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), GL), ("BOX", (0, 0), (-1, -1), 1, GB),
        ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12),
        ("LEFTPADDING", (0, 0), (-1, -1), 15),
    ]))
    demo_box.hAlign = "CENTER"
    story.append(demo_box)

    # ═══ 13 GITHUB REPO ═══
    story.extend(sec(13, "GitHub Repository", S))
    story.append(Paragraph(
        "The complete project source code, configuration, documentation, and test suite.", S["BT"]))
    story.append(Spacer(1, 8))

    repo_box = Table(
        [[Paragraph(
            '<b>Repository:</b> github.com/Dikshith4128/story-animation-affiliate-harness',
            ParagraphStyle("", fontSize=12, leading=18, textColor=GT, alignment=TA_CENTER)
        )]],
        colWidths=[PAGE_W - 2*MARGIN - 20]
    )
    repo_box.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), CL), ("BOX", (0, 0), (-1, -1), 1.5, C1),
        ("TOPPADDING", (0, 0), (-1, -1), 15), ("BOTTOMPADDING", (0, 0), (-1, -1), 15),
    ]))
    repo_box.hAlign = "CENTER"
    story.append(repo_box)
    story.append(Spacer(1, 12))

    story.append(Paragraph("<b>Repository Structure:</b>", S["SH2"]))
    story.append(mtbl(
        ["Path", "Description"],
        [
            ["harness/run.py", "CLI entry point (check, research, produce, approve, learn, loop, graph, status)"],
            ["harness/harness/state.py", "Typed graph state with reducers (ProductionState, ResearchState)"],
            ["harness/harness/production.py", "Production graph: product -> story -> Blender -> approved video"],
            ["harness/harness/research.py", "Research graph: saturation-based deep research + format mining"],
            ["harness/harness/llm.py", "LLM client (Anthropic API, dry-run fake, L0 self-repair)"],
            ["harness/harness/learning.py", "L3 learning loop + L4 calibration"],
            ["harness/harness/compliance.py", "Programmatic compliance gate (banned claims, disclosures, categories)"],
            ["harness/harness/render.py", "Blender subprocess management and render orchestration"],
            ["harness/harness/shots.py", "Shot list validation against JSON Schema"],
            ["harness/harness/compose.py", "FFmpeg video compositing (VO + captions + music)"],
            ["harness/blender/build_scene.py", "Blender entry point (one process per shot)"],
            ["harness/blender/scene_lib.py", "Template library (environments, characters, cameras, lighting)"],
            ["harness/blender/presets.json", "Environment and camera preset definitions"],
            ["harness/harness/providers/", "YouTube, trends, affiliate, voice, transcript providers"],
            ["harness/harness/memory/", "LangGraph Store namespaces + knowledge graph"],
            ["harness/harness/loops/", "Generic refine_loop factory + stop rules + budget tracking"],
            ["harness/config.yaml", "Full configuration (mode, LLM models, Blender, research, scoring weights)"],
            ["harness/requirements.txt", "Python dependencies (langgraph, pydantic, jsonschema, etc.)"],
            ["harness/tests/", "Unit tests + contract tests"],
        ],
        cw=[2.5*inch, 3.7*inch]
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Related Open-Source Projects &amp; Ecosystem</b>", S["SH2"]))
    story.append(Paragraph(
        "This project builds on and integrates with the following open-source ecosystem. These "
        "repositories represent the state of the art in each area our harness combines:", S["BT"]))
    story.append(Spacer(1, 4))

    story.append(Paragraph('<font color="#0D47A1"><b>Blender + AI Integration</b></font>', S["BT"]))
    story.append(mtbl(
        ["Repository", "Stars", "Relevance to Our Project"],
        [
            ["ahujasid/mcp-for-blender", "36.3k", "Core dependency: MCP server for Claude to control Blender interactively (environment/character building)"],
            ["arjun988/blender-skills", "5.4k", "94 Blender skills for Claude Code -- blockout-to-export pipeline we can integrate for production-ready models"],
            ["EL4CTEO/blender-skills", "3.2k", "Blender 5.3 agent skills for Claude Code, Codex, Gemini CLI -- alternative skill pack"],
            ["scenario-labs/blender-plugin", "1.1k", "AI-powered images, video, 3D and PBR materials inside Blender viewport + local MCP server"],
            ["seehiong/blender-mcp-bridge", "135", "93 specialized tools: modeling, sculpting, materials -- extends our build_scene.py capabilities"],
        ],
        cw=[2.0*inch, 0.6*inch, 3.6*inch]
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph('<font color="#0D47A1"><b>Deep Research &amp; Autonomous Agents</b></font>', S["BT"]))
    story.append(mtbl(
        ["Repository", "Stars", "Relevance to Our Project"],
        [
            ["assafelovic/gpt-researcher", "31k", "Gold-standard autonomous deep research agent -- inspired our saturation-based research loop design"],
            ["dzhng/deep-research", "19.9k", "Iterative deep-research with search + scraping + LLM -- validates our multi-round gap-analysis approach"],
            ["nickscamara/open-deep-research", "6.3k", "Open-source deep research using Firecrawl -- alternative web extraction strategy"],
            ["guy-hartstein/company-research-agent", "2.3k", "LangGraph + Tavily multi-agent due diligence -- closest architecture to our research_graph"],
            ["tarun7r/deep-research-agent", "192", "LangGraph multi-agent system with citation-backed reports + credibility scoring"],
        ],
        cw=[2.2*inch, 0.6*inch, 3.4*inch]
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph('<font color="#0D47A1"><b>Self-Improving &amp; Learning Systems</b></font>', S["BT"]))
    story.append(mtbl(
        ["Repository", "Stars", "Relevance to Our Project"],
        [
            ["letta-ai/letta", "25.6k", "Stateful agents with self-improving memory -- validates our L3/L4 learning loop architecture"],
            ["metauto-ai/GPTSwarm", "1.1k", "Multi-agent system using RL + prompt optimization -- closest analog to our Thompson sampling bandit"],
            ["loopgain-ai/loopgain", "127", "Cost controller for AI agent loops: convergence detection + quality rollback -- maps to our L1 plateau/budget stops"],
            ["Asymptote-Labs/agent-beacon", "3.6k", "Cross-framework self-improving memory layer for AI agents"],
        ],
        cw=[2.2*inch, 0.6*inch, 3.4*inch]
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph('<font color="#0D47A1"><b>YouTube Data &amp; Transcript Mining</b></font>', S["BT"]))
    story.append(mtbl(
        ["Repository", "Stars", "Relevance to Our Project"],
        [
            ["jdepoix/youtube-transcript-api", "8.7k", "Direct dependency: Python API for fetching transcripts/subtitles (auto-generated included)"],
            ["pauling-ai/youtube-mcp-server", "39", "MCP server wrapping YouTube Data API v3 + Analytics + Reporting (~40 tools)"],
            ["AgriciDaniel/youtube-scout", "89", "Claude Code skill: topic -> ranked YouTube research workbook via Data API v3"],
            ["CopilotKit/open-research-ANA", "436", "Research canvas with real-time search and human-in-the-loop -- same pattern as our approval interrupt"],
        ],
        cw=[2.2*inch, 0.6*inch, 3.4*inch]
    ))
    story.append(Spacer(1, 8))

    story.append(Paragraph('<font color="#0D47A1"><b>LangGraph Patterns &amp; Human-in-the-Loop</b></font>', S["BT"]))
    story.append(mtbl(
        ["Repository", "Stars", "Relevance to Our Project"],
        [
            ["esurovtsev/langgraph-advanced", "103", "Advanced LangGraph notebooks: parallel execution, long-term memory, human-in-the-loop"],
            ["langchain-ai/langgraph (official)", "10k+", "Official LangGraph framework -- our core orchestration dependency (StateGraph, Send, interrupt)"],
            ["nerin81-netizen/threads-affiliate-automation", "78", "Open-source affiliate toolkit with dashboard + Graph API -- reference for our affiliate module"],
        ],
        cw=[2.5*inch, 0.6*inch, 3.1*inch]
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph(
        "<i>Our harness is the first project to combine all five domains above -- Blender 3D rendering, "
        "deep research agents, self-improving learning loops, YouTube transcript mining, and LangGraph "
        "orchestration with human-in-the-loop -- into a single autonomous content pipeline for affiliate "
        "marketing. No existing repository covers more than two of these areas simultaneously.</i>", S["BT"]))
    story.append(PageBreak())

    # ═══ APPENDIX: TECH ARCHITECTURE SUMMARY ═══
    story.append(Paragraph("Appendix", S["SN"]))
    story.append(Paragraph("Technical Architecture Summary", S["SH"]))
    ln2 = Table([[""]], colWidths=[PAGE_W - 2*MARGIN], rowHeights=[3])
    ln2.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CA)]))
    story.append(ln2)
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>Data Flow Architecture</b>", S["SH2"]))
    story.append(Paragraph(
        '<font face="Courier" size="8">'
        "┌─────────────────────────────────────────────────────────────────────┐<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;RESEARCH GRAPH (every 6h)&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;YouTube API ──► Trending Shorts ──► Transcript Mining&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Google Trends ──► Rising Queries&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Amazon ──► Best Sellers&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "▼&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Gap Analysis ◄──► Saturation Check ──► FormatRecords&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;Product Shortlist (Top 10)&nbsp;&nbsp;│<br/>"
        "└─────────────────────────────────────────────────────────────────────┘<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼<br/>"
        "┌─────────────────────────────────────────────────────────────────────┐<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;PRODUCTION GRAPH (per video)&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Pick Product ──► Write 5 Scripts ──► Tournament ──► Critic&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Novelty Guard ──► Compliance ──► Plan Shots ──► Blender&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Vision QA ──► Voice (Sarvam) ──► Compose ──► Compliance Gate&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;⏸ HUMAN APPROVAL ──► Publish&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "└─────────────────────────────────────────────────────────────────────┘<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;▼<br/>"
        "┌─────────────────────────────────────────────────────────────────────┐<br/>"
        "│&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;LEARNING LOOP (daily/weekly)&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;YouTube Metrics + Associates CSV ──► Reward ──► Update Weights&nbsp;&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Critic vs. Reality Correlation ──► Calibrate Rubric Weights&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;│<br/>"
        "│&nbsp;&nbsp;Reward Hacking Alert ──► Weekly Report ──► Your Approval&nbsp;&nbsp;&nbsp;&nbsp;"
        "&nbsp;&nbsp;&nbsp;&nbsp;│<br/>"
        "└─────────────────────────────────────────────────────────────────────┘"
        "</font>",
        ParagraphStyle("", fontSize=8, leading=10.5, spaceAfter=12, backColor=GL,
                       leftIndent=4, rightIndent=4, borderWidth=0.5, borderColor=GB, borderPadding=6)))
    story.append(Spacer(1, 8))

    story.append(Paragraph("<b>Database Architecture (4 SQLite databases)</b>", S["SH2"]))
    story.append(mtbl(
        ["Database", "Purpose", "Key Tables / Namespaces"],
        [
            ["harness.db", "Core operational data", "products, shortlist, our_videos, weights, quota, caches, pending_approvals"],
            ["memory.db", "LangGraph Store (long-term memory)", "scripts_history, rejections, lessons, format_library"],
            ["kg.db", "Knowledge graph", "nodes (Product, Video, Format, Hook, Emotion), edges (typed relationships)"],
            ["checkpoints.db", "LangGraph checkpointer", "Graph state snapshots -- runs survive crashes and resume"],
        ],
        cw=[1.3*inch, 1.8*inch, 3.1*inch]
    ))
    story.append(Spacer(1, 10))

    story.append(Paragraph("<b>Budget &amp; Safety Limits (per run)</b>", S["SH2"]))
    story.append(mtbl(
        ["Limit", "Value", "Enforced By"],
        [
            ["Max LLM calls", "150", "budget.py Meter -- hard stop, no silent overruns"],
            ["Max cost (INR)", "200", "budget.py -- tracks token pricing from config"],
            ["Max render time", "120 minutes", "Blender subprocess timeout (1800s per shot)"],
            ["Max videos/day", "1", "run.py -- checked before production starts"],
            ["Exploration floor", "20%", "learning.py -- prevents bandit collapse"],
            ["No-repeat window", "5 videos", "production.py -- same format/hook can't repeat within 5"],
            ["Novelty threshold", "55% max similarity", "Embedding comparison vs all past scripts"],
        ],
        cw=[1.5*inch, 1.2*inch, 3.5*inch]
    ))
    story.append(Spacer(1, 30))

    # End
    end_bar = Table([[""]], colWidths=[3*inch], rowHeights=[4])
    end_bar.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CA)]))
    end_bar.hAlign = "CENTER"
    story.append(end_bar)
    story.append(Spacer(1, 8))
    story.append(Paragraph(
        "Story-Animation Affiliate Harness | LangGraph + Blender | Team-06",
        ParagraphStyle("", fontSize=10, alignment=TA_CENTER, textColor=GT, fontName="Helvetica-Oblique")))

    doc.build(story, onFirstPage=fp, onLaterPages=hf)
    print(f"Report generated: {OUTPUT_PDF}")


if __name__ == "__main__":
    build()
