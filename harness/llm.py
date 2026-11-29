"""LLM client. Live mode: Anthropic Messages API over HTTPS (no SDK needed).
Dry-run mode: deterministic fake responses (harness.fake) so the whole graph runs with no keys.

L0 self-repair: json() re-asks once with the parse error if the model returns invalid JSON."""
from __future__ import annotations

import base64
import json
import re
import time
from pathlib import Path

import requests

from .budget import Meter
from .config import is_dry, secret

API_URL = "https://api.anthropic.com/v1/messages"


class LLMError(RuntimeError):
    pass


def _extract_json(text: str):
    text = text.strip()
    text = re.sub(r"^```(?:json)?\s*|\s*```$", "", text)
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass
    for open_c, close_c in (("{", "}"), ("[", "]")):
        s, e = text.find(open_c), text.rfind(close_c)
        if s != -1 and e > s:
            try:
                return json.loads(text[s : e + 1])
            except json.JSONDecodeError:
                continue
    raise ValueError("no valid JSON found")


class LLM:
    def __init__(self, cfg: dict) -> None:
        self.cfg = cfg
        self.dry = is_dry(cfg)
        self.key = secret("ANTHROPIC_API_KEY")
        if not self.dry and not self.key:
            raise LLMError("ANTHROPIC_API_KEY missing in .env (or set mode: dry_run)")

    def _model(self, role: str) -> str:
        return self.cfg["llm"].get(f"{role}_model", self.cfg["llm"]["writer_model"])

    def _call(self, system: str, prompt: str, role: str, images: list[str] | None, meter: Meter | None) -> str:
        content: list[dict] = []
        for img in images or []:
            data = base64.b64encode(Path(img).read_bytes()).decode()
            content.append({"type": "image", "source": {"type": "base64", "media_type": "image/png", "data": data}})
        content.append({"type": "text", "text": prompt})
        body = {
            "model": self._model(role),
            "max_tokens": self.cfg["llm"]["max_tokens"],
            "system": system,
            "messages": [{"role": "user", "content": content}],
        }
        headers = {"x-api-key": self.key, "anthropic-version": "2023-06-01", "content-type": "application/json"}
        last = None
        for attempt in range(4):
            try:
                r = requests.post(API_URL, headers=headers, json=body, timeout=180)
                if r.status_code in (429, 500, 502, 503, 529):
                    last = f"HTTP {r.status_code}"
                    time.sleep(2 ** attempt * 3)
                    continue
                if r.status_code >= 400:
                    raise LLMError(f"Anthropic API {r.status_code}: {r.text[:300]}")
                data = r.json()
                usage = data.get("usage", {})
                if meter:
                    price = self.cfg["llm"].get("pricing_inr_per_mtok", {})
                    inr = usage.get("input_tokens", 0) / 1e6 * price.get("input", 0) + usage.get(
                        "output_tokens", 0
                    ) / 1e6 * price.get("output", 0)
                    meter.add(llm_calls=1, inr=inr)
                return "".join(b.get("text", "") for b in data.get("content", []) if b.get("type") == "text")
            except requests.RequestException as e:
                last = str(e)
                time.sleep(2 ** attempt * 2)
        raise LLMError(f"Anthropic API failed after retries: {last}")

    def text(self, prompt: str, system: str = "", role: str = "writer", images=None, meter=None, task: str = "") -> str:
        if self.dry:
            from . import fake

            if meter:
                meter.add(llm_calls=1)
            out = fake.respond(task, prompt)
            return out if isinstance(out, str) else json.dumps(out)
        return self._call(system, prompt, role, images, meter)

    def json(self, prompt: str, system: str = "", role: str = "writer", images=None, meter=None, task: str = ""):
        if self.dry:
            from . import fake

            if meter:
                meter.add(llm_calls=1)
            return fake.respond(task, prompt)
        raw = self._call(system, prompt, role, images, meter)
        try:
            return _extract_json(raw)
        except ValueError as e:  # L0 self-repair: one re-ask with the error
            fix = (
                f"Your previous reply was not valid JSON ({e}). Reply again with ONLY the JSON.\n\n"
                f"Previous reply:\n{raw[:4000]}"
            )
            raw2 = self._call(system, fix, role, None, meter)
            return _extract_json(raw2)
