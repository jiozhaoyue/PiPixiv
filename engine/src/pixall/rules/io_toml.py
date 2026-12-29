"""TOML 规则导入导出（FR-R4）。写侧 tomli-w（deps 已声明），读侧标准库 tomllib。"""

from __future__ import annotations

import tomllib as _toml_read

import tomli_w

from pixall.rules.scope import RuleSpec


def export_rules(rules: list[RuleSpec]) -> str:
    data = {
        "rules": [
            {
                "mode": r.mode,
                "rule_type": r.rule_type,
                "rule_value": r.rule_value,
                "scope": r.scope,
                "scope_ref": r.scope_ref or "",
            }  # TOML 不支持 null
            for r in rules
        ]
    }
    return tomli_w.dumps(data)


def import_rules(text: str) -> list[RuleSpec]:
    data = _toml_read.loads(text)
    out: list[RuleSpec] = []
    for item in data.get("rules", []):
        ref = item.get("scope_ref")
        out.append(
            RuleSpec(
                mode=item["mode"],
                rule_type=item["rule_type"],
                rule_value=item["rule_value"],
                scope=item.get("scope", "global"),
                scope_ref=ref or None,  # 导出时的 "" 占位还原为 None
            )
        )
    return out
