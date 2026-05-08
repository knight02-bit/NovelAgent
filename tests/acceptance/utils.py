"""验收脚本共享工具：计时、格式化。"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Any, Generator, Sequence


def format_causal_chain(events: Sequence[Any]) -> str:
    """将因果链格式化为可视化树形结构。

    每个事件显示：类型、来源、关键 payload 摘要。
    用树形连接线表示因果方向。

    Args:
        events: 从当前事件到根因的事件列表（get_causal_chain 的返回值）

    Returns:
        格式化的树形字符串
    """
    if not events:
        return "  (空因果链)"

    # get_causal_chain 返回从当前到根因，反转为根因 → 最终输出
    events = list(reversed(events))

    lines: list[str] = [f"  因果链（{len(events)} 个事件，从根因 -> 最终输出）:\n"]

    for i, e in enumerate(events):
        is_last = i == len(events) - 1
        is_first = i == 0

        # 连接线
        if is_first:
            connector = "  +--"
        elif is_last:
            connector = "  \\->"
        else:
            connector = "  | \\->"

        # 事件类型（缩短显示）
        event_type = e.type.value if hasattr(e.type, 'value') else str(e.type)

        # 来源
        source = getattr(e, 'source', '?')

        # payload 摘要
        payload = getattr(e, 'payload', {})
        payload_summary = _summarize_payload(payload)

        # 格式化一行
        type_display = f"{event_type:<28s}"
        source_display = f"[{source}]"
        lines.append(f"{connector} {type_display} {source_display:<16s} {payload_summary}")

        # 非最后一条，加间距线
        if not is_last and not is_first:
            lines.append("  |")

    return "\n".join(lines)


def _summarize_payload(payload: dict[str, Any], max_len: int = 40) -> str:
    """提取 payload 中的关键信息作为摘要。"""
    if not payload:
        return ""

    # 优先级：text > action > goal > chapter > scene > 其他
    for key in ("text", "action", "goal"):
        if key in payload:
            val = str(payload[key])
            if len(val) > max_len:
                val = val[:max_len] + "..."
            return f'{{"{key}": "{val}"}}'

    # 短字段直接展示
    short_items = {k: v for k, v in payload.items() if len(str(v)) <= 20}
    if short_items:
        items_str = ", ".join(f'"{k}": {v}' for k, v in list(short_items.items())[:3])
        return "{" + items_str + "}"

    return f"({len(payload)} fields)"


class Timer:
    """阶段计时器，记录每个验收环节的耗时。"""

    def __init__(self) -> None:
        self._records: list[tuple[str, float]] = []
        self._total_start: float = 0.0

    def start(self) -> None:
        self._total_start = time.perf_counter()

    @contextmanager
    def measure(self, name: str) -> Generator[None, None, None]:
        """上下文管理器：自动测量代码块耗时。"""
        start = time.perf_counter()
        yield
        elapsed = time.perf_counter() - start
        self._records.append((name, elapsed))

    def summary(self) -> str:
        """输出计时汇总表。"""
        total = time.perf_counter() - self._total_start
        lines = [
            "",
            "=" * 60,
            "  计时汇总",
            "=" * 60,
        ]
        for name, elapsed in self._records:
            bar = "█" * max(1, int(elapsed / max(total, 0.001) * 30))
            lines.append(f"  {name:<30s} {elapsed:>7.3f}s  {bar}")
        lines.append(f"  {'─' * 48}")
        lines.append(f"  {'总计':<30s} {total:>7.3f}s")
        lines.append("=" * 60)
        return "\n".join(lines)
