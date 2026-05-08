"""事件存储 DAG 单元测试。"""

import uuid
import pytest

from backend.core.event_store import EventStore
from backend.core.event_types import EventType, SystemEvent


class TestEventStore:
    def test_append_and_get(self) -> None:
        store = EventStore()
        e = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main")
        store.append(e)
        assert store.event_count == 1
        assert store.get_event(e.id) is e

    def test_branch_events(self) -> None:
        store = EventStore()
        e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main")
        e2 = SystemEvent(type=EventType.SCENE_STARTED, source="plot", payload={}, branch_id="main")
        store.append(e1)
        store.append(e2)
        events = store.get_branch_events("main")
        assert len(events) == 2

    def test_create_branch(self) -> None:
        store = EventStore()
        e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main")
        store.append(e1)
        store.create_branch("alt", from_event_id=e1.id)
        assert "alt" in store.list_branches()
        assert store.get_branch_parent("alt") == "main"

    def test_causal_chain(self) -> None:
        store = EventStore()
        e1 = SystemEvent(type=EventType.CHAPTER_PLANNING, source="plot", payload={}, branch_id="main")
        e2 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main", parent_event_id=e1.id)
        e3 = SystemEvent(type=EventType.NARRATIVE_OUTPUT, source="agent", payload={}, branch_id="main", parent_event_id=e2.id)
        for e in [e1, e2, e3]:
            store.append(e)
        chain = store.get_causal_chain(e3.id)
        assert len(chain) == 3
        assert chain[0].type == EventType.NARRATIVE_OUTPUT
        assert chain[-1].type == EventType.CHAPTER_PLANNING

    def test_query_filters(self) -> None:
        store = EventStore()
        store.append(SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main"))
        store.append(SystemEvent(type=EventType.SCENE_STARTED, source="plot", payload={}, branch_id="main"))
        store.append(SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="alt"))
        assert len(store.query(branch_id="main")) == 2
        assert len(store.query(event_type=EventType.SCENE_STARTED)) == 1
        assert len(store.query(source="gui")) == 2

    def test_snapshot(self) -> None:
        store = EventStore()
        e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main")
        store.append(e1)
        store.create_snapshot("main", kg_dump={"test": True})
        snap = store.get_latest_snapshot("main")
        assert snap is not None
        assert snap.kg_dump == {"test": True}

    def test_events_since_snapshot(self) -> None:
        store = EventStore()
        e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={}, branch_id="main")
        store.append(e1)
        store.create_snapshot("main", kg_dump={})
        e2 = SystemEvent(type=EventType.SCENE_STARTED, source="plot", payload={}, branch_id="main", parent_event_id=e1.id)
        store.append(e2)
        incremental = store.get_events_since_snapshot("main")
        assert len(incremental) == 1
        assert incremental[0].type == EventType.SCENE_STARTED
