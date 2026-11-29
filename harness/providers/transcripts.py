"""Transcript fetching via youtube-transcript-api, cached forever in the DB.

YouTube blocks cloud/datacenter IPs — run from your home connection, keep volume low.
A RequestBlocked error marks the video 'blocked' and research continues without it."""
from __future__ import annotations

import threading
import time

from .. import fake
from ..config import is_dry, secret

_rate_lock = threading.Lock()
_last = [0.0]


def _throttle(delay: float) -> None:
    with _rate_lock:
        wait = _last[0] + delay - time.time()
        if wait > 0:
            time.sleep(wait)
        _last[0] = time.time()


def get_transcript(cfg: dict, db, video_id: str, languages=("en", "hi")) -> str | None:
    rows = db.x("SELECT text, status FROM transcripts WHERE video_id=?", (video_id,))
    if rows:
        return rows[0]["text"] if rows[0]["status"] == "ok" else None
    if is_dry(cfg):
        text, status = fake.transcript(video_id), "ok"
    else:
        _throttle(cfg["research"]["transcript_delay_sec"])
        text, status = None, "missing"
        try:
            from youtube_transcript_api import YouTubeTranscriptApi

            kwargs = {}
            proxy = secret("TRANSCRIPT_PROXY_URL")
            if proxy:
                from youtube_transcript_api.proxies import GenericProxyConfig

                kwargs["proxy_config"] = GenericProxyConfig(http_url=proxy, https_url=proxy)
            api = YouTubeTranscriptApi(**kwargs)
            if hasattr(api, "fetch"):  # v1.x
                fetched = api.fetch(video_id, languages=list(languages))
                text = " ".join(s.text for s in fetched.snippets)
            else:  # legacy 0.x
                text = " ".join(s["text"] for s in YouTubeTranscriptApi.get_transcript(video_id, languages=list(languages)))
            status = "ok"
        except Exception as e:  # NoTranscriptFound, TranscriptsDisabled, RequestBlocked, ...
            status = "blocked" if "Block" in type(e).__name__ else "missing"
    db.x("INSERT OR REPLACE INTO transcripts VALUES (?,?,?,?)", (video_id, text, status, time.time()))
    return text
