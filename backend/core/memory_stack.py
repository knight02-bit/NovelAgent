"""L0-L3 记忆栈：与知识图谱集成的实体升降级管理。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.core.knowledge_graph import Entity, EntityType, KnowledgeGraph


@dataclass
class TierConfig:
    """层级配置。"""
    max_tokens: int         # 该层的最大 token 预算
    auto_promote: bool      # 是否自动升级（L2 -> L1）
    auto_demote: bool       # 是否自动降级（L1 -> L2）
    demote_threshold: int   # 连续 N 章未出现则降级


DEFAULT_TIER_CONFIG = {
    "L0": TierConfig(max_tokens=100, auto_promote=False, auto_demote=False, demote_threshold=0),
    "L1": TierConfig(max_tokens=800, auto_promote=True, auto_demote=True, demote_threshold=3),
    "L2": TierConfig(max_tokens=0, auto_promote=True, auto_demote=False, demote_threshold=0),  # 按需检索
    "L3": TierConfig(max_tokens=0, auto_promote=False, auto_demote=False, demote_threshold=0),  # 全量存储
}


class MemoryStack:
    """L0-L3 记忆栈，与 KnowledgeGraph 集成。

    层级含义：
    - L0: 世界观核心规则（始终加载，~100 tokens）
    - L1: 当前章节活跃实体（始终加载，~800 tokens）
    - L2: 非活跃实体摘要（按需检索）
    - L3: 全量 KG（语义搜索）

    升降级策略：
    - 角色连续 N 章未出现 → L1 -> L2
    - 角色再次出现 → L2 -> L1
    - 卷结束后 → L2/L3 归档
    """

    def __init__(self, kg: KnowledgeGraph, config: dict[str, TierConfig] | None = None):
        self._kg = kg
        self._config = config or DEFAULT_TIER_CONFIG
        self._l0_world: str = ""
        self._l1_chapter: str = ""
        self._chapter_counter: dict[str, int] = {}  # entity_id -> 连续未出现章节数

    # ── L0/L1 管理 ──────────────────────────────────────────

    def set_l0_world(self, text: str) -> None:
        self._l0_world = text

    def set_l1_chapter(self, text: str) -> None:
        self._l1_chapter = text

    def wake_up(self) -> tuple[str, str]:
        """唤醒：返回 (L0, L1) 内容。"""
        return self._l0_world, self._l1_chapter

    # ── 实体升降级 ──────────────────────────────────────────

    def promote(self, entity_id: str) -> bool:
        """升级实体：L2 -> L1。"""
        entity = self._kg.get_entity(entity_id)
        if entity is None:
            return False
        if entity.tier == "L2":
            entity.tier = "L1"
            self._chapter_counter[entity_id] = 0
            return True
        return False

    def demote(self, entity_id: str) -> bool:
        """降级实体：L1 -> L2。"""
        entity = self._kg.get_entity(entity_id)
        if entity is None:
            return False
        if entity.tier == "L1":
            entity.tier = "L2"
            return True
        return False

    def mark_active(self, entity_id: str) -> None:
        """标记实体在本章出现（重置未出现计数，必要时升级）。"""
        entity = self._kg.get_entity(entity_id)
        if entity is None:
            return
        self._chapter_counter[entity_id] = 0
        # 如果实体在 L2，自动升级到 L1
        if entity.tier == "L2" and self._config.get("L2", DEFAULT_TIER_CONFIG["L2"]).auto_promote:
            entity.tier = "L1"

    def chapter_end(self) -> dict[str, str]:
        """章节结束时的自动升降级处理。

        Returns:
            变更日志 {entity_id: "promoted" | "demoted"}
        """
        changes: dict[str, str] = {}
        l1_config = self._config.get("L1", DEFAULT_TIER_CONFIG["L1"])

        for entity in self._kg.get_by_tier("L1"):
            eid = entity.id
            counter = self._chapter_counter.get(eid, 0) + 1
            self._chapter_counter[eid] = counter

            # 连续 N 章未出现 → 降级
            if l1_config.auto_demote and counter >= l1_config.demote_threshold:
                entity.tier = "L2"
                changes[eid] = "demoted"

        return changes

    # ── 查询 ──────────────────────────────────────────

    def query_relevant(self, text: str, limit: int = 5) -> list[Entity]:
        """查询与文本相关的实体（优先 L1，补充 L2）。"""
        l1_results = [e for e in self._kg.search(text, limit=limit * 2) if e.tier == "L1"]
        l2_results = [e for e in self._kg.search(text, limit=limit * 2) if e.tier == "L2"]

        # L1 优先
        combined = l1_results[:limit]
        if len(combined) < limit:
            combined.extend(l2_results[:limit - len(combined)])
        return combined

    def get_l1_entities(self) -> list[Entity]:
        """获取所有 L1 层实体。"""
        return self._kg.get_by_tier("L1")

    def get_l2_entities(self) -> list[Entity]:
        """获取所有 L2 层实体。"""
        return self._kg.get_by_tier("L2")

    def format_context(self, entities: list[Entity]) -> str:
        """将实体列表格式化为 prompt 上下文。"""
        if not entities:
            return ""
        lines: list[str] = []
        for e in entities:
            props = ", ".join(f"{k}={v}" for k, v in e.properties.items() if v)
            lines.append(f"- [{e.type.value}] {e.name}" + (f" ({props})" if props else ""))
        return "\n".join(lines)

    # ── 统计 ──────────────────────────────────────────

    def tier_stats(self) -> dict[str, int]:
        """各层级实体数。"""
        return {
            "L0_world": 1 if self._l0_world else 0,
            "L1_active": len(self._kg.get_by_tier("L1")),
            "L2_inactive": len(self._kg.get_by_tier("L2")),
            "L3_archived": len(self._kg.get_by_tier("L3")),
        }
