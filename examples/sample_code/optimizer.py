"""Sample source module referenced by the example LaTeX papers."""

from __future__ import annotations

from dataclasses import dataclass

MAX_QUEUE_DEPTH = 256


@dataclass
class CacheEntry:
    key: str
    last_access_ms: int
    size_bytes: int


def compute_backoff_delay(attempt: int, base_ms: int = 10, cap_ms: int = 400) -> int:
    """Return bounded exponential backoff delay in milliseconds."""
    delay = base_ms * (2 ** max(0, attempt))
    return min(delay, cap_ms)


def prune_stale_entries(entries: list[CacheEntry], now_ms: int, ttl_ms: int) -> list[CacheEntry]:
    """Keep only entries accessed within the TTL window."""
    cutoff = now_ms - ttl_ms
    return [entry for entry in entries if entry.last_access_ms >= cutoff]


class AdaptiveBatchScheduler:
    """Adjusts batch sizes based on observed queue latency."""

    def __init__(self, target_latency_ms: float = 25.0, min_batch: int = 4, max_batch: int = 64) -> None:
        self.target_latency_ms = target_latency_ms
        self.min_batch = min_batch
        self.max_batch = max_batch
        self.current_batch = min_batch

    def update_batch_size(self, observed_latency_ms: float) -> int:
        if observed_latency_ms > self.target_latency_ms:
            self.current_batch = max(self.min_batch, self.current_batch // 2)
        elif observed_latency_ms < self.target_latency_ms * 0.7:
            self.current_batch = min(self.max_batch, self.current_batch + 4)
        return self.current_batch
