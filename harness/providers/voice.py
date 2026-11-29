"""Voice-over. Sarvam Bulbul (Indian languages + Indian English) or a silent placeholder."""
from __future__ import annotations

import base64
import subprocess
from pathlib import Path

import requests

from ..config import is_dry, secret

SARVAM_URL = "https://api.sarvam.ai/text-to-speech"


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


def synthesize(cfg: dict, text: str, lang: str, out: Path, fallback_sec: float) -> dict:
    """Returns {"path", "duration", "provider"}. Falls back to silence if no key / dry run."""
    out.parent.mkdir(parents=True, exist_ok=True)
    key = secret("SARVAM_API_KEY")
    vc = cfg["voice"]
    if is_dry(cfg) or vc["provider"] != "sarvam" or not key or not text.strip():
        _silence(out, fallback_sec)
        return {"path": str(out), "duration": probe_duration(str(out)), "provider": "silence"}
    body = {"text": text[:2400], "model": vc["model"], "speaker": vc["speakers"].get(lang, "shubh")}
    code = vc["language_codes"].get(lang, "en-IN")
    headers = {"api-subscription-key": key, "Content-Type": "application/json"}
    last = ""
    for lang_field in ("target_language_code", "language_code"):  # field name differs across API versions
        r = requests.post(SARVAM_URL, headers=headers, json={**body, lang_field: code}, timeout=60)
        if r.ok:
            audios = r.json().get("audios", [])
            out.write_bytes(base64.b64decode("".join(audios)))
            return {"path": str(out), "duration": probe_duration(str(out)), "provider": "sarvam"}
        last = f"{r.status_code} {r.text[:200]}"
        if r.status_code not in (400, 422):
            break
    raise RuntimeError(f"Sarvam TTS failed: {last}")
