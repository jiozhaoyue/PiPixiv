"""规则格式注册表（FR-R4）：按格式名分派到对应模块（一格式一模块）。"""

from __future__ import annotations

from collections.abc import Callable
from importlib import import_module

from pixall.rules.scope import RuleSpec

Exporter = Callable[[list[RuleSpec]], str]
Importer = Callable[[str], list[RuleSpec]]

_FORMATS: dict[str, tuple[str, str, str]] = {
    # 格式名 -> (模块名, 导出函数名, 导入函数名)
    "json": ("io_json", "export_rules", "import_rules"),
    "txt": ("io_txt", "export_rules", "import_rules"),
    "csv": ("io_csv", "export_rules", "import_rules"),
    "toml": ("io_toml", "export_rules", "import_rules"),
    "yaml": ("io_yaml", "export_rules", "import_rules"),
    "yml": ("io_yaml", "export_rules", "import_rules"),
}


def export_rules(rules: list[RuleSpec], fmt: str) -> str:
    if fmt not in _FORMATS:
        raise ValueError(f"unknown rule format: {fmt}")
    mod_name, exp, _ = _FORMATS[fmt]
    mod = import_module(f"pixall.rules.{mod_name}")
    return getattr(mod, exp)(rules)


def import_rules(text: str, fmt: str) -> list[RuleSpec]:
    if fmt not in _FORMATS:
        raise ValueError(f"unknown rule format: {fmt}")
    mod_name, _, imp = _FORMATS[fmt]
    mod = import_module(f"pixall.rules.{mod_name}")
    return getattr(mod, imp)(text)


def known_formats() -> list[str]:
    return sorted(set(_FORMATS.keys()))


def import_upsert(session, rules: list[RuleSpec]) -> tuple[int, int]:
    """导入并去重插入（v1 契约：同 type+value+scope+ref 已存在则跳过）。返回 (新增, 跳过)。"""
    from sqlalchemy import select

    from pixall.storage.orm import Rule

    added = skipped = 0
    for spec in rules:
        exists = session.execute(
            select(Rule).where(
                Rule.mode == spec.mode,
                Rule.rule_type == spec.rule_type,
                Rule.rule_value == spec.rule_value,
                Rule.scope == spec.scope,
                Rule.scope_ref == spec.scope_ref,
            )
        ).scalar_one_or_none()
        if exists:
            skipped += 1
            continue
        session.add(
            Rule(
                mode=spec.mode,
                rule_type=spec.rule_type,
                rule_value=spec.rule_value,
                scope=spec.scope,
                scope_ref=spec.scope_ref,
            )
        )
        added += 1
    session.commit()
    return added, skipped


def all_rules_from_db(session) -> list[RuleSpec]:
    from sqlalchemy import select

    from pixall.storage.orm import Rule

    rows = session.execute(select(Rule)).scalars().all()
    return [
        RuleSpec(
            mode=r.mode, rule_type=r.rule_type, rule_value=r.rule_value, scope=r.scope, scope_ref=r.scope_ref
        )
        for r in rows
    ]
