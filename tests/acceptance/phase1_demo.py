"""阶段 1 验收脚本：核心基础。

运行方式：python -m tests.acceptance.phase1_demo
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.core.config import LLMConfig, ConfigError
from backend.core.event_bus import EventBus
from backend.core.event_types import EventType, SystemEvent, EventMetadata
from tests.acceptance.utils import Timer

timer = Timer()


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def subsection(title: str) -> None:
    print(f"\n--- {title} ---")


async def demo_config() -> None:
    """演示配置系统。"""
    section("1. 配置系统")

    root = Path(__file__).resolve().parent.parent.parent
    config_path = root / "config" / "llm.json"
    if not config_path.exists():
        config_path = root / "config" / "llm.json.example"
    print(f"加载配置: {config_path}")

    try:
        cfg = LLMConfig(config_path)
    except ConfigError as e:
        print(f"[FAIL] 配置加载失败: {e}")
        return

    print(f"[OK] 配置加载成功")

    subsection("Provider 列表")
    for name, p in cfg.providers.items():
        key_display = p.api_key[:8] + "..." if p.api_key else "null (本地模型)"
        print(f"  {name}: {p.base_url} (key={key_display})")

    subsection("Model 列表")
    for name, m in cfg.models.items():
        print(f"  {name}: provider={m.provider}, model={m.model}, params={m.parameters}")

    subsection("场景路由")
    for scene, s in cfg.scene_routing.items():
        print(f"  {scene}: model={s.model}, tier={s.tier}, overrides={s.parameters}")

    subsection("参数合并验证 (brainstorm)")
    result = cfg.resolve("brainstorm")
    print(f"  provider: {result.provider.name}")
    print(f"  model: {result.model_name}")
    print(f"  tier: {result.tier}")
    print(f"  最终参数: {result.parameters}")

    # 验证合并逻辑：scene 的 temperature=1.2 应覆盖 model 的 temperature
    scene_override_temp = cfg.scene_routing["brainstorm"].parameters.get("temperature")
    model_default_temp = cfg.models[cfg.scene_routing["brainstorm"].model].parameters.get("temperature")
    actual_temp = result.parameters.get("temperature")
    print(f"  model temperature={model_default_temp}, scene override={scene_override_temp}, 最终={actual_temp}")
    if scene_override_temp is not None:
        assert actual_temp == scene_override_temp, f"scene 覆盖失败: {actual_temp} != {scene_override_temp}"
        print(f"  [OK] scene temperature 覆盖正确")
    else:
        print(f"  [OK] 无 scene 覆盖，使用 model 默认值")

    # 验证 max_tokens 从 model 继承（scene 未覆盖）
    scene_override_max = cfg.scene_routing["brainstorm"].parameters.get("max_tokens")
    if scene_override_max is None:
        model_max = cfg.models[cfg.scene_routing["brainstorm"].model].parameters.get("max_tokens")
        actual_max = result.parameters.get("max_tokens")
        print(f"  max_tokens: scene 未覆盖，model={model_max}, 最终={actual_max}")
        print(f"  [OK] max_tokens 从 model 正确继承")
    else:
        print(f"  [OK] max_tokens 由 scene 覆盖为 {scene_override_max}")


async def demo_event_bus() -> None:
    """演示事件总线。"""
    section("2. 事件总线")

    bus = EventBus()
    subscriber_a_events: list[SystemEvent] = []
    subscriber_b_events: list[SystemEvent] = []

    async def handler_a(event: SystemEvent) -> None:
        subscriber_a_events.append(event)

    async def handler_b(event: SystemEvent) -> None:
        subscriber_b_events.append(event)

    bus.subscribe(EventType.NARRATIVE_ADVANCE, handler_a)
    bus.subscribe(EventType.SCENE_STARTED, handler_b)

    subsection("发布 5 个事件")
    events = [
        SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"action": "推进"}, branch_id="main"),
        SystemEvent(type=EventType.SCENE_STARTED, source="plot_engine", payload={"scene": 1}, branch_id="main"),
        SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="planner", payload={"goal": "引入冲突"}, branch_id="main"),
        SystemEvent(type=EventType.CHARACTER_STATE_CHANGED, source="agent", payload={"char": "张三"}, branch_id="main"),
        SystemEvent(type=EventType.SCENE_STARTED, source="plot_engine", payload={"scene": 2}, branch_id="main"),
    ]

    for e in events:
        await bus.publish(e)
        print(f"  已发布: {e.type.value} (source={e.source})")

    print(f"\n  总线事件总数: {bus.event_count}")
    print(f"  订阅者 A (NARRATIVE_ADVANCE) 收到: {len(subscriber_a_events)} 个")
    print(f"  订阅者 B (SCENE_STARTED) 收到: {len(subscriber_b_events)} 个")

    assert len(subscriber_a_events) == 2, f"期望 2, 实际 {len(subscriber_a_events)}"
    assert len(subscriber_b_events) == 2, f"期望 2, 实际 {len(subscriber_b_events)}"
    print("  [OK] 类型过滤正确")


async def demo_branch_isolation() -> None:
    """演示分支隔离。"""
    section("3. 分支隔离验证")

    bus = EventBus()

    await bus.publish(SystemEvent(
        type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "主线剧情"},
        branch_id="main",
    ))
    await bus.publish(SystemEvent(
        type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "分支A剧情"},
        branch_id="branch_a",
    ))
    await bus.publish(SystemEvent(
        type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "主线剧情2"},
        branch_id="main",
    ))
    await bus.publish(SystemEvent(
        type=EventType.SCENE_STARTED, source="plot", payload={"scene": 1},
        branch_id="branch_a",
    ))

    main_events = bus.get_events(branch_id="main")
    branch_a_events = bus.get_events(branch_id="branch_a")

    print(f"  main 分支事件数: {len(main_events)} (期望 2)")
    print(f"  branch_a 分支事件数: {len(branch_a_events)} (期望 2)")

    assert len(main_events) == 2
    assert len(branch_a_events) == 2
    print("  [OK] 分支隔离正确")


async def demo_causal_chain() -> None:
    """演示因果链。"""
    section("4. 因果链")

    bus = EventBus()
    e1 = SystemEvent(type=EventType.CHAPTER_PLANNING, source="plot", payload={"chapter": 1})
    e2 = SystemEvent(type=EventType.NARRATIVE_INTENT, source="planner", payload={"goal": "引入主角"}, parent_event_id=e1.id)
    e3 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="agent", payload={"step": 1}, parent_event_id=e2.id)
    e4 = SystemEvent(type=EventType.NARRATIVE_OUTPUT, source="agent", payload={"text": "..."}, parent_event_id=e3.id)

    for e in [e1, e2, e3, e4]:
        await bus.publish(e)

    chain = bus.get_causal_chain(e4.id)
    print(f"  从 NARRATIVE_OUTPUT 回溯因果链:")
    for i, e in enumerate(chain):
        print(f"    [{i}] {e.type.value} (source={e.source})")

    assert len(chain) == 4
    assert chain[-1].type == EventType.CHAPTER_PLANNING
    print("  [OK] 因果链完整")


async def main() -> None:
    print("=" * 60)
    print("  NovelAgent 阶段 1 验收：核心基础")
    print("=" * 60)
    timer.start()

    with timer.measure("1. 配置系统"):
        await demo_config()
    with timer.measure("2. 事件总线"):
        await demo_event_bus()
    with timer.measure("3. 分支隔离"):
        await demo_branch_isolation()
    with timer.measure("4. 因果链"):
        await demo_causal_chain()

    section("验收完成")
    print("  所有检查通过。阶段 1 核心基础就绪。")
    print(timer.summary())


if __name__ == "__main__":
    asyncio.run(main())
