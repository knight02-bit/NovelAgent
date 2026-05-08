"""知识图谱：实体/关系 CRUD、时间窗口、类型系统。"""

from __future__ import annotations

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from enum import Enum
from typing import Any


class EntityType(str, Enum):
    CHARACTER = "character"
    LOCATION = "location"
    ITEM = "item"
    FACTION = "faction"
    EVENT_MARKER = "event_marker"
    CONCEPT = "concept"


class RelationType(str, Enum):
    # character -> character
    LOVES = "loves"
    HATES = "hates"
    FEARS = "fears"
    TRUSTS = "trusts"
    KNOWS = "knows"
    # character -> faction
    BELONGS_TO = "belongs_to"
    # character -> location
    LOCATED_AT = "located_at"
    # character -> item
    HOLDS = "holds"
    # location -> location
    PART_OF = "part_of"
    # faction -> location
    CONTROLS = "controls"
    # faction -> faction
    AT_WAR_WITH = "at_war_with"
    ALLIED_WITH = "allied_with"
    # item -> character
    CREATED_BY = "created_by"
    # event_marker -> character
    INVOLVED = "involved"


@dataclass
class Entity:
    """KG 实体。"""
    id: str
    type: EntityType
    name: str
    properties: dict[str, Any] = field(default_factory=dict)
    tier: str = "L1"               # L0/L1/L2/L3
    created_at: datetime = field(default_factory=datetime.now)
    updated_at: datetime = field(default_factory=datetime.now)

    def update(self, **kwargs: Any) -> None:
        """更新实体属性。"""
        for k, v in kwargs.items():
            if k == "properties":
                self.properties.update(v)
            elif hasattr(self, k):
                setattr(self, k, v)
        self.updated_at = datetime.now()


@dataclass
class Relation:
    """KG 关系，带时间窗口。"""
    id: str
    source_id: str
    target_id: str
    relation_type: RelationType
    properties: dict[str, Any] = field(default_factory=dict)
    valid_from: datetime = field(default_factory=datetime.now)
    valid_to: datetime | None = None

    @property
    def is_active(self) -> bool:
        now = datetime.now()
        if self.valid_to and now > self.valid_to:
            return False
        return now >= self.valid_from

    def deactivate(self) -> None:
        """结束关系（设置 valid_to 为当前时间）。"""
        self.valid_to = datetime.now()


