"""账号健康分（FR-A2）：纯函数计分 + 事件落账。公式参数全部来自配置。"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone


@dataclass
class HealthState:
    """账号健康的最小视图（与 ORM 解耦，可纯函数测试）。"""

    score: float
    quota_used: int = 0
    consecutive_429: int = 0
    last_429_at: datetime | None = None


def score_of(state: HealthState, health_cfg: dict) -> float:
    """score = start − 429 惩罚 − 配量惩罚，夹在 [0, start]。"""
    start = float(health_cfg["start_score"])
    s = start - state.consecutive_429 * float(health_cfg["penalty_per_429"])
    s -= state.quota_used * float(health_cfg["penalty_per_quota"])
    return max(0.0, min(start, s))


def record_success(state: HealthState, health_cfg: dict) -> float:
    """成功请求：配量+1，429 连击清零，返回新分。"""
    state.quota_used += 1
    state.consecutive_429 = 0
    state.score = score_of(state, health_cfg)
    return state.score


def record_429(state: HealthState, health_cfg: dict, *, now: datetime | None = None) -> float:
    """429：连击+1 并记时刻，返回新分（配量也计 1，请求毕竟发出去了）。"""
    state.quota_used += 1
    state.consecutive_429 += 1
    state.last_429_at = now or datetime.now(timezone.utc)
    state.score = score_of(state, health_cfg)
    return state.score


def routable(state: HealthState, health_cfg: dict) -> bool:
    """是否参与公共目标路由（低于阈值不参与，避免继续污染高风险号）。"""
    return state.score >= float(health_cfg["min_score_route"])
