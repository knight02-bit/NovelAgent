"""事件总线：async pub/sub，支持分支过滤、类型过滤、因果链。"""

from __future__ import annotations

import asyncio
from collections import defaultdict
from typing import Any, Callable, Coroutine

from backend.core.event_types import EventType, SystemEvent

EventHandler = Callable[[SystemEvent], Coroutine[Any, Any, None]]


class EventBus:
    """异步事件总线，支持按事件类型/分支订阅和过滤。"""

    def __init__(self) -> None:
        self._handlers: dict[str, list[EventHandler]] = defaultdict(list)
        self._events: list[SystemEvent] = []
        self._lock = asyncio.Lock()

    async def publish(self, event: SystemEvent) -> None:
        """发布事件到总线，通知所有匹配的订阅者。"""
        async with self._lock:
            self._events.append(event)

        # 通知精确匹配和通配符订阅者
        handlers = list(self._handlers.get(event.type.value, []))
        handlers.extend(self._handlers.get("*", []))

        for handler in handlers:
            try:
                await handler(event)
            except Exception:
                # 订阅者异常不应阻断总线
                pass

    def subscribe(self, event_type: str | EventType, handler: EventHandler) -> None:
        """订阅指定类型的事件。传入 '*' 订阅所有事件。"""
        key = event_type.value if isinstance(event_type, EventType) else event_type
        self._handlers[key].append(handler)

    def unsubscribe(self, event_type: str | EventType, handler: EventHandler) -> None:
        """取消订阅。"""
        key = event_type.value if isinstance(event_type, EventType) else event_type
        if key in self._handlers:
            self._handlers[key] = [h for h in self._handlers[key] if h is not handler]

    def get_events(
        self,
        branch_id: str | None = None,
        event_type: str | EventType | None = None,
        limit: int | None = None,
    ) -> list[SystemEvent]:
        """查询事件，支持按分支和类型过滤。"""
        result = list(self._events)

        if branch_id is not None:
            result = [e for e in result if e.branch_id == branch_id]

        if event_type is not None:
            type_val = event_type.value if isinstance(event_type, EventType) else event_type
            result = [e for e in result if e.type.value == type_val]

        if limit is not None:
            result = result[-limit:]

        return result

    def get_event_by_id(self, event_id: Any) -> SystemEvent | None:
        """按 ID 查找事件。"""
        for event in self._events:
            if event.id == event_id:
                return event
        return None

    def get_causal_chain(self, event_id: Any) -> list[SystemEvent]:
        """获取事件的因果链（从当前事件回溯到根因）。"""
        chain: list[SystemEvent] = []
        current = self.get_event_by_id(event_id)
        while current is not None:
            chain.append(current)
            if current.parent_event_id is None:
                break
            current = self.get_event_by_id(current.parent_event_id)
        return chain

    def clear(self) -> None:
        """清空所有事件（用于测试）。"""
        self._events.clear()

    @property
    def event_count(self) -> int:
        return len(self._events)
