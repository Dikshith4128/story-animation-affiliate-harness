"""Shared runtime context handed to graph node classes (config, LLM, DBs, providers)."""
from __future__ import annotations

from dataclasses import dataclass

from .config import load_config
from .db import DB, open_db
from .llm import LLM
from .memory.kg import KG, open_kg
from .memory.store import MemoryStore, open_store
from .providers.affiliate import get_provider
from .providers.youtube import YouTube


@dataclass
class Ctx:
    cfg: dict
    llm: LLM
    db: DB
    store: MemoryStore
    kg: KG
    affiliate: object
    _yt: YouTube | None = None

    @property
    def yt(self) -> YouTube:
        if self._yt is None:
            self._yt = YouTube(self.cfg, self.db)
        return self._yt


def build_ctx(config_path: str | None = None) -> Ctx:
    cfg = load_config(config_path)
    db = open_db(cfg)
    return Ctx(cfg=cfg, llm=LLM(cfg), db=db, store=open_store(cfg), kg=open_kg(cfg), affiliate=get_provider(cfg, db))