class KnowledgeGraph:
    """知识图谱管理器。

    支持：
    - 实体 CRUD（角色、地点、物品、组织、事件标记、概念）
    - 关系 CRUD（带时间窗口）
    - 按类型/名称/属性查询
    - 分支隔离（每个分支独立的 KG 视图）
    """

    def __init__(self) -> None:
        self._entities: dict[str, Entity] = {}
        self._relations: dict[str, Relation] = {}
        self._branch_snapshots: dict[str, dict[str, Any]] = {}

    # ── 实体 CRUD ──────────────────────────────────────────

    def add_entity(self, entity: Entity) -> Entity:
        """添加实体。"""
        if entity.id in self._entities:
            raise ValueError(f"实体 '{entity.id}' 已存在")
        self._entities[entity.id] = entity
        return entity

    def create_entity(
        self,
        name: str,
        entity_type: EntityType,
        properties: dict[str, Any] | None = None,
        entity_id: str | None = None,
    ) -> Entity:
        """创建并添加实体。"""
        entity = Entity(
            id=entity_id or str(uuid.uuid4())[:8],
            type=entity_type,
            name=name,
            properties=properties or {},
        )
        return self.add_entity(entity)

    def get_entity(self, entity_id: str) -> Entity | None:
        return self._entities.get(entity_id)

    def update_entity(self, entity_id: str, **kwargs: Any) -> Entity | None:
        """更新实体属性。"""
        entity = self._entities.get(entity_id)
        if entity is None:
            return None
        entity.update(**kwargs)
        return entity

    def remove_entity(self, entity_id: str) -> bool:
        """删除实体及其所有关系。"""
        if entity_id not in self._entities:
            return False
        del self._entities[entity_id]
        # 删除相关关系
        to_remove = [
            rid for rid, r in self._relations.items()
            if r.source_id == entity_id or r.target_id == entity_id
        ]
        for rid in to_remove:
            del self._relations[rid]
        return True

    # ── 关系 CRUD ──────────────────────────────────────────

    def add_relation(self, relation: Relation) -> Relation:
        """添加关系。"""
        if relation.source_id not in self._entities:
            raise ValueError(f"源实体 '{relation.source_id}' 不存在")
        if relation.target_id not in self._entities:
            raise ValueError(f"目标实体 '{relation.target_id}' 不存在")
        self._relations[relation.id] = relation
        return relation

    def create_relation(
        self,
        source_id: str,
        target_id: str,
        relation_type: RelationType,
        properties: dict[str, Any] | None = None,
        relation_id: str | None = None,
    ) -> Relation:
        """创建并添加关系。"""
        relation = Relation(
            id=relation_id or str(uuid.uuid4())[:8],
            source_id=source_id,
            target_id=target_id,
            relation_type=relation_type,
            properties=properties or {},
        )
        return self.add_relation(relation)

    def get_relation(self, relation_id: str) -> Relation | None:
        return self._relations.get(relation_id)

    def deactivate_relation(self, relation_id: str) -> bool:
        """结束关系。"""
        rel = self._relations.get(relation_id)
        if rel is None:
            return False
        rel.deactivate()
        return True

    def remove_relation(self, relation_id: str) -> bool:
        if relation_id not in self._relations:
            return False
        del self._relations[relation_id]
        return True

    # ── 查询 ──────────────────────────────────────────

    def query_entities(
        self,
        entity_type: EntityType | None = None,
        name: str | None = None,
        tier: str | None = None,
        properties: dict[str, Any] | None = None,
    ) -> list[Entity]:
        """多条件查询实体。"""
        results: list[Entity] = []
        for e in self._entities.values():
            if entity_type and e.type != entity_type:
                continue
            if name and name.lower() not in e.name.lower():
                continue
            if tier and e.tier != tier:
                continue
            if properties:
                match = all(e.properties.get(k) == v for k, v in properties.items())
                if not match:
                    continue
            results.append(e)
        return results

    def get_entity_relations(
        self,
        entity_id: str,
        direction: str = "both",  # "outgoing" / "incoming" / "both"
        relation_type: RelationType | None = None,
        active_only: bool = True,
    ) -> list[Relation]:
        """获取实体的关系。"""
        results: list[Relation] = []
        for r in self._relations.values():
            if active_only and not r.is_active:
                continue
            if relation_type and r.relation_type != relation_type:
                continue
            if direction in ("outgoing", "both") and r.source_id == entity_id:
                results.append(r)
            elif direction in ("incoming", "both") and r.target_id == entity_id:
                results.append(r)
        return results

    def search(self, text: str, limit: int = 10) -> list[Entity]:
        """关键词搜索实体（名称 + 属性值）。双向匹配：查询包含名称，或名称包含查询。"""
        text_lower = text.lower()
        scored: list[tuple[float, Entity]] = []
        for e in self._entities.values():
            score = 0.0
            name_lower = e.name.lower()
            if name_lower in text_lower or text_lower in name_lower:
                score += 2.0
            for v in e.properties.values():
                if isinstance(v, str) and (text_lower in v.lower() or v.lower() in text_lower):
                    score += 1.0
            if score > 0:
                scored.append((score, e))
        scored.sort(key=lambda x: x[0], reverse=True)
        return [e for _, e in scored[:limit]]

    # ── 升降级 ──────────────────────────────────────────

    def set_tier(self, entity_id: str, tier: str) -> bool:
        """设置实体的记忆层级。"""
        entity = self._entities.get(entity_id)
        if entity is None:
            return False
        entity.tier = tier
        entity.updated_at = datetime.now()
        return True

    def get_by_tier(self, tier: str) -> list[Entity]:
        """获取指定层级的所有实体。"""
        return [e for e in self._entities.values() if e.tier == tier]

    # ── 序列化 ──────────────────────────────────────────

    def dump(self) -> dict[str, Any]:
        """导出为可序列化字典。"""
        return {
            "entities": {
                eid: {
                    "id": e.id, "type": e.type.value, "name": e.name,
                    "properties": e.properties, "tier": e.tier,
                }
                for eid, e in self._entities.items()
            },
            "relations": {
                rid: {
                    "id": r.id, "source_id": r.source_id, "target_id": r.target_id,
                    "relation_type": r.relation_type.value, "properties": r.properties,
                    "valid_from": r.valid_from.isoformat(),
                    "valid_to": r.valid_to.isoformat() if r.valid_to else None,
                }
                for rid, r in self._relations.items()
            },
        }

    @classmethod
    def load(cls, data: dict[str, Any]) -> KnowledgeGraph:
        """从字典恢复。"""
        kg = cls()
        for eid, edata in data.get("entities", {}).items():
            entity = Entity(
                id=edata["id"],
                type=EntityType(edata["type"]),
                name=edata["name"],
                properties=edata.get("properties", {}),
                tier=edata.get("tier", "L1"),
            )
            kg._entities[eid] = entity
        for rid, rdata in data.get("relations", {}).items():
            relation = Relation(
                id=rdata["id"],
                source_id=rdata["source_id"],
                target_id=rdata["target_id"],
                relation_type=RelationType(rdata["relation_type"]),
                properties=rdata.get("properties", {}),
                valid_from=datetime.fromisoformat(rdata["valid_from"]),
                valid_to=datetime.fromisoformat(rdata["valid_to"]) if rdata.get("valid_to") else None,
            )
            kg._relations[rid] = relation
        return kg

    # ── 统计 ──────────────────────────────────────────

    @property
    def entity_count(self) -> int:
        return len(self._entities)

    @property
    def relation_count(self) -> int:
        return len(self._relations)

    def stats(self) -> dict[str, int]:
        """按类型统计实体数。"""
        counts: dict[str, int] = {}
        for e in self._entities.values():
            counts[e.type.value] = counts.get(e.type.value, 0) + 1
        return counts
