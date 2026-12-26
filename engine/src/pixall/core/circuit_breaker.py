"""熔断器（防雪崩）：连续失败达到阈值即跳闸，防止把整条队列错杀成 failed。

纪律来源：v1 踩坑结论（`Pixiv_tools_selfuse`，经 v2 download.py 中转，评估结论为「保留」）。
默认阈值来自 config/defaults.toml（L-01：禁止硬编码）。
"""

from __future__ import annotations

from dataclasses import dataclass


class CircuitBreakerTripped(RuntimeError):
    """熔断已跳闸，worker 必须停止消费。"""


@dataclass
class CircuitBreaker:
    max_consecutive_errors: int = 10
    consecutive_errors: int = 0
    tripped: bool = False

    def record_success(self) -> None:
        self.consecutive_errors = 0

    def record_failure(self) -> None:
        self.consecutive_errors += 1
        if self.consecutive_errors >= self.max_consecutive_errors:
            self.tripped = True

    def guard(self) -> None:
        if self.tripped:
            raise CircuitBreakerTripped(
                f"circuit breaker tripped after {self.consecutive_errors} consecutive errors"
            )

    def reset(self) -> None:
        """显式 pardon（人工介入后复位）。"""
        self.tripped = False
        self.consecutive_errors = 0
