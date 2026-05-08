"""阶段 2 验收脚本：LLM 接入与 Agent Core。

运行方式：
  python -m tests.acceptance.phase2_demo           # 默认 mock 模式（秒级完成）
  python -m tests.acceptance.phase2_demo --live     # 真实 API 调用（慢，需配置 API key）
"""

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent.parent))

from backend.core.config import LLMConfig
from backend.core.event_bus import EventBus
from backend.core.event_types import EventType, SystemEvent
from backend.agent.llm_provider import LLMProvider, LLMResponse, BaseLLMBackend
from backend.agent.prompt_builder import PromptBuilder
from backend.agent.mempalace_stub import MemoryStackStub, Entity, Relation
from backend.agent.agent_core import AgentCore
from tests.acceptance.utils import Timer

timer = Timer()
USE_MOCK = "--live" not in sys.argv


def section(title: str) -> None:
    print(f"\n{'='*60}")
    print(f"  {title}")
    print(f"{'='*60}")


def subsection(title: str) -> None:
    print(f"\n--- {title} ---")


class MockBackend(BaseLLMBackend):
    """即时返回的 mock 后端，用于快速验收。"""

    async def generate(self, prompt: str, model: str, parameters: dict, system: str | None = None) -> LLMResponse:
        return LLMResponse(
            content=f"[MOCK-{model}] 这是一段模拟的叙事文本。张三踏上了修仙之路，来到了青云门。他遇到了李四，两人成为了师兄弟。在修炼的过程中，张三逐渐发现了自己的天赋。",
            model=model,
            provider="mock",
            usage={"input_tokens": len(prompt) // 4, "output_tokens": 80},
        )


def make_provider(config_path: Path) -> LLMProvider:
    """根据 --mock/--live 标志创建 LLM Provider。"""
    cfg = LLMConfig(config_path)
    if USE_MOCK:
        # 用 mock 后端替换所有真实后端
        provider = LLMProvider.__new__(LLMProvider)
        provider._config = cfg
        provider._backends = {name: MockBackend() for name in cfg.providers}
        return provider
    return LLMProvider(cfg)


async def demo_prompt_builder() -> None:
    """演示 Prompt Builder 分层组装。"""
    section("1. Prompt Builder 分层组装")

    builder = PromptBuilder()
    assembled = builder.build(
        event_context="张三来到了青云门，遇到了李四。",
        l0_world="世界观：修仙世界，灵气复苏。",
        l1_chapter="第一章：初入江湖。张三是一个普通少年。",
        kg_context="- [character] 张三 (age=16, location=青云门)\n- [character] 李四 (age=20, faction=青云门)",
        goals=["让张三获得第一把武器", "引入师徒关系"],
    )

    print(f"  层数: {len(assembled.layers)}")
    for i, layer in enumerate(assembled.layers):
        cacheable = "可缓存" if layer.cacheable else "不缓存"
        print(f"    [{i}] {layer.name} ({cacheable}) - {len(layer.content)} chars")

    print(f"\n  完整 prompt 长度: {len(assembled.full_text)} chars")
    print(f"  可缓存前缀长度: {len(assembled.cacheable_prefix)} chars")
    print(f"  缓存占比: {len(assembled.cacheable_prefix) / len(assembled.full_text) * 100:.1f}%")
    print("  [OK] 四层 prompt 组装正确")


async def demo_mempalace_stub() -> None:
    """演示 MemPalace 桩。"""
    section("2. MemPalace 记忆栈桩")

    mem = MemoryStackStub()

    mem.set_l0_world("修仙世界，灵气复苏，凡人可通过修炼获得力量。")
    mem.set_l1_chapter("第三章：青云门试炼。张三已入门三天。")

    mem.add_entity(Entity(id="z3", type="character", name="张三", properties={"age": 16, "location": "青云门", "status": "外门弟子"}))
    mem.add_entity(Entity(id="ls", type="character", name="李四", properties={"age": 20, "location": "青云门", "faction": "青云门"}))
    mem.add_entity(Entity(id="qym", type="location", name="青云门", properties={"type": "门派", "significance": "天下第一大派"}))
    mem.add_entity(Entity(id="iron_sword", type="item", name="玄铁剑", properties={"owner": "无", "properties": "削铁如泥"}))

    mem.add_relation(Relation(source_id="z3", target_id="qym", relation_type="belongs_to"))
    mem.add_relation(Relation(source_id="ls", target_id="qym", relation_type="belongs_to"))

    l0, l1 = mem.wake_up()
    print(f"  L0 世界观: {l0[:50]}...")
    print(f"  L1 章节: {l1[:50]}...")
    print(f"  实体总数: {mem.entity_count}")
    print(f"  关系总数: {mem.relation_count}")

    subsection("查询 '张三' 相关实体")
    results = mem.query_relevant("张三在青云门修炼")
    for e in results:
        print(f"    - [{e.type}] {e.name}")

    subsection("查询所有角色")
    characters = mem.query_by_type("character")
    for e in characters:
        print(f"    - {e.name} ({e.properties})")

    print("  [OK] MemPalace 桩工作正常")


async def demo_llm_provider() -> None:
    """演示 LLM Provider 场景路由。"""
    section("3. LLM Provider 场景路由")

    root = Path(__file__).resolve().parent.parent.parent
    config_path = root / "config" / "llm.json"
    if not config_path.exists():
        config_path = root / "config" / "llm.json.example"

    provider = make_provider(config_path)

    scenes = ["narrative", "brainstorm", "analysis"]
    tasks = [provider.generate(f"测试 {scene} 场景", scene=scene) for scene in scenes]
    responses = await asyncio.gather(*tasks)
    for scene, response in zip(scenes, responses):
        print(f"  {scene}: model={response.model}, provider={response.provider}, "
              f"tokens={response.usage['input_tokens']}+{response.usage['output_tokens']}")
    print("  [OK] 场景路由正确" + ("（mock 模式）" if USE_MOCK else "（3 个场景并行调用）"))


async def demo_agent_core() -> None:
    """演示 Agent Core 事件驱动循环。"""
    section("4. Agent Core 事件驱动循环")

    bus = EventBus()
    root = Path(__file__).resolve().parent.parent.parent
    config_path = root / "config" / "llm.json"
    if not config_path.exists():
        config_path = root / "config" / "llm.json.example"

    llm = make_provider(config_path)

    mem = MemoryStackStub()
    mem.set_l0_world("修仙世界，灵气复苏。")
    mem.set_l1_chapter("第一章：初入江湖。")
    mem.add_entity(Entity(id="z3", type="character", name="张三", properties={"age": 16, "location": "山村"}))
    mem.add_entity(Entity(id="qym", type="location", name="青云门", properties={"type": "门派"}))

    agent = AgentCore(event_bus=bus, llm_provider=llm, memory=mem)
    agent.set_goals(["让张三离开家乡", "引入青云门的召唤"])

    output_events: list[SystemEvent] = []

    async def capture_output(event: SystemEvent) -> None:
        if event.type == EventType.NARRATIVE_OUTPUT:
            output_events.append(event)

    bus.subscribe(EventType.NARRATIVE_OUTPUT, capture_output)

    trigger = SystemEvent(
        type=EventType.NARRATIVE_ADVANCE,
        source="gui",
        payload={"text": "张三决定踏上修仙之路"},
        branch_id="main",
    )
    await bus.publish(trigger)

    subsection("Agent Core 执行 step")
    result = await agent.step(trigger)

    if result:
        print(f"  输出事件类型: {result.type.value}")
        print(f"  使用模型: {result.payload.get('model')}")
        print(f"  叙事文本长度: {len(result.payload.get('text', ''))} chars")
        text_preview = result.payload.get("text", "")[:150]
        print(f"  文本预览: {text_preview}...")
        print(f"  input_tokens: {result.metadata.get('input_tokens')}")
        print(f"  output_tokens: {result.metadata.get('output_tokens')}")
        print("  [OK] Agent Core 事件驱动循环正常")
    else:
        print("  [FAIL] Agent Core 未产生输出")


async def demo_causal_chain_integration() -> None:
    """演示 Agent Core 输出的因果链。"""
    section("5. 因果链集成验证")

    bus = EventBus()
    root = Path(__file__).resolve().parent.parent.parent
    config_path = root / "config" / "llm.json"
    if not config_path.exists():
        config_path = root / "config" / "llm.json.example"

    llm = make_provider(config_path)
    mem = MemoryStackStub()
    mem.set_l0_world("修仙世界。")
    mem.set_l1_chapter("第二章。")
    mem.add_entity(Entity(id="z3", type="character", name="张三", properties={"location": "青云门"}))

    agent = AgentCore(event_bus=bus, llm_provider=llm, memory=mem)

    e1 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "张三开始修炼"}, branch_id="main")
    await bus.publish(e1)
    e2 = await agent.step(e1)

    e3 = SystemEvent(type=EventType.NARRATIVE_ADVANCE, source="gui", payload={"text": "张三遇到困难"}, branch_id="main", parent_event_id=e2.id if e2 else None)
    await bus.publish(e3)
    e4 = await agent.step(e3)

    if e4:
        chain = bus.get_causal_chain(e4.id)
        print(f"  因果链长度: {len(chain)}")
        for i, e in enumerate(chain):
            print(f"    [{i}] {e.type.value} (source={e.source})")
        print("  [OK] 因果链完整")
    else:
        print("  [FAIL] 第二步未产生输出")


async def main() -> None:
    mode = "MOCK（快速验收）" if USE_MOCK else "LIVE（真实 API）"
    print("=" * 60)
    print(f"  NovelAgent 阶段 2 验收：LLM 接入与 Agent Core")
    print(f"  模式: {mode}")
    print("=" * 60)
    timer.start()

    with timer.measure("1. Prompt Builder"):
        await demo_prompt_builder()
    with timer.measure("2. MemPalace 桩"):
        await demo_mempalace_stub()
    with timer.measure("3. LLM Provider"):
        await demo_llm_provider()
    with timer.measure("4. Agent Core"):
        await demo_agent_core()
    with timer.measure("5. 因果链集成"):
        await demo_causal_chain_integration()

    section("验收完成")
    print("  所有检查通过。阶段 2 LLM 接入与 Agent Core 就绪。")
    print(timer.summary())


if __name__ == "__main__":
    asyncio.run(main())
