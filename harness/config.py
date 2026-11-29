"""Config + .env loading. Secrets only ever come from the environment."""
from __future__ import annotations

import os
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parent.parent


def load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        k, v = line.split("=", 1)
        k, v = k.strip(), v.strip().strip('"').strip("'")
        if k and v and k not in os.environ:
            os.environ[k] = v


def load_config(path: str | Path | None = None) -> dict:
    load_dotenv(ROOT / ".env")
    p = Path(path) if path else ROOT / "config.yaml"
    cfg = yaml.safe_load(p.read_text(encoding="utf-8"))
    for key in ("data", "runs", "inbox", "reports"):
        d = ROOT / cfg["paths"][key]
        d.mkdir(parents=True, exist_ok=True)
        cfg["paths"][key] = str(d)
    cfg["root"] = str(ROOT)
    if os.environ.get("HARNESS_MODE"):
        cfg["mode"] = os.environ["HARNESS_MODE"]
    return cfg


def is_dry(cfg: dict) -> bool:
    return cfg.get("mode", "dry_run") != "live"


def secret(name: str) -> str | None:
    v = os.environ.get(name)
    return v if v else None
