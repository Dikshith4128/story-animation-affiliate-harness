"""Affiliate providers.

AmazonManualProvider (default): you paste product facts into inbox/products/<ASIN>.yaml
(copy from the listing + current fee schedule). Links are built with a per-video tracking ID
taken from inbox/tracking_ids.txt (create IDs in Associates Central → Manage Tracking IDs).

AmazonCreatorsProvider: placeholder for the Amazon Creators API (PA-API 5 was retired in 2026).
Implement once Amazon grants you access; keep the same interface."""
from __future__ import annotations

from pathlib import Path

import yaml

EXAMPLE = """# Copy facts from the product listing. Only facts listed here may appear as claims in videos.
id: B0EXAMPLE1                 # ASIN
title: "Magnetic Cable Organizer Clips (Pack of 6)"
short_name: "cable clips"
url: "https://www.amazon.in/dp/B0EXAMPLE1"
category: "home & kitchen"
price_inr: 299                 # used only for scoring; never stated in videos
commission_rate: 0.05          # from the CURRENT Associates fee schedule for this category
rating: 4.3
review_count: 2150
features:
  - "Holds up to 6 cables on the desk edge"
  - "Magnetic clips detach for quick unplugging"
  - "Adhesive base, no drilling"
colors: ["black"]
size_cm: 12
model_hint: flat               # box | bottle | cylinder | flat | sphere | device | cable
model_glb: ""                  # optional path to a .glb model of the product
"""


class AmazonManualProvider:
    def __init__(self, cfg: dict, db) -> None:
        self.cfg, self.db = cfg, db
        self.dir = Path(cfg["paths"]["inbox"]) / "products"
        self.dir.mkdir(parents=True, exist_ok=True)
        ex = self.dir / "_example.yaml.txt"
        if not ex.exists():
            ex.write_text(EXAMPLE, encoding="utf-8")

    def candidates(self) -> list[dict]:
        out = []
        for p in sorted(self.dir.glob("*.yaml")):
            try:
                d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
                if str(d.get("id", "")).startswith("B0SAMPLE") and self.cfg.get("mode") == "live":
                    continue  # demo product: dry-run only
                if d.get("id") and d.get("features"):
                    out.append(d)
            except yaml.YAMLError as e:
                print(f"[warn] bad product file {p.name}: {e}")
        return out

    def facts(self, product_id: str) -> dict | None:
        return next((c for c in self.candidates() if c["id"] == product_id), None)

    def assign_tracking_id(self, run_id: str) -> str:
        f = Path(self.cfg["paths"]["inbox"]) / "tracking_ids.txt"
        pool = [l.strip() for l in f.read_text(encoding="utf-8").splitlines() if l.strip()] if f.exists() else []
        used = {r["tracking_id"] for r in self.db.x("SELECT tracking_id FROM tracking_ids_used")}
        mine = self.db.x("SELECT tracking_id FROM tracking_ids_used WHERE run_id=?", (run_id,))
        if mine:
            return mine[0]["tracking_id"]
        for tid in pool:
            if tid not in used:
                self.db.x("INSERT INTO tracking_ids_used VALUES (?,?)", (tid, run_id))
                return tid
        return self.cfg["affiliate"]["default_tracking_id"] or "YOURTAG-21"

    def link(self, product: dict, tracking_id: str) -> str:
        return f"https://{self.cfg['affiliate']['marketplace_domain']}/dp/{product['id']}?tag={tracking_id}"


class AmazonCreatorsProvider(AmazonManualProvider):
    def candidates(self) -> list[dict]:
        raise NotImplementedError(
            "Amazon Creators API not wired yet. When Amazon grants access (Associates Central → Creators API), "
            "implement OAuth2 token + item lookup here. Until then use provider: amazon_manual."
        )


def get_provider(cfg: dict, db):
    return AmazonCreatorsProvider(cfg, db) if cfg["affiliate"]["provider"] == "amazon_creators" else AmazonManualProvider(cfg, db)
