"""YouTube Data API v3: research (search/videos/comments) + optional upload.

Quota (default 10,000 units/day): search.list = 100, videos.list = 1, commentThreads.list = 1,
videos.insert = ~1,600. Quota is tracked in the DB and enforced before each call."""
from __future__ import annotations

import datetime as dt
import re
from pathlib import Path

import requests

from .. import fake
from ..config import is_dry, secret

BASE = "https://www.googleapis.com/youtube/v3"


class QuotaExceeded(RuntimeError):
    pass


def iso_duration_sec(s: str) -> int:
    m = re.match(r"P(?:(\d+)D)?T?(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?", s or "")
    if not m:
        return 0
    d, h, mi, se = (int(x) if x else 0 for x in m.groups())
    return d * 86400 + h * 3600 + mi * 60 + se


class YouTube:
    def __init__(self, cfg: dict, db) -> None:
        self.cfg, self.db = cfg, db
        self.dry = is_dry(cfg)
        self.key = secret("YOUTUBE_API_KEY")
        if not self.dry and not self.key:
            raise RuntimeError("YOUTUBE_API_KEY missing in .env (needed in live mode for research)")
        self.quota = cfg["research"]["youtube_daily_quota"]

    def _charge(self, units: int) -> None:
        if self.db.yt_units_today() + units > self.quota:
            raise QuotaExceeded("YouTube daily quota would be exceeded")
        self.db.yt_charge(units)

    def _get(self, path: str, params: dict, units: int) -> dict:
        self._charge(units)
        r = requests.get(f"{BASE}/{path}", params={**params, "key": self.key}, timeout=30)
        if r.status_code == 403 and "quota" in r.text.lower():
            raise QuotaExceeded(r.text[:200])
        r.raise_for_status()
        return r.json()

    def search_shorts(self, query: str, max_results: int, lookback_days: int) -> list[dict]:
        if self.dry:
            return fake.youtube_search(query, max_results)
        after = (dt.datetime.utcnow() - dt.timedelta(days=lookback_days)).strftime("%Y-%m-%dT%H:%M:%SZ")
        data = self._get("search", {"part": "snippet", "q": query, "type": "video", "videoDuration": "short",
                                    "order": "viewCount", "publishedAfter": after, "maxResults": max_results,
                                    "relevanceLanguage": "en", "regionCode": self.cfg["creator"]["country"]}, 100)
        ids = [i["id"]["videoId"] for i in data.get("items", []) if i.get("id", {}).get("videoId")]
        return self.videos(ids)

    def videos(self, ids: list[str]) -> list[dict]:
        if not ids:
            return []
        if self.dry:
            return [v for v in fake.youtube_search("|".join(ids), len(ids))]
        data = self._get("videos", {"part": "snippet,statistics,contentDetails", "id": ",".join(ids[:50])}, 1)
        out = []
        now = dt.datetime.utcnow()
        for it in data.get("items", []):
            sn, st = it["snippet"], it.get("statistics", {})
            pub = dt.datetime.strptime(sn["publishedAt"][:19], "%Y-%m-%dT%H:%M:%S")
            age = max((now - pub).total_seconds() / 86400, 0.25)
            views = int(st.get("viewCount", 0))
            out.append({"video_id": it["id"], "title": sn["title"], "channel": sn.get("channelTitle"),
                        "views": views, "likes": int(st.get("likeCount", 0)), "comments": int(st.get("commentCount", 0)),
                        "age_days": round(age, 2), "views_per_day": round(views / age, 1),
                        "duration_sec": iso_duration_sec(it.get("contentDetails", {}).get("duration", ""))})
        return out

    def top_comments(self, video_id: str, n: int = 20) -> list[str]:
        if self.dry:
            return ["so relatable 😂", "where can I buy this?", "the ending got me"]
        try:
            data = self._get("commentThreads", {"part": "snippet", "videoId": video_id, "maxResults": n,
                                                "order": "relevance", "textFormat": "plainText"}, 1)
        except requests.HTTPError:
            return []  # comments disabled etc.
        return [i["snippet"]["topLevelComment"]["snippet"]["textDisplay"][:300] for i in data.get("items", [])]

    # ── upload (only after human approval; needs OAuth desktop client) ──
    def upload(self, video_path: str, title: str, description: str, tags: list[str], privacy: str) -> str:
        if is_dry(self.cfg):
            return "DRYRUN_VIDEO_ID"
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
        from googleapiclient.http import MediaFileUpload

        scopes = ["https://www.googleapis.com/auth/youtube.upload"]
        root = Path(self.cfg["root"])
        token = Path(self.cfg["paths"]["data"]) / "yt_token.json"
        creds = Credentials.from_authorized_user_file(str(token), scopes) if token.exists() else None
        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                secret_file = root / (secret("YOUTUBE_CLIENT_SECRET_FILE") or "client_secret.json")
                creds = InstalledAppFlow.from_client_secrets_file(str(secret_file), scopes).run_local_server(port=0)
            token.write_text(creds.to_json())
        self._charge(1600)
        yt = build("youtube", "v3", credentials=creds)
        body = {"snippet": {"title": title[:100], "description": description[:4900], "tags": tags[:15], "categoryId": "26"},
                "status": {"privacyStatus": privacy, "selfDeclaredMadeForKids": False}}
        req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(video_path, resumable=True))
        resp = None
        while resp is None:
            _, resp = req.next_chunk()
        return resp["id"]

    def stats(self, video_ids: list[str]) -> dict[str, dict]:
        return {v["video_id"]: v for v in self.videos(video_ids)}
