"""L0-L3 记忆栈单元测试。"""

import pytest

from backend.core.knowledge_graph import KnowledgeGraph, EntityType
from backend.core.memory_stack import MemoryStack, TierConfig


class TestMemoryStack:
    def test_wake_up(self) -> None:
        kg = KnowledgeGraph()
        mem = MemoryStack(kg)
        mem.set_l0_world("世界观")
        mem.set_l1_chapter("章节")
        l0, l1 = mem.wake_up()
        assert l0 == "世界观"
        assert l1 == "章节"

    def test_promote_and_demote(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        mem = MemoryStack(kg)
        # 初始 L1
        assert kg.get_entity("a").tier == "L1"
        # 降级
        mem.demote("a")
        assert kg.get_entity("a").tier == "L2"
        # 升级
        mem.promote("a")
        assert kg.get_entity("a").tier == "L1"

    def test_mark_active_promotes_l2(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        mem = MemoryStack(kg)
        mem.demote("a")
        assert kg.get_entity("a").tier == "L2"
        mem.mark_active("a")
        assert kg.get_entity("a").tier == "L1"

    def test_chapter_end_demotes_inactive(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        kg.create_entity("B", EntityType.CHARACTER, entity_id="b")
        # 自定义配置：连续 2 章未出现就降级
        config = {"L1": TierConfig(max_tokens=800, auto_promote=True, auto_demote=True, demote_threshold=2)}
        mem = MemoryStack(kg, config=config)

        # A 每章出现，B 不出现
        mem.mark_active("a")
        changes = mem.chapter_end()
        assert not changes  # 1 章，还没到阈值

        mem.mark_active("a")
        changes = mem.chapter_end()
        assert "b" in changes  # 2 章，触发降级
        assert kg.get_entity("b").tier == "L2"

    def test_query_relevant(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("张三", EntityType.CHARACTER, entity_id="z3")
        kg.create_entity("青云门", EntityType.LOCATION, entity_id="qym")
        mem = MemoryStack(kg)
        results = mem.query_relevant("张三在青云门")
        assert len(results) >= 1

    def test_tier_stats(self) -> None:
        kg = KnowledgeGraph()
        kg.create_entity("A", EntityType.CHARACTER, entity_id="a")
        mem = MemoryStack(kg)
        stats = mem.tier_stats()
        assert stats["L1_active"] == 1
        assert stats["L2_inactive"] == 0

    def test_format_context(self) -> None:
        kg = KnowledgeGraph()
        e = kg.create_entity("张三", EntityType.CHARACTER, {"age": 16}, entity_id="z3")
        mem = MemoryStack(kg)
        ctx = mem.format_context([e])
        assert "张三" in ctx
        assert "character" in ctx
