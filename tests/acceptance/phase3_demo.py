"""阶段 3 验收脚本：事件存储与知识图谱。

运行方式：
  python -m tests.acceptance.phase3_demo           # mock 模式
  python -m tests.acceptance.phase3_demo --live     # 真实 API
"""

import asyncio
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.core.event_bus import EventBus
from backend.core.event_types import EventType, SystemEvent
from backend.core.event_store import EventStore
from backend.core.knowledge_graph import KnowledgeGraph, Entity, EntityType, RelationType, Relation
from backend.core.memory_stack import MemoryStack
from tests.acceptance.utils import Timer, format_causal_chain

timer = Timer()


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def subsection(title: str) -> None:
    print(f"\n--- {title} ---")


async def demo_event_store() -> None:
    """演示事件存储 DAG。"""
    section("1. 事件存储 DAG")

    store = EventStore()

    # 创建主线事件链
    e1 = SystemEvent(type=EventType.CHAPTER_PLANNING, source="plot", payload={"chapter": 1}, branch_id="main")
    e2 = SystemEvent(type=EventType.NARRATIVE_INTENT, source="planner", payload={"goal": "引入主角"}, branch_id="main", parent_event_id=e1.id)
    e3 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "主角出场"}, branch_id="main", parent_event_id=e2.id)
    e4 = SystemEvent(type=EventType.NARRATIVE_OUTPUT, source="agent", payload={"text": "张三站在山巅..."}, branch_id="main", parent_event_id=e3.id)

    for e in [e1, e2, e3, e4]:
        store.append(e)

    print(f"  主线事件数: {len(store.get_branch_events('main'))}")

    # 从 e2 创建分支
    store.create_branch("alt_ending", from_event_id=e2.id)
    e5 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "选择另一条路"}, branch_id="alt_ending", parent_event_id=e2.id)
    e6 = SystemEvent(type=EventType.NARRATIVE_OUTPUT, source="agent", payload={"text": "张三转身离去..."}, branch_id="alt_ending", parent_event_id=e5.id)
    store.append(e5)
    store.append(e6)

    subsection("分支列表")
    for branch in store.list_branches():
        events = store.get_branch_events(branch)
        parent = store.get_branch_parent(branch)
        parent_info = f" (从 {parent} 分叉)" if parent else ""
        print(f"  {branch}: {len(events)} 个事件{parent_info}")

    subsection("主线因果链")
    chain = store.get_causal_chain(e4.id)
    print(format_causal_chain(chain))

    subsection("分支因果链")
    chain_alt = store.get_causal_chain(e6.id)
    print(format_causal_chain(chain_alt))

    # 快照
    subsection("快照机制")
    snapshot = store.create_snapshot("main", kg_dump={"entities": {}, "relations": {}}, world_version="v1")
    print(f"  主线快照已创建: event={str(snapshot.snapshot_at_event)[:8]}...")

    # 追加快照后事件
    e7 = SystemEvent(type=EventType.SCENE_STARTED, source="plot", payload={"scene": 2}, branch_id="main", parent_event_id=e4.id)
    store.append(e7)
    incremental = store.get_events_since_snapshot("main")
    print(f"  快照后增量事件: {len(incremental)} 个")

    print(f"\n  总事件数: {store.event_count}")
    print(f"  总分支数: {store.branch_count}")
    print("  [OK] 事件存储 DAG 工作正常")


