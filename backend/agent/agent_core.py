"""Agent Core：事件驱动的 LLM 循环。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any

from backend.agent.llm_provider import LLMProvider, LLMResponse
from backend.agent.mempalace_stub import MemoryStackStub
from backend.agent.prompt_builder import PromptBuilder
from backend.core.event_bus import EventBus
from backend.core.event_types import EventType, SystemEvent


@dataclass
class AgentContext:
    """Agent 单步执行的上下文快照。"""
    l0_world: str = ""
    l1_chapter: str = ""
    kg_context: str = ""
    goals: list[str] = field(default_factory=list)
    event_text: str = ""


class AgentCore:
    """事件驱动的 Agent 核心。

    每次迭代：
    1. 监听 — 从事件总线获取输入事件
    2. 拼装上下文 — 从 MemPalace 获取 L0+L1 + KG 查询
    3. LLM 推理 — 调用模型，输出叙事文本
    4. 发出事件 — 将结果发布到总线
    """

    def __init__(
        self,
        event_bus: EventBus,
        llm_provider: LLMProvider,
        memory: MemoryStackStub,
        prompt_builder: PromptBuilder | None = None,
    ):
        self._bus = event_bus
        self._llm = llm_provider
        self._memory = memory
        self._prompt_builder = prompt_builder or PromptBuilder()
        self._current_goals: list[str] = []
        self._scene_counter: dict[str, int] = {}

    def set_goals(self, goals: list[str]) -> None:
        """设置当前叙事目标（由 Planner 注入）。"""
        self._current_goals = goals

    async def step(self, input_event: SystemEvent) -> SystemEvent | None:
        """执行一步 Agent 循环。

        Args:
            input_event: 触发事件（通常是 NarrativeAdvance 或 NarrativeIntent）

        Returns:
            发布的 NarrativeOutput 事件，或 None（如果跳过）
        """
        # 1. 拼装上下文
        context = self._assemble_context(input_event)

        # 2. 构建 prompt
        assembled = self._prompt_builder.build(
            event_context=context.event_text,
            l0_world=context.l0_world,
            l1_chapter=context.l1_chapter,
            kg_context=context.kg_context,
            goals=context.goals or self._current_goals,
        )

        # 3. 选择场景
        scene = self._select_scene(input_event)

        # 4. 调用 LLM
        response = await self._llm.generate(
            prompt=assembled.full_text,
            scene=scene,
            system=assembled.system,
        )

        # 5. 发布叙事输出事件
        output_event = SystemEvent(
            type=EventType.NARRATIVE_OUTPUT,
            source="agent_core",
            payload={
                "text": response.content,
                "model": response.model,
                "provider": response.provider,
                "usage": response.usage,
                "scene": scene,
            },
            branch_id=input_event.branch_id,
            parent_event_id=input_event.id,
            metadata={
                "input_tokens": response.usage.get("input_tokens", 0),
                "output_tokens": response.usage.get("output_tokens", 0),
                "model_used": response.model,
                "cost": response.cost,
            },
        )

        await self._bus.publish(output_event)

        # 6. 如果 LLM 输出中包含状态变更建议，发布对应事件
        await self._publish_state_changes(response, input_event)

        return output_event

    def _assemble_context(self, event: SystemEvent) -> AgentContext:
        """从 MemPalace 组装上下文。"""
        l0, l1 = self._memory.wake_up()

        # 用事件内容查询相关 KG 实体
        event_text = event.payload.get("text", "") or event.payload.get("action", "") or str(event.payload)
        relevant = self._memory.query_relevant(event_text)
        kg_context = self._memory.format_context(relevant)

        return AgentContext(
            l0_world=l0,
            l1_chapter=l1,
            kg_context=kg_context,
            goals=self._current_goals,
            event_text=event_text,
        )

    def _select_scene(self, event: SystemEvent) -> str:
        """根据事件类型选择 LLM 场景路由。"""
        type_to_scene = {
            EventType.NARRATIVE_ADVANCE: "narrative",
            EventType.NARRATIVE_INTENT: "narrative",
            EventType.BRAINSTORM_REQUESTED: "brainstorm",
            EventType.KG_QUERY_REQUESTED: "kg",
            EventType.CHAPTER_PLANNING: "analysis",
        }
        return type_to_scene.get(event.type, "narrative")

    async def _publish_state_changes(self, response: LLMResponse, input_event: SystemEvent) -> None:
        """解析 LLM 输出，发布状态变更事件（简单实现，后续用结构化输出替代）。"""
        content = response.content.lower()

        # 简单关键词检测（正式版用 LLM 结构化输出）
        if any(kw in content for kw in ["到达", "前往", "来到", "离开"]):
            await self._bus.publish(SystemEvent(
                type=EventType.CHARACTER_STATE_CHANGED,
                source="agent_core",
                payload={"change_type": "location", "text": response.content[:200]},
                branch_id=input_event.branch_id,
                parent_event_id=input_event.id,
            ))

        if any(kw in content for kw in ["相遇", "结盟", "决裂", "信任", "背叛"]):
            await self._bus.publish(SystemEvent(
                type=EventType.RELATION_CHANGED,
                source="agent_core",
                payload={"change_type": "relation", "text": response.content[:200]},
                branch_id=input_event.branch_id,
                parent_event_id=input_event.id,
            ))
