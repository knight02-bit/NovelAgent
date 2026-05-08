"""事件存储 DAG：事件链式存储、分支管理、快照机制。"""

from __future__ import annotations

import json
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from backend.core.event_types import EventType, SystemEvent


@dataclass
class EventNode:
    """DAG 中的事件节点。"""
    event_id: uuid.UUID
    event: SystemEvent
    branch_id: str
    parent_id: uuid.UUID | None = None
    children: list[uuid.UUID] = field(default_factory=list)
    branch_point: uuid.UUID | None = None  # 如果是分支起点，指向被分叉的事件
    timestamp: datetime = field(default_factory=datetime.now)


@dataclass
class BranchSnapshot:
    """分支快照。"""
    branch_id: str
    snapshot_at_event: uuid.UUID
    kg_dump: dict[str, Any] = field(default_factory=dict)
    world_version: str = "v1"
    created_at: datetime = field(default_factory=datetime.now)


class EventStore:
    """事件存储 DAG。

    支持：
    - 事件链式存储（parent_id 形成链）
    - 分支创建/切换/查询
    - 快照机制（定期快照 + 增量重放）
    - 按分支/类型/时间过滤事件
    """

    def __init__(self) -> None:
        self._nodes: dict[uuid.UUID, EventNode] = {}
        self._branches: dict[str, list[uuid.UUID]] = {"main": []}
        self._branch_parent: dict[str, str] = {}  # branch_id -> parent_branch_id
        self._snapshots: dict[str, list[BranchSnapshot]] = {}

    # ── 事件存储 ──────────────────────────────────────────

    def append(self, event: SystemEvent) -> EventNode:
        """追加事件到存储。"""
        node = EventNode(
            event_id=event.id,
            event=event,
            branch_id=event.branch_id,
            parent_id=event.parent_event_id,
        )
        self._nodes[event.id] = node

        # 建立 parent -> child 关系
        if event.parent_event_id and event.parent_event_id in self._nodes:
            parent = self._nodes[event.parent_event_id]
            parent.children.append(event.id)

        # 追加到分支
        if event.branch_id not in self._branches:
            self._branches[event.branch_id] = []
        self._branches[event.branch_id].append(event.id)

        return node

    def get_node(self, event_id: uuid.UUID) -> EventNode | None:
        return self._nodes.get(event_id)

    def get_event(self, event_id: uuid.UUID) -> SystemEvent | None:
        node = self._nodes.get(event_id)
        return node.event if node else None

    # ── 分支管理 ──────────────────────────────────────────

    def create_branch(self, branch_id: str, from_event_id: uuid.UUID | None = None) -> str:
        """从指定事件创建新分支。

        Args:
            branch_id: 新分支名称
            from_event_id: 分叉起点事件 ID，None 则从分支最新事件分叉

        Returns:
            新分支 ID
        """
        if branch_id in self._branches:
            raise ValueError(f"分支 '{branch_id}' 已存在")

        source_branch: str | None = None
        branch_point = from_event_id

        if from_event_id:
            node = self._nodes.get(from_event_id)
            if node is None:
                raise ValueError(f"事件 {from_event_id} 不存在")
            source_branch = node.branch_id
            node.branch_point = from_event_id
        else:
            # 从当前活跃分支的最新事件分叉
            source_branch = "main"

        self._branches[branch_id] = []
        self._branch_parent[branch_id] = source_branch or "main"

        return branch_id

    def list_branches(self) -> list[str]:
        return list(self._branches.keys())

    def get_branch_parent(self, branch_id: str) -> str | None:
        return self._branch_parent.get(branch_id)

    def get_branch_events(self, branch_id: str) -> list[SystemEvent]:
        """获取分支的所有事件（按时间顺序）。"""
        event_ids = self._branches.get(branch_id, [])
        return [self._nodes[eid].event for eid in event_ids if eid in self._nodes]

    def get_branch_event_ids(self, branch_id: str) -> list[uuid.UUID]:
        return list(self._branches.get(branch_id, []))

    def get_latest_event(self, branch_id: str) -> SystemEvent | None:
        """获取分支的最新事件。"""
        ids = self._branches.get(branch_id, [])
        if not ids:
            return None
        node = self._nodes.get(ids[-1])
        return node.event if node else None

    # ── 因果链 ──────────────────────────────────────────

    def get_causal_chain(self, event_id: uuid.UUID) -> list[SystemEvent]:
        """获取事件的因果链（从当前事件回溯到根因）。"""
        chain: list[SystemEvent] = []
        current_id: uuid.UUID | None = event_id
        while current_id:
            node = self._nodes.get(current_id)
            if node is None:
                break
            chain.append(node.event)
            current_id = node.parent_id
        return chain

    # ── 过滤查询 ──────────────────────────────────────────

    def query(
        self,
        branch_id: str | None = None,
        event_type: EventType | None = None,
        source: str | None = None,
        limit: int | None = None,
    ) -> list[SystemEvent]:
        """多条件过滤查询事件。"""
        result: list[SystemEvent] = []

        if branch_id:
            event_ids = self._branches.get(branch_id, [])
            nodes = [self._nodes[eid] for eid in event_ids if eid in self._nodes]
        else:
            nodes = list(self._nodes.values())

        for node in nodes:
            e = node.event
            if event_type and e.type != event_type:
                continue
            if source and e.source != source:
                continue
            result.append(e)

        if limit:
            result = result[-limit:]

        return result

    # ── 快照 ──────────────────────────────────────────

    def create_snapshot(self, branch_id: str, kg_dump: dict[str, Any], world_version: str = "v1") -> BranchSnapshot:
        """为分支创建快照。"""
        latest = self.get_latest_event(branch_id)
        snapshot = BranchSnapshot(
            branch_id=branch_id,
            snapshot_at_event=latest.id if latest else uuid.UUID(int=0),
            kg_dump=kg_dump,
            world_version=world_version,
        )
        if branch_id not in self._snapshots:
            self._snapshots[branch_id] = []
        self._snapshots[branch_id].append(snapshot)
        return snapshot

    def get_latest_snapshot(self, branch_id: str) -> BranchSnapshot | None:
        """获取分支的最新快照。"""
        snapshots = self._snapshots.get(branch_id, [])
        return snapshots[-1] if snapshots else None

    def get_events_since_snapshot(self, branch_id: str) -> list[SystemEvent]:
        """获取快照之后的增量事件。"""
        snapshot = self.get_latest_snapshot(branch_id)
        if snapshot is None:
            return self.get_branch_events(branch_id)

        all_events = self.get_branch_events(branch_id)
        found = False
        result: list[SystemEvent] = []
        for e in all_events:
            if e.id == snapshot.snapshot_at_event:
                found = True
                continue
            if found:
                result.append(e)
        return result

    # ── 统计 ──────────────────────────────────────────

    @property
    def event_count(self) -> int:
        return len(self._nodes)

    @property
    def branch_count(self) -> int:
        return len(self._branches)

    def branch_stats(self) -> dict[str, int]:
        """各分支事件数。"""
        return {bid: len(eids) for bid, eids in self._branches.items()}
