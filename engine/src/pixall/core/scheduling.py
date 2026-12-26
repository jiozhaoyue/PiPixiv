"""Pending image ordering strategies (anti-starvation).

思想移植自旧爬虫 `download_works.py::get_pending_files()` 的三种策略（经 v2
`Pixiv-scanpic/src/backend/crawler/scheduling.py` 中转，评估结论为「保留」）：

- **fifo**: 按作品 ID 升序（最早发现先下）。简单但可能让大画师后面的图长期等待。
- **shortest_job_first** (SJF): 按画师待下数升序（让快画师先走完）。吞吐最优，但大画师可能长期饥饿。
- **round_robin** (RR): 画师间轮转（最公平）。综合防饥饿，推荐默认。

纯函数：不读 DB、不写文件、不依赖 worker；输入 `list[PendingItem]`，输出新 list。
"""

from __future__ import annotations

from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from typing import Literal

Strategy = Literal["fifo", "shortest_job_first", "round_robin"]


@dataclass(frozen=True)
class PendingItem:
    """待下图片的最小视图：仅调度所需字段。creator 兼容 FANBOX/BOOTH 等非 artist 来源。"""

    image_id: str
    artist_id: str
    post_id: str
    page: int


def order_pending(
    items: list[PendingItem],
    strategy: Strategy = "round_robin",
) -> list[PendingItem]:
    """按指定策略返回排序后的新 list；不修改入参。"""
    if not items:
        return []
    if strategy == "fifo":
        return sorted(items, key=lambda x: (x.post_id, x.page))
    if strategy == "shortest_job_first":
        counts: dict[str, int] = defaultdict(int)
        for it in items:
            counts[it.artist_id] += 1
        # 画师待下数升序；同画师内按 post/page 保持稳定
        return sorted(items, key=lambda x: (counts[x.artist_id], x.post_id, x.page))
    if strategy == "round_robin":
        # 分桶保留输入的画师首次出现顺序（决定轮转次序）；
        # 桶内按 (post_id, page) 升序保证同一画师内顺序稳定。
        buckets: OrderedDict[str, list[PendingItem]] = OrderedDict()
        for it in items:
            buckets.setdefault(it.artist_id, []).append(it)
        for queue in buckets.values():
            queue.sort(key=lambda x: (x.post_id, x.page))
        out: list[PendingItem] = []
        while buckets:
            empty: list[str] = []
            for aid, queue in buckets.items():
                out.append(queue.pop(0))
                if not queue:
                    empty.append(aid)
            for aid in empty:
                del buckets[aid]
        return out
    raise ValueError(f"unknown scheduling strategy: {strategy}")
