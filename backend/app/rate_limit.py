"""Prosty limiter żądań w pamięci (okno przesuwne).

Wystarcza dla jednej instancji serwera (darmowy plan Render). Przy wielu instancjach
trzeba by przenieść liczniki do współdzielonego magazynu, np. Redis.
"""

import time
from collections import deque
from collections.abc import Callable
from threading import Lock


class RateLimiter:
    def __init__(
        self,
        limit: int,
        window_seconds: float,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self._limit = limit
        self._window = window_seconds
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}
        self._lock = Lock()

    def hit(self, key: str) -> float | None:
        """Rejestruje żądanie. Zwraca None, jeśli jest dozwolone, albo liczbę sekund
        do momentu, w którym klient może spróbować ponownie."""
        now = self._clock()
        with self._lock:
            hits = self._hits.setdefault(key, deque())
            while hits and now - hits[0] >= self._window:
                hits.popleft()
            if len(hits) >= self._limit:
                return max(self._window - (now - hits[0]), 1.0)
            hits.append(now)
            self._cleanup(now)
            return None

    def _cleanup(self, now: float) -> None:
        # Usuwamy klucze bez aktywnych wpisów, żeby słownik nie rósł bez końca
        if len(self._hits) > 10_000:
            stale = [k for k, v in self._hits.items() if not v or now - v[-1] >= self._window]
            for key in stale:
                del self._hits[key]
