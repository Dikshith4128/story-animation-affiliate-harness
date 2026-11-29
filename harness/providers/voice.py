"""Voice-over. edge-tts (free, high quality), gTTS (free), Sarvam Bulbul (paid), or silence."""
from __future__ import annotations

import asyncio
import base64
import subprocess
from pathlib import Path

import requests

from ..config import is_dry, secret

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"

GTTS_LANG_MAP = {
    "en": "en", "hi": "hi", "te": "te", "ta": "ta",
    "kn": "kn", "ml": "ml", "bn": "bn", "mr": "mr",
}

EDGE_TTS_VOICES = {
    "en": "en-IN-NeerjaNeural",
    "hi": "hi-IN-SwaraNeural",
    "te": "te-IN-ShrutiNeural",
    "ta": "ta-IN-PallaviNeural",
    "kn": "kn-IN-SapnaNeural",
    "ml": "ml-IN-SobhanaNeural",
    "bn": "bn-IN-TanishaaNeural",
    "mr": "mr-IN-AarohiNeural",
}


def probe_duration(path: str) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except ValueError:
        return 0.0


def _silence(out: Path, seconds: float) -> None:
    subprocess.run(["ffmpeg", "-y", "-v", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono",
                    "-t", f"{max(seconds, 0.3):.2f}", str(out)], check=True)


def _edge_tts_synthesize(text: str, lang: str, out: Path) -> dict:
    import edge_tts
    voice = EDGE_TTS_VOICES.get(lang, "en-IN-NeerjaNeural")
    mp3 = out.with_suffix(".mp3")

    async def _run():
        comm = edge_tts.Communicate(text[:5000], voice)
        await comm.save(str(mp3))

    asyncio.run(_run())
    if out.suffix != ".mp3":
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), str(out)], check=True)
        mp3.unlink(missing_ok=True)
    return {"path": str(out), "duration": probe_duration(str(out)), "provider": "edge_tts"}


def _gtts_synthesize(text: str, lang: str, out: Path) -> dict:
    from gtts import gTTS
    tts_lang = GTTS_LANG_MAP.get(lang, "en")
    tts = gTTS(text=text[:5000], lang=tts_lang)
    mp3 = out.with_suffix(".mp3")
    tts.save(str(mp3))
    if out.suffix != ".mp3":
        subprocess.run(["ffmpeg", "-y", "-v", "error", "-i", str(mp3), str(out)], check=True)
        mp3.unlink(missing_ok=True)
    return {"path": str(out), "duration": probe_duration(str(out)), "provider": "gtts"}


def synthesize(cfg: dict, text: str, lang: str, out: Path, fallback_sec: float) -> dict:
    """Returns {"path", "duration", "provider"}. Falls back to silence if no key / dry run."""
    out.parent.mkdir(parents=True, exist_ok=True)
    vc = cfg["voice"]
    provider = vc["provider"]

    if is_dry(cfg) or not text.strip():
        _silence(out, fallback_sec)
        return {"path": str(out), "duration": probe_duration(str(out)), "provider": "silence"}

    if provider == "edge_tts":
        return _edge_tts_synthesize(text, lang, out)

    if provider == "gtts":
        return _gtts_synthesize(text, lang, out)

    if provider != "sarvam":
        _silence(out, fallback_sec)
        return {"path": str(out), "duration": probe_duration(str(out)), "provider": "silence"}

    key = secret("SARVAM_API_KEY")
    if not key:
        _silence(out, fallback_sec)
        return {"path": str(out), "duration": probe_duration(str(out)), "provider": "silence"}
    body = {"text": text[:2400], "model": vc["model"], "speaker": vc["speakers"].get(lang, "shubh")}
    code = vc["language_codes"].get(lang, "en-IN")
    headers = {"api-subscription-key": key, "Content-Type": "application/json"}
    last = ""
    for lang_field in ("target_language_code", "language_code"):
        r = requests.post(SARVAM_URL, headers=headers, json={**body, lang_field: code}, timeout=60)
        if r.ok:
            audios = r.json().get("audios", [])
            out.write_bytes(base64.b64decode("".join(audios)))
            return {"path": str(out), "duration": probe_duration(str(out)), "provider": "sarvam"}
        last = f"{r.status_code} {r.text[:200]}"
        if r.status_code not in (400, 422):
            break
    raise RuntimeError(f"Sarvam TTS failed: {last}")
