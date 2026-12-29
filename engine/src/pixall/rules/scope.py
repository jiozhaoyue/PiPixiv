"""机械黑/白名单求值（FR-R1/R2，v1 语义）。

- 黑名单：global + account + target 三个作用域的规则取并集，命中任一立即否决；
- 白名单：画师级 only_white —— 该画师必须命中至少一条以他为 scope_ref 的白名单规则才放行；
- 纯函数，可单测；「喜好」判断不在此层（留给偏好频道评分）。
"""

from __future__ import annotations

from dataclasses import dataclass

from pixall.core.ports import PostDTO


@dataclass(frozen=True)
class RuleSpec:
    mode: str  # black | white
    rule_type: str  # tag | creator | keyword
    rule_value: str
    scope: str = "global"  # global | account | target | creator
    scope_ref: str | None = None  # account/target 作用域的引用 ID；creator 白名单=画师 ID


@dataclass(frozen=True)
class Decision:
    vetoed: bool
    reason: str = ""


def _hit(rule: RuleSpec, post: PostDTO) -> bool:
    v = rule.rule_value.lower()
    if rule.rule_type == "tag":
        return any(t.lower() == v for t in post.tags)
    if rule.rule_type == "creator":
        return post.creator_id.lower() == v
    if rule.rule_type == "keyword":
        return v in post.title.lower() or v in (post.meta.get("caption") or "").lower()
    return False


def evaluate(
    post: PostDTO,
    rules: list[RuleSpec],
    *,
    context_account_id: str | None = None,
    context_target: str | None = None,
) -> Decision:
    """对单个候选作品求值。

    返回 Decision(vetoed=True, reason=...) 或 Decision(vetoed=False)。
    语义：
    1. 黑名单并集（global/account/target）命中 → 立即否决；
    2. 若存在以该画师为 scope_ref 的白名单规则（only_white 语义）且无一命中 → 否决；
    3. 其余放行。
    """
    blacks = [
        r
        for r in rules
        if r.mode == "black"
        and (
            r.scope == "global"
            or (r.scope == "account" and r.scope_ref and r.scope_ref == context_account_id)
            or (r.scope == "target" and r.scope_ref and r.scope_ref == context_target)
        )
    ]
    for r in blacks:
        if _hit(r, post):
            return Decision(True, f"black:{r.rule_type}:{r.rule_value}({r.scope})")

    whites_for_creator = [
        r for r in rules if r.mode == "white" and r.scope == "creator" and r.scope_ref == post.creator_id
    ]
    if whites_for_creator and not any(_hit(r, post) for r in whites_for_creator):
        return Decision(True, f"white_only:no_match:{post.creator_id}")

    return Decision(False)
