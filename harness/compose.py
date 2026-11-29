"""Final composition with ffmpeg: concat shots → VO track → music bed → burned captions + disclosure."""
from __future__ import annotations

import random
import subprocess
from pathlib import Path


def _run(cmd: list[str], cwd: str | None = None) -> None:
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if r.returncode != 0:
        raise RuntimeError(f"ffmpeg failed: {' '.join(cmd[:6])}...\n{r.stderr[-600:]}")


def _ts(sec: float) -> str:
    sec = max(sec, 0)
    h, rem = divmod(sec, 3600)
    m, s = divmod(rem, 60)
    return f"{int(h)}:{int(m):02d}:{s:05.2f}"


def _esc(t: str) -> str:
    return t.replace("{", "(").replace("}", ")").replace("\n", " ").strip()


def caption_chunks(text: str, t0: float, t1: float, max_words: int = 3) -> list[tuple[float, float, str]]:
    """Split a beat's caption into short chunks timed proportionally to their length
    (no forced aligner needed; swap in word timings from an aligner later)."""
    words = text.split()
    if not words:
        return []
    chunks = [" ".join(words[i : i + max_words]) for i in range(0, len(words), max_words)]
    weights = [len(c) + 2 for c in chunks]
    total = sum(weights)
    out, t = [], t0
    for c, w in zip(chunks, weights):
        d = (t1 - t0) * w / total
        out.append((t, t + d, c))
        t += d
    return out


def write_ass(shots: list[dict], disclosure: str, total: float, path: Path, timings: dict | None = None) -> None:
    timings = timings or {}
    lines = [
        "[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "",
        "[V4+ Styles]",
        "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
        "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding",
        # captions sit above the bottom ~27% where platform UI overlays live; keep clear of the right edge
        "Style: Cap,Arial,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H64000000,1,0,0,0,100,100,0,0,1,7,2,2,90,170,560,1",
        "Style: Disc,Arial,40,&H00FFFFFF,&H00FFFFFF,&H00000000,&HA0000000,1,0,0,0,100,100,0,0,3,2,0,7,60,60,110,1",
        "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text",
    ]
    for s in shots:
        t0, t1 = timings.get(s["id"], s["t"])
        for a, b, c in caption_chunks(s.get("caption") or s.get("vo", ""), t0, t1):
            lines.append(f"Dialogue: 0,{_ts(a)},{_ts(b)},Cap,,0,0,0,,{{\\fad(60,40)}}{_esc(c)}")
    lines.append(f"Dialogue: 1,{_ts(0)},{_ts(min(4.0, total))},Disc,,0,0,0,,{_esc(disclosure)}")
    lines.append(f"Dialogue: 1,{_ts(max(total - 3.0, 0))},{_ts(total)},Disc,,0,0,0,,{_esc(disclosure)}")
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def concat_shots(videos: list[str], run_dir: Path, res: tuple[int, int], fps: int) -> Path:
    lst = run_dir / "concat.txt"
    lst.write_text("".join(f"file '{Path(v).resolve().as_posix()}'\n" for v in videos), encoding="utf-8")
    out = run_dir / "video_only.mp4"
    w, h = res
    _run(["ffmpeg", "-y", "-v", "error", "-f", "concat", "-safe", "0", "-i", str(lst),
          "-vf", f"scale={w}:{h}:force_original_aspect_ratio=decrease,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1,fps={fps}",
          "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "18", "-an", str(out)])
    return out


def build_vo(segments: list[tuple[str, float]], total: float, out: Path) -> Path:
    """segments: [(wav_path, start_sec)] → one track of length `total`."""
    if not segments:
        _run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=48000:cl=stereo", "-t", f"{total:.2f}", str(out)])
        return out
    cmd = ["ffmpeg", "-y", "-v", "error"]
    for p, _ in segments:
        cmd += ["-i", p]
    cmd += ["-f", "lavfi", "-t", f"{total:.2f}", "-i", "anullsrc=r=48000:cl=stereo"]
    parts = []
    for i, (_, start) in enumerate(segments):
        ms = int(start * 1000)
        parts.append(f"[{i}:a]aresample=48000,aformat=channel_layouts=stereo,adelay={ms}|{ms}[a{i}]")
    mix_in = "".join(f"[a{i}]" for i in range(len(segments))) + f"[{len(segments)}:a]"
    parts.append(f"{mix_in}amix=inputs={len(segments) + 1}:duration=longest:normalize=0[out]")
    cmd += ["-filter_complex", ";".join(parts), "-map", "[out]", "-t", f"{total:.2f}", str(out)]
    _run(cmd)
    return out


def final_mux(run_dir: Path, video: Path, vo: Path, ass: Path, music_dir: Path | None, total: float) -> Path:
    out = run_dir / "final.mp4"
    music = sorted(music_dir.glob("*.mp3")) + sorted(music_dir.glob("*.wav")) if music_dir and music_dir.exists() else []
    cmd = ["ffmpeg", "-y", "-v", "error", "-i", video.name, "-i", vo.name]
    if music:
        track = random.choice(music)
        cmd += ["-stream_loop", "-1", "-i", str(track.resolve())]
        afilter = "[2:a]volume=0.12[m];[1:a][m]amix=inputs=2:duration=first:normalize=0[a]"
    else:
        afilter = "[1:a]anull[a]"
    cmd += ["-filter_complex", f"[0:v]subtitles={ass.name}[v];{afilter}", "-map", "[v]", "-map", "[a]",
            "-t", f"{total:.2f}", "-c:v", "libx264", "-pix_fmt", "yuv420p", "-crf", "19", "-c:a", "aac", "-b:a", "160k",
            "-movflags", "+faststart", out.name]
    _run(cmd, cwd=str(run_dir))
    return out
