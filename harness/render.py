"""Runs headless Blender per shot (parallel, bounded) and encodes frames with ffmpeg.

If Blender isn't installed (or can't be found), renders a labelled placeholder clip with ffmpeg so the
rest of the pipeline (QA, audio, captions, packaging, approval) can still be exercised."""
from __future__ import annotations

import glob
import os
import shutil
import subprocess
import threading
import time
from pathlib import Path

from .config import ROOT

_SEM: threading.BoundedSemaphore | None = None
_SEM_LOCK = threading.Lock()


def _sem(cfg: dict) -> threading.BoundedSemaphore:
    global _SEM
    with _SEM_LOCK:
        if _SEM is None:
            _SEM = threading.BoundedSemaphore(max(1, cfg["blender"]["max_parallel"]))
        return _SEM


def find_blender(cfg: dict) -> str | None:
    exe = cfg["blender"]["executable"]
    if exe and exe != "auto":
        return exe if Path(exe).exists() else None
    found = shutil.which("blender")
    if found:
        return found
    candidates = sorted(glob.glob("C:/Program Files/Blender Foundation/Blender */blender.exe"), reverse=True)
    candidates += sorted(glob.glob("/Applications/Blender.app/Contents/MacOS/Blender"))
    return candidates[0] if candidates else None


def _run(cmd: list[str], cwd: str | None = None, timeout: int | None = None) -> subprocess.CompletedProcess:
    return subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout)


def encode_frames(frames_dir: Path, fps: int, out: Path) -> None:
    r = _run(["ffmpeg", "-y", "-v", "error", "-framerate", str(fps), "-i", str(frames_dir / "frame_%04d.png"),
              "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", str(out)])
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg encode failed: {r.stderr[-400:]}")


def _ass_escape(t: str) -> str:
    return t.replace("\\", "").replace("{", "(").replace("}", ")").replace("\n", " ")


def placeholder_shot(cfg: dict, shot: dict, env: dict, out_dir: Path, quality: str, keyframes_only: bool) -> dict:
    """Coloured card with the shot's plan written on it — a stand-in animatic when Blender is absent."""
    out_dir.mkdir(parents=True, exist_ok=True)
    w, h = cfg["output"]["resolution"]
    if quality == "draft":
        s = cfg["blender"]["draft_scale"] / 100
        w, h = int(w * s) // 2 * 2, int(h * s) // 2 * 2
    dur = max(shot["t"][1] - shot["t"][0], 0.5)
    colors = {"warm": "0x6b3e26", "cool": "0x2c4a66", "pastel": "0x8a6f8f", "neon": "0x1a0f2e", "earthy": "0x4d4430", "mono": "0x3a3a3a"}
    col = colors.get(env.get("palette"), "0x333333")
    acts = ", ".join(f"{a['actor']}:{a['anim']}" for a in shot.get("actions", []))
    parts = [f"PLACEHOLDER (install Blender) · {shot['id']}", shot["camera"]["preset"], str(env.get("preset")), acts]
    text = "\\N".join(_ass_escape(p) for p in parts)
    ass = out_dir / "label.ass"
    ass.write_text(
        "[Script Info]\nScriptType: v4.00+\nPlayResX: 1080\nPlayResY: 1920\n\n[V4+ Styles]\n"
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        "Style: L,Arial,56,&H00FFFFFF,&H00FFFFFF,&H00000000,&H00000000,1,0,0,0,100,100,0,0,1,3,0,5,60,60,60,1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
        f"Dialogue: 0,0:00:00.00,0:10:00.00,L,,0,0,0,,{text}\n",
        encoding="utf-8",
    )
    video = out_dir / "shot.mp4"
    r = _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={col}:s={w}x{h}:r={cfg['output']['fps']}:d={dur:.3f}",
              "-vf", "subtitles=label.ass", "-c:v", "libx264", "-pix_fmt", "yuv420p", "shot.mp4"], cwd=str(out_dir))
    if r.returncode != 0:  # no libass: plain colour card
        _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", f"color=c={col}:s={w}x{h}:r={cfg['output']['fps']}:d={dur:.3f}",
              "-c:v", "libx264", "-pix_fmt", "yuv420p", "shot.mp4"], cwd=str(out_dir))
    keys = []
    for i, t in enumerate((0.05, dur / 2, max(dur - 0.05, 0.06))):
        k = out_dir / f"key_{i}.png"
        _run(["ffmpeg", "-y", "-v", "error", "-ss", f"{t:.3f}", "-i", str(video), "-frames:v", "1", str(k)])
        keys.append(str(k))
    return {"ok": True, "placeholder": True, "keyframes": keys, "video": None if keyframes_only else str(video), "minutes": 0.0}


def render_shot(cfg: dict, shot_list_path: str, shot: dict, env: dict, out_dir: Path, quality: str,
                keyframes_only: bool) -> dict:
    blender = find_blender(cfg)
    if not blender:
        return placeholder_shot(cfg, shot, env, out_dir, quality, keyframes_only)
    out_dir.mkdir(parents=True, exist_ok=True)
    for old in out_dir.glob("*.png"):
        old.unlink()
    cmd = [blender, "-b", "--factory-startup", "-noaudio", "--python", str(ROOT / "blender" / "build_scene.py"), "--",
           "--shotlist", shot_list_path, "--shot", shot["id"], "--out", str(out_dir), "--quality", quality,
           "--engine", cfg["blender"]["engine"], "--draft-scale", str(cfg["blender"]["draft_scale"])]
    if keyframes_only:
        cmd.append("--keyframes-only")
    t0 = time.time()
    with _sem(cfg):
        try:
            r = _run(cmd, timeout=cfg["blender"]["timeout_sec"])
        except subprocess.TimeoutExpired:
            return {"ok": False, "error": "blender timeout", "minutes": (time.time() - t0) / 60}
    minutes = (time.time() - t0) / 60
    (out_dir / "blender.log").write_text((r.stdout or "") + "\n" + (r.stderr or ""), encoding="utf-8")
    if r.returncode != 0 or "[build_scene] OK" not in (r.stdout or ""):
        tail = "\n".join(((r.stdout or "") + (r.stderr or "")).splitlines()[-15:])
        return {"ok": False, "error": f"blender failed:\n{tail}", "minutes": minutes}
    keys = sorted(str(p) for p in out_dir.glob("key_*.png"))
    video = None
    if not keyframes_only:
        video = out_dir / "shot.mp4"
        encode_frames(out_dir, cfg["output"]["fps"], video)
        frames = sorted(out_dir.glob("frame_*.png"))
        idx = [0, len(frames) // 2, len(frames) - 1] if frames else []
        keys = [str(frames[i]) for i in idx]
    return {"ok": True, "placeholder": False, "keyframes": keys, "video": str(video) if video else None, "minutes": minutes}


def check_tools() -> dict:
    return {"ffmpeg": bool(shutil.which("ffmpeg")), "ffprobe": bool(shutil.which("ffprobe")), "python": os.sys.version.split()[0]}
