import threading
from dataclasses import dataclass
from typing import Any

_ctx = threading.local()


@dataclass
class Send:
    node: str
    arg: Any


@dataclass
class Command:
    resume: Any = None


@dataclass
class RetryPolicy:
    max_attempts: int = 3
    initial_interval: float = 1.0
    backoff_factor: float = 2.0


class GraphInterrupt(Exception):
    def __init__(self, value):
        super().__init__("interrupt")
        self.value = value


def interrupt(value):
    resume = getattr(_ctx, "resume", None)
    if resume is not None:
        _ctx.resume = None
        return resume
    raise GraphInterrupt(value)
