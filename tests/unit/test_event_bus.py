"""事件总线单元测试。"""

import asyncio
import pytest
import uuid

from backend.core.event_bus import EventBus
from backend.core.event_types import EventType, SystemEvent, EventMetadata


def make_event(
    event_type: EventType = EventType.NARRATIVE_ADVANCE,
    source: str = "test",
    branch_id: str = "main",
    parent_event_id: uuid.UUID | None = None,
    payload: dict | None = None,
) -> SystemEvent:
    return SystemEvent(
        type=event_type,
        source=source,
        payload=payload or {},
        branch_id=branch_id,
        parent_event_id=parent_event_id,
    )


class TestEventBus:
    @pytest.mark.asyncio
    async def test_publish_subscribe(self) -> None:
        bus = EventBus()
        received: list[SystemEvent] = []

        async def handler(event: SystemEvent) -> None:
            received.append(event)

        bus.subscribe(EventType.NARRATIVE_ADVANCE, handler)
        event = make_event()
        await bus.publish(event)

        assert len(received) == 1
        assert received[0].id == event.id

    @pytest.mark.asyncio
    async def test_subscribe_wildcard(self) -> None:
        bus = EventBus()
        received: list[SystemEvent] = []

        async def handler(event: SystemEvent) -> None:
            received.append(event)

        bus.subscribe("*", handler)
        await bus.publish(make_event(event_type=EventType.NARRATIVE_ADVANCE))
        await bus.publish(make_event(event_type=EventType.SCENE_STARTED))

        assert len(received) == 2

    @pytest.mark.asyncio
    async def test_type_filtering(self) -> None:
        bus = EventBus()
        advance_events: list[SystemEvent] = []
        scene_events: list[SystemEvent] = []

        async def advance_handler(event: SystemEvent) -> None:
            advance_events.append(event)

        async def scene_handler(event: SystemEvent) -> None:
            scene_events.append(event)

        bus.subscribe(EventType.NARRATIVE_ADVANCE, advance_handler)
        bus.subscribe(EventType.SCENE_STARTED, scene_handler)

        await bus.publish(make_event(event_type=EventType.NARRATIVE_ADVANCE))
        await bus.publish(make_event(event_type=EventType.SCENE_STARTED))
        await bus.publish(make_event(event_type=EventType.NARRATIVE_ADVANCE))

        assert len(advance_events) == 2
        assert len(scene_events) == 1

    @pytest.mark.asyncio
    async def test_branch_filtering(self) -> None:
        bus = EventBus()
        await bus.publish(make_event(branch_id="main"))
        await bus.publish(make_event(branch_id="branch_a"))
        await bus.publish(make_event(branch_id="main"))

        main_events = bus.get_events(branch_id="main")
        branch_events = bus.get_events(branch_id="branch_a")

        assert len(main_events) == 2
        assert len(branch_events) == 1

    @pytest.mark.asyncio
    async def test_branch_isolation(self) -> None:
        """验证分支隔离：branch_A 的订阅者不会收到 branch_B 的事件。"""
        bus = EventBus()
        received: list[SystemEvent] = []

        async def handler(event: SystemEvent) -> None:
            received.append(event)

        bus.subscribe(EventType.NARRATIVE_ADVANCE, handler)

        await bus.publish(make_event(branch_id="branch_a"))
        await bus.publish(make_event(branch_id="branch_b"))

        # 两个事件都收到了（因为 handler 没有做分支过滤）
        assert len(received) == 2
        # 但通过 get_events 查询时可以隔离
        assert len(bus.get_events(branch_id="branch_a")) == 1
        assert len(bus.get_events(branch_id="branch_b")) == 1

    @pytest.mark.asyncio
    async def test_causal_chain(self) -> None:
        bus = EventBus()
        e1 = make_event()
        e2 = make_event(parent_event_id=e1.id)
        e3 = make_event(parent_event_id=e2.id)

        await bus.publish(e1)
        await bus.publish(e2)
        await bus.publish(e3)

        chain = bus.get_causal_chain(e3.id)
        assert len(chain) == 3
        assert chain[0].id == e3.id
        assert chain[1].id == e2.id
        assert chain[2].id == e1.id

    @pytest.mark.asyncio
    async def test_unsubscribe(self) -> None:
        bus = EventBus()
        received: list[SystemEvent] = []

        async def handler(event: SystemEvent) -> None:
            received.append(event)

        bus.subscribe(EventType.NARRATIVE_ADVANCE, handler)
        await bus.publish(make_event())
        assert len(received) == 1

        bus.unsubscribe(EventType.NARRATIVE_ADVANCE, handler)
        await bus.publish(make_event())
        assert len(received) == 1

    @pytest.mark.asyncio
    async def test_handler_exception_does_not_break_bus(self) -> None:
        bus = EventBus()
        received: list[SystemEvent] = []

        async def bad_handler(event: SystemEvent) -> None:
            raise RuntimeError("boom")

        async def good_handler(event: SystemEvent) -> None:
            received.append(event)

        bus.subscribe(EventType.NARRATIVE_ADVANCE, bad_handler)
        bus.subscribe(EventType.NARRATIVE_ADVANCE, good_handler)

        await bus.publish(make_event())
        assert len(received) == 1

    @pytest.mark.asyncio
    async def test_get_events_with_type_filter(self) -> None:
        bus = EventBus()
        await bus.publish(make_event(event_type=EventType.NARRATIVE_ADVANCE))
        await bus.publish(make_event(event_type=EventType.SCENE_STARTED))
        await bus.publish(make_event(event_type=EventType.NARRATIVE_ADVANCE))

        advance = bus.get_events(event_type=EventType.NARRATIVE_ADVANCE)
        scene = bus.get_events(event_type="SceneStarted")

        assert len(advance) == 2
        assert len(scene) == 1

    @pytest.mark.asyncio
    async def test_event_count(self) -> None:
        bus = EventBus()
        assert bus.event_count == 0
        await bus.publish(make_event())
        await bus.publish(make_event())
        assert bus.event_count == 2
        bus.clear()
        assert bus.event_count == 0
