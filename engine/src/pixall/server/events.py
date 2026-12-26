"""事件总线：worker/池/规则的统一事件出口，WS 广播与通知渠道共同消费。"""

from __future__ import annotations

import asyncio
from collections import deque
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any


@dataclass
class Event:
    kind: str  # job.started | file.downloaded | file.failed | breaker.tripped | account.429 ...
    payload: dict[str, Any] = field(default_factory=dict)
    at: str = ""

    def __post_init__(self) -> None:
        if not self.at:
            self.at = datetime.now(timezone.utc).isoformat()


class EventBus:
    """进程内事件总线：WS 广播 + 最近事件环形缓冲（轮询兜底）。"""

    def __init__(self, buffer_size: int = 500) -> None:
        self._subs: set[asyncio.Queue] = set()
        self._buffer: deque[Event] = deque(maxlen=buffer_size)

    def emit(self, event: Event) -> None:
        self._buffer.append(event)
        for q in list(self._subs):
            try:
                q.put_nowait(event)
            except asyncio.QueueFull:
                pass

    async def subscribe(self) -> asyncio.Queue:
        q: asyncio.Queue = asyncio.Queue(maxsize=1000)
        self._subs.add(q)
        return q

    def unsubscribe(self, q: asyncio.Queue) -> None:
        self._subs.discard(q)

    def recent(self, n: int = 50) -> list[Event]:
        return list(self._buffer)[-n:]
