from __future__ import annotations

from collections import defaultdict, deque
import json
import logging
import threading
from typing import Any

from .schemas import CanonicalEvent

logger = logging.getLogger("aegis.bus")


class EventBus:
    """Redis Streams event bus with seamless in-memory ring-buffer fallback."""

    def __init__(self, redis_url: str, infra_mode: str = "auto", maxlen: int = 4000) -> None:
        self.redis_url = redis_url
        self.infra_mode = infra_mode
        self.maxlen = maxlen
        self.backend = "memory"
        self._redis: Any = None
        self._lock = threading.Lock()
        self._streams: dict[str, deque[dict[str, Any]]] = defaultdict(lambda: deque(maxlen=maxlen))
        self._connect()

    def _connect(self) -> None:
        if self.infra_mode == "memory":
            return
        try:
            import redis  # type: ignore

            client = redis.Redis.from_url(self.redis_url, decode_responses=True, socket_connect_timeout=1.5)
            client.ping()
            self._redis = client
            self.backend = "redis_streams"
            logger.info("Connected to Redis Streams at %s", self.redis_url)
        except Exception as exc:
            if self.infra_mode == "strict":
                raise RuntimeError(f"Strict infra mode requires Redis: {exc}") from exc
            self.backend = "memory"
            logger.info("Redis unavailable (%s); using in-memory stream bus.", exc)

    def publish(self, event: CanonicalEvent) -> str:
        serialized = event.model_dump()
        with self._lock:
            self._streams[event.stream].append(serialized)
        if self._redis is not None:
            try:
                msg_id = self._redis.xadd(
                    event.stream,
                    {"event": json.dumps(serialized)},
                    maxlen=self.maxlen,
                    approximate=True,
                )
                return str(msg_id)
            except Exception as exc:
                logger.warning("Redis xadd failed, retained in local stream: %s", exc)
        return event.event_id

    def read_recent(self, stream: str, limit: int = 100) -> list[dict[str, Any]]:
        with self._lock:
            items = list(self._streams[stream])
        return items[-limit:]

    def read_all_recent(self, limit_per_stream: int = 50) -> dict[str, list[dict[str, Any]]]:
        with self._lock:
            return {k: list(v)[-limit_per_stream:] for k, v in self._streams.items()}

    def stats(self) -> dict[str, Any]:
        with self._lock:
            counts = {k: len(v) for k, v in self._streams.items()}
        return {"backend": self.backend, "streams": counts, "total_events": sum(counts.values())}

    def clear(self) -> None:
        with self._lock:
            self._streams.clear()
