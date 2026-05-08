"""验收脚本共享工具：计时、格式化。"""

from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Generator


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
