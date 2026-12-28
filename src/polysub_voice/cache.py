"""Thread-safe bounded LRU cache for synthesized audio clips."""

from __future__ import annotations

import threading
from collections import OrderedDict
from dataclasses import dataclass
from typing import Optional, Tuple


@dataclass(frozen=True)
class CachedAudio:
    data: bytes
    media_type: str
    duration_seconds: float
    sample_rate: int


class AudioLRUCache:
    """In-memory LRU cache bounded by both item count and total byte size."""

    def __init__(self, max_items: int = 128, max_bytes: int = 32 * 1024 * 1024) -> None:
        self._max_items = max(1, max_items)
        self._max_bytes = max(1024, max_bytes)
        self._entries: OrderedDict[Tuple[str, ...], CachedAudio] = OrderedDict()
        self._total_bytes = 0
        self._lock = threading.Lock()
        self.hits = 0
        self.misses = 0

    def get(self, key: Tuple[str, ...]) -> Optional[CachedAudio]:
        with self._lock:
            entry = self._entries.get(key)
            if entry is None:
                self.misses += 1
                return None
            self._entries.move_to_end(key)
            self.hits += 1
            return entry

    def put(self, key: Tuple[str, ...], value: CachedAudio) -> None:
        size = len(value.data)
        if size > self._max_bytes:
            return
        with self._lock:
            existing = self._entries.pop(key, None)
            if existing is not None:
                self._total_bytes -= len(existing.data)
            self._entries[key] = value
            self._total_bytes += size
            while len(self._entries) > self._max_items or self._total_bytes > self._max_bytes:
                _, evicted = self._entries.popitem(last=False)
                self._total_bytes -= len(evicted.data)

    def clear(self) -> int:
        with self._lock:
            count = len(self._entries)
            self._entries.clear()
            self._total_bytes = 0
            return count

    def stats(self) -> dict:
        with self._lock:
            return {
                "items": len(self._entries),
                "bytes": self._total_bytes,
                "max_items": self._max_items,
                "max_bytes": self._max_bytes,
                "hits": self.hits,
                "misses": self.misses,
            }