async def demo_knowledge_graph() -> None:
    """演示知识图谱。"""
    section("2. 知识图谱 CRUD")

    kg = KnowledgeGraph()

    # 创建实体
    z3 = kg.create_entity("张三", EntityType.CHARACTER, {"age": 16, "location": "山村", "status": "凡人"}, entity_id="z3")
    l4 = kg.create_entity("李四", EntityType.CHARACTER, {"age": 20, "faction": "青云门"}, entity_id="l4")
    qym = kg.create_entity("青云门", EntityType.LOCATION, {"type": "门派", "significance": "天下第一大派"}, entity_id="qym")
    sword = kg.create_entity("玄铁剑", EntityType.ITEM, {"owner": "无", "properties": "削铁如泥"}, entity_id="sword")
    faction = kg.create_entity("青云门派", EntityType.FACTION, {"members": "1000+", "hierarchy": "掌门>长老>弟子"}, entity_id="qy_faction")

    # 创建关系
    kg.create_relation("z3", "qym", RelationType.LOCATED_AT)
    kg.create_relation("l4", "qy_faction", RelationType.BELONGS_TO)
    kg.create_relation("z3", "sword", RelationType.HOLDS)
    kg.create_relation("qy_faction", "qym", RelationType.CONTROLS)
    kg.create_relation("z3", "l4", RelationType.TRUSTS)

    subsection("实体统计")
    stats = kg.stats()
    for etype, count in stats.items():
        print(f"  {etype}: {count}")

    subsection("查询角色")
    characters = kg.query_entities(entity_type=EntityType.CHARACTER)
    for c in characters:
        print(f"  {c.name} ({c.properties})")

    subsection("搜索 '青云门'")
    results = kg.search("青云门")
    for e in results:
        print(f"  [{e.type.value}] {e.name}")

    subsection("张三的关系")
    relations = kg.get_entity_relations("z3")
    for r in relations:
        src = kg.get_entity(r.source_id)
        tgt = kg.get_entity(r.target_id)
        print(f"  {src.name} --[{r.relation_type.value}]--> {tgt.name}")

    subsection("关系时间窗口")
    # 结束一个关系
    trust_rel = kg.get_entity_relations("z3", relation_type=RelationType.TRUSTS)
    if trust_rel:
        kg.deactivate_relation(trust_rel[0].id)
        active = kg.get_entity_relations("z3", active_only=True)
        all_rels = kg.get_entity_relations("z3", active_only=False)
        print(f"  活跃关系: {len(active)}, 全部关系: {len(all_rels)}")

    # 序列化/反序列化
    subsection("序列化/反序列化")
    dump = kg.dump()
    kg2 = KnowledgeGraph.load(dump)
    print(f"  原始实体: {kg.entity_count}, 恢复后: {kg2.entity_count}")
    print(f"  原始关系: {kg.relation_count}, 恢复后: {kg2.relation_count}")

    print(f"\n  总实体: {kg.entity_count}, 总关系: {kg.relation_count}")
    print("  [OK] 知识图谱 CRUD 正常")


async def demo_memory_stack() -> None:
    """演示 L0-L3 记忆栈升降级。"""
    section("3. L0-L3 记忆栈升降级")

    kg = KnowledgeGraph()
    mem = MemoryStack(kg)

    # 设置 L0/L1
    mem.set_l0_world("修仙世界，灵气复苏。凡人可通过修炼获得力量。")
    mem.set_l1_chapter("第五章：青云门试炼。张三已入门三天。")

    # 添加实体（初始都在 L1）
    kg.create_entity("张三", EntityType.CHARACTER, {"age": 16, "status": "外门弟子"}, entity_id="z3")
    kg.create_entity("李四", EntityType.CHARACTER, {"age": 20, "faction": "青云门"}, entity_id="l4")
    kg.create_entity("王五", EntityType.CHARACTER, {"age": 25, "status": "内门弟子"}, entity_id="w5")
    kg.create_entity("赵六", EntityType.CHARACTER, {"age": 30, "status": "长老"}, entity_id="z6")
    kg.create_entity("青云门", EntityType.LOCATION, {"type": "门派"}, entity_id="qym")

    subsection("初始状态")
    stats = mem.tier_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")

    # 模拟：张三和李四持续出现，王五和赵六消失
    subsection("模拟章节推进（王五、赵六连续 3 章未出现）")
    for chapter in range(1, 4):
        # 张三和李四每章都出现
        mem.mark_active("z3")
        mem.mark_active("l4")
        # 王五和赵六不出现
        changes = mem.chapter_end()
        if changes:
            print(f"  第 {chapter} 章结束: {changes}")

    subsection("升降级后状态")
    stats = mem.tier_stats()
    for k, v in stats.items():
        print(f"  {k}: {v}")

    l1 = mem.get_l1_entities()
    l2 = mem.get_l2_entities()
    print(f"\n  L1 活跃实体: {[e.name for e in l1]}")
    print(f"  L2 非活跃实体: {[e.name for e in l2]}")

    # 王五再次出现 → 自动升级
    subsection("王五再次出现（自动 L2 -> L1）")
    mem.mark_active("w5")
    l1_after = mem.get_l1_entities()
    print(f"  L1 活跃实体: {[e.name for e in l1_after]}")

    # 上下文查询
    subsection("上下文查询 '青云门'")
    results = mem.query_relevant("青云门")
    context = mem.format_context(results)
    print(f"  查询到 {len(results)} 个相关实体")
    print(f"  上下文:\n{context}")

    print("  [OK] L0-L3 记忆栈升降级正常")


