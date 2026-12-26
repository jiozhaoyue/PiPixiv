"""平台适配器契约（PlatformAdapter）。

边界纪律（docs/CRAWLER-BOUNDARY.md，继续有效）：只有 adapters/ 包可以触碰平台 SDK
与网络细节；核心只消费这里定义的标准化 DTO。方法集按引擎全来源矩阵设计
（Pixiv 图类/小说/FANBOX/Sketch/BOOTH/Danbooru），比 v2 原型宽。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Literal, Protocol, runtime_checkable


@dataclass(frozen=True)
class SourceSpec:
    """来源显式声明（FR-S7）：任务创建必须带来源类型+参数，禁止隐式默认。"""

    platform: str  # "pixiv" / "fanbox" / "sketch" / "booth" / "danbooru" ...
    source_type: str  # "user_works" / "user_bookmarks" / "following_new" / "tag_search" / "ranking" / "related" / "creator_posts" / "post" / "manual_ids" ...
    params: dict[str, Any] = field(default_factory=dict)


@dataclass(frozen=True)
class PostDTO:
    """标准化作品候选：核心层唯一认识的作品形态。"""

    platform: str
    post_id: str
    creator_id: str
    title: str
    post_type: Literal["illust", "manga", "ugoira", "novel", "audio", "video", "file", "other"]
    page_count: int
    tags: tuple[str, ...] = ()
    thumb_url: str | None = None
    file_urls: tuple[str, ...] = ()
    meta: dict[str, Any] = field(default_factory=dict)


@runtime_checkable
class PlatformAdapter(Protocol):
    """平台无关契约。一期实装：pixall.adapters.pixiv。"""

    def health_check(self, account_id: str | None = None) -> bool:
        """账号/网络通道可用性检查。"""
        ...

    def discover(self, source: SourceSpec) -> list[PostDTO]:
        """按来源发现作品，返回标准化候选。"""
        ...

    def list_creator_posts(self, creator_id: str) -> list[PostDTO]:
        """画师/创作者全量作品列表（Artist 轴全量榨取）。"""
        ...

    def get_post(self, post_id: str) -> PostDTO:
        """作品详情（含全页 URL）。"""
        ...
