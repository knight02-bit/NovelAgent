"""MemPalace 集成桩：模拟 L0-L3 记忆栈查询。

正式集成 MemPalace 后替换此文件。当前用于开发和测试。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class Entity:
    """KG 实体。"""
    id: str
    type: str          # character / location / item / faction / event_marker / concept
    name: str
    properties: dict[str, Any] = field(default_factory=dict)
    tier: str = "L1"   # L0 / L1 / L2 / L3


@dataclass
class Relation:
    """KG 关系。"""
    source_id: str
    target_id: str
    relation_type: str
    properties: dict[str, Any] = field(default_factory=dict)


class MemoryStackStub:
    """MemPalace L0-L3 记忆栈桩。

    提供与正式 MemPalace 相同的接口，内部用内存字典存储。
    """

    def __init__(self) -> None:
        self._entities: dict[str, Entity] = {}
        self._relations: list[Relation] = []
        self._l0_world: str = ""
        self._l1_chapter: str = ""

    def set_l0_world(self, text: str) -> None:
        """设置 L0 世界观核心规则。"""
        self._l0_world = text

    def set_l1_chapter(self, text: str) -> None:
        """设置 L1 当前章节信息。"""
        self._l1_chapter = text

    def wake_up(self) -> tuple[str, str]:
        """唤醒：返回 (L0, L1) 内容。"""
        return self._l0_world, self._l1_chapter

    def add_entity(self, entity: Entity) -> None:
        """添加实体到 KG。"""
        self._entities[entity.id] = entity

    def add_relation(self, relation: Relation) -> None:
        """添加关系到 KG。"""
        self._relations.append(relation)

    def get_entity(self, entity_id: str) -> Entity | None:
        """按 ID 查询实体。"""
        return self._entities.get(entity_id)

    def query_relevant(self, text: str, limit: int = 5) -> list[Entity]:
        """按关键词查询相关实体（简单字符串匹配，正式版用语义搜索）。"""
        text_lower = text.lower()
        results: list[tuple[float, Entity]] = []
        for entity in self._entities.values():
            score = 0.0
            if entity.name.lower() in text_lower:
                score += 1.0
            for prop_val in entity.properties.values():
                if isinstance(prop_val, str) and prop_val.lower() in text_lower:
                    score += 0.5
            if score > 0:
                results.append((score, entity))
        results.sort(key=lambda x: x[0], reverse=True)
        return [e for _, e in results[:limit]]

    def query_by_type(self, entity_type: str) -> list[Entity]:
        """按类型查询实体。"""
        return [e for e in self._entities.values() if e.type == entity_type]

    def get_relations(self, entity_id: str) -> list[Relation]:
        """获取实体的所有关系。"""
        return [r for r in self._relations if r.source_id == entity_id or r.target_id == entity_id]

    def format_context(self, entities: list[Entity]) -> str:
        """将实体列表格式化为 prompt 上下文文本。"""
        if not entities:
            return ""
        lines: list[str] = []
        for e in entities:
            props = ", ".join(f"{k}={v}" for k, v in e.properties.items() if v)
            lines.append(f"- [{e.type}] {e.name}" + (f" ({props})" if props else ""))
        return "\n".join(lines)

    @property
    def entity_count(self) -> int:
        return len(self._entities)

    @property
    def relation_count(self) -> int:
        return len(self._relations)
