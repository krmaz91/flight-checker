from __future__ import annotations

import random
import time
from dataclasses import dataclass
from typing import AsyncIterator


@dataclass
class BackoffConfig:
    base_delay_s: float = 1.0
    max_delay_s: float = 4.0
    timeout_s: float = 20.0


async def backoff_iterator(cfg: BackoffConfig) -> AsyncIterator[float]:
    start = time.monotonic()
    attempt = 0
    while True:
        elapsed = time.monotonic() - start
        if elapsed >= cfg.timeout_s:
            return
        delay = min(cfg.base_delay_s * (2**attempt), cfg.max_delay_s)
        jitter = random.uniform(0, delay * 0.25)
        yield delay + jitter
        attempt += 1
