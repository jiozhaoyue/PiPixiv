"""回溯审计（FR-R3）：规则变更后重评 pending 队列。

引擎无全局 skipped 态——机械否决发生在下载前。对已入队（pending 文件）的作品，
若新规则命中则把其 pending 行清出队列（Posts 保留为元数据事实，文件行删除），
返回被清出的 post_id 列表供审计日志。
"""

from __future__ import annotations

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from pixall.core.ports import PostDTO
from pixall.rules.scope import Decision, RuleSpec, evaluate
from pixall.storage.orm import File, Post


def reevaluate_pending(
    session: Session,
    rules: list[RuleSpec],
    *,
    context_account_id: str | None = None,
    context_target: str | None = None,
) -> list[str]:
    """重评全部 pending 文件；返回被否决的 post_id 列表。"""
    rows = session.execute(
        select(Post, File).join(File, File.post_id == Post.id).where(File.status == "pending")
    ).all()
    vetoed: dict[str, Post] = {}
    for post, _file in rows:
        if post.id in vetoed:
            continue
        dto = PostDTO(
            platform=post.platform,
            post_id=post.post_id,
            creator_id=post.creator_id,
            title=post.title,
            post_type=post.post_type,  # type: ignore[arg-type]
            page_count=post.page_count,
            tags=tuple(post.tags or []),
        )
        decision: Decision = evaluate(
            dto, rules, context_account_id=context_account_id, context_target=context_target
        )
        if decision.vetoed:
            vetoed[post.id] = post
    for pid in vetoed:
        session.execute(delete(File).where(File.post_id == pid, File.status == "pending"))
    session.commit()
    return list(vetoed.keys())
