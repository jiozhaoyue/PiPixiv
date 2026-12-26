"""入库（FR-D1/D6/S8）：机械规则否决 → 标准化 DTO → Post + File 页级行；历史幂等去重。

- Post 轴来源（标签/榜单/关联）只落作品事实，不深钻画师其余作品；
- Artist 轴来源（画师全量）由 worker 侧循环拉取；
- 已在下载历史中的页不生成 pending 行（幂等）；
- 传入 rules 时在入队前调用机械规则求值，命中即否决不进下载状态机。
"""

from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from pixall.core.ports import PostDTO
from pixall.rules.scope import RuleSpec, evaluate
from pixall.storage.orm import DownloadHistory, File, Post


def upsert_post(session: Session, dto: PostDTO) -> Post:
    creator_name = str(dto.meta.get("creator_name", "") or "")
    row = session.execute(
        select(Post).where(Post.platform == dto.platform, Post.post_id == dto.post_id)
    ).scalar_one_or_none()
    if row:
        row.title = dto.title
        row.tags = list(dto.tags)
        row.page_count = dto.page_count
        row.creator_id = dto.creator_id
        if creator_name:
            row.creator_name = creator_name
        session.commit()
        return row
    row = Post(
        platform=dto.platform,
        post_id=dto.post_id,
        creator_id=dto.creator_id,
        creator_name=creator_name,
        title=dto.title,
        post_type=dto.post_type,
        page_count=dto.page_count,
        tags=list(dto.tags),
    )
    session.add(row)
    session.commit()
    return row


def ensure_files(session: Session, post_row: Post, dto: PostDTO) -> list[File]:
    """为作品的每一页生成 pending 文件行；已在历史中的页跳过（幂等）。"""
    urls = dto.file_urls
    if dto.post_type == "novel":
        urls = ("novel://text",)  # 小说正文虚拟 URL，由 worker/postproc 真实抓取
    if not urls and dto.page_count > 0:
        # 深海探索仅存缩略图候选，按页数生成占位行
        urls = tuple("" for _ in range(dto.page_count))
    existing = {
        f.page: f for f in session.execute(select(File).where(File.post_id == post_row.id)).scalars()
    }
    history = {
        (h.platform, h.post_id, h.page): h
        for h in session.execute(
            select(DownloadHistory).where(
                DownloadHistory.platform == dto.platform,
                DownloadHistory.post_id == dto.post_id,
            )
        ).scalars()
    }
    created: list[File] = []
    for page, url in enumerate(urls):
        if page in existing:
            continue
        if (dto.platform, dto.post_id, page) in history:
            continue  # 幂等：历史已下载，不再入队
        row = File(post_id=post_row.id, page=page, url=url, status="pending")
        session.add(row)
        created.append(row)
    session.commit()
    return created


def ingest(
    session: Session,
    dto: PostDTO,
    *,
    rules: list[RuleSpec] | None = None,
    context_account_id: str | None = None,
    context_target: str | None = None,
) -> tuple[Post | None, list[File]]:
    if rules:
        decision = evaluate(
            dto,
            rules,
            context_account_id=context_account_id,
            context_target=context_target,
        )
        if decision.vetoed:
            return None, []
    post = upsert_post(session, dto)
    files = ensure_files(session, post, dto)
    return post, files