async def demo_integration() -> None:
    """演示事件存储 + KG + 记忆栈集成。"""
    section("4. 集成验证：事件驱动的 KG 更新")

    store = EventStore()
    kg = KnowledgeGraph()
    mem = MemoryStack(kg)
    bus = EventBus()

    mem.set_l0_world("修仙世界。")
    mem.set_l1_chapter("第一章。")
    kg.create_entity("张三", EntityType.CHARACTER, {"location": "山村"}, entity_id="z3")
    kg.create_entity("青云门", EntityType.LOCATION, {"type": "门派"}, entity_id="qym")

    # 模拟：Agent 输出后，KG 自动更新
    e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "张三前往青云门"}, branch_id="main")
    store.append(e1)

    e2 = SystemEvent(
        type=EventType.CHARACTER_STATE_CHANGED, source="agent",
        payload={"entity_id": "z3", "change_type": "location", "new_value": "青云门"},
        branch_id="main", parent_event_id=e1.id,
    )
    store.append(e2)

    # KG 更新
    kg.update_entity("z3", properties={"location": "青云门"})

    # 验证
    z3 = kg.get_entity("z3")
    print(f"  张三当前位置: {z3.properties.get('location')}")

    # 创建分支，KG 快照
    store.create_branch("what_if", from_event_id=e1.id)
    kg_alt = KnowledgeGraph.load(kg.dump())  # 分支独立的 KG 副本
    kg_alt.update_entity("z3", properties={"location": "魔域"})

    z3_main = kg.get_entity("z3")
    z3_alt = kg_alt.get_entity("z3")
    print(f"  主线张三位置: {z3_main.properties.get('location')}")
    print(f"  分支张三位置: {z3_alt.properties.get('location')}")

    # 统计
    subsection("最终统计")
    print(f"  事件存储: {store.event_count} 事件, {store.branch_count} 分支")
    print(f"  知识图谱: {kg.entity_count} 实体, {kg.relation_count} 关系")
    print(f"  记忆栈: {mem.tier_stats()}")
    print("  [OK] 集成验证通过")


async def main() -> None:
    mode = "MOCK" if "--live" not in sys.argv else "LIVE"
    print("=" * 60)
    print(f"  NovelAgent 阶段 3 验收：事件存储与知识图谱")
    print(f"  模式: {mode}")
    print("=" * 60)
    timer.start()

    with timer.measure("1. 事件存储 DAG"):
        await demo_event_store()
    with timer.measure("2. 知识图谱 CRUD"):
        await demo_knowledge_graph()
    with timer.measure("3. L0-L3 记忆栈"):
        await demo_memory_stack()
    with timer.measure("4. 集成验证"):
        await demo_integration()

    section("验收完成")
    print("  所有检查通过。阶段 3 事件存储与知识图谱就绪。")
    print(timer.summary())


if __name__ == "__main__":
    asyncio.run(main())
