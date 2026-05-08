"""Prompt Builder：分层 prompt 组装，支持 Prompt Cache 标记。"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass
class PromptLayer:
    """Prompt 的一个层级。"""
    name: str
    content: str
    cacheable: bool = True


@dataclass
class AssembledPrompt:
    """组装完成的 prompt，含分层信息。"""
    full_text: str
    system: str | None
    layers: list[PromptLayer]
    cacheable_prefix: str  # Part1+Part2，可用于 prompt caching


class PromptBuilder:
    """分层 prompt 组装器。

    四层结构：
    [Part 1] 系统身份 + 核心规则    → 几乎不变
    [Part 2] L0 世界观设定           → 低频变化
    [Part 3] L1 当前章节信息         → 逐章变化
    [Part 4] 当前事件 + 查询内容     → 每次都变
    """

    DEFAULT_SYSTEM = """你是一个专业的小说创作 AI 助手。你的任务是根据提供的世界观、角色状态和故事上下文，生成高质量的叙事文本。

规则：
- 保持角色性格一致性
- 遵循世界观设定
- 注意叙事节奏和伏笔回收
- 输出结构化的叙事内容"""

    def build(
        self,
        event_context: str,
        l0_world: str = "",
        l1_chapter: str = "",
        kg_context: str = "",
        goals: list[str] | None = None,
        system: str | None = None,
    ) -> AssembledPrompt:
        """组装分层 prompt。"""
        layers: list[PromptLayer] = []

        # Part 1: 系统身份 + 核心规则
        system_text = system or self.DEFAULT_SYSTEM
        layers.append(PromptLayer(name="system", content=system_text, cacheable=True))

        # Part 2: L0 世界观
        if l0_world:
            layers.append(PromptLayer(name="world", content=l0_world, cacheable=True))

        # Part 3: L1 当前章节信息
        if l1_chapter:
            layers.append(PromptLayer(name="chapter", content=l1_chapter, cacheable=True))

        # Part 4: 当前事件 + KG 上下文 + Goals
        parts: list[str] = []

        if kg_context:
            parts.append(f"## 相关知识图谱信息\n{kg_context}")

        if goals:
            goals_text = "\n".join(f"- {g}" for g in goals)
            parts.append(f"## 当前叙事目标\n{goals_text}")

        parts.append(f"## 当前事件\n{event_context}")
        layers.append(PromptLayer(name="event", content="\n\n".join(parts), cacheable=False))

        # 组装完整 prompt（不含 system）
        user_parts = [l.content for l in layers[1:]]  # 跳过 system
        full_text = "\n\n---\n\n".join(user_parts)

        # 可缓存前缀 = Part1 (system) + Part2 (world) + Part3 (chapter)
        cacheable_layers = [l for l in layers if l.cacheable]
        cacheable_prefix = "\n\n---\n\n".join(l.content for l in cacheable_layers)

        return AssembledPrompt(
            full_text=full_text,
            system=system_text,
            layers=layers,
            cacheable_prefix=cacheable_prefix,
        )
