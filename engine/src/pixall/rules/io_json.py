"""JSON 规则导入导出（FR-R4：一格式一模块）。强类型结构，捕获全部字段。"""

from __future__ import annotations

import json

from pixall.rules.scope import RuleSpec

_FORMAT = "json"


def export_rules(rules: list[RuleSpec]) -> str:
    return json.dumps(
        [
            {
                "mode": r.mode,
                "rule_type": r.rule_type,
                "rule_value": r.rule_value,
                "scope": r.scope,
                "scope_ref": r.scope_ref,
            }
            for r in rules
        ],
        ensure_ascii=False,
        indent=2,
    )


def import_rules(text: str) -> list[RuleSpec]:
    data = json.loads(text)
    out: list[RuleSpec] = []
    for item in data:
        out.append(
            RuleSpec(
                mode=item["mode"],
                rule_type=item["rule_type"],
                rule_value=item["rule_value"],
                scope=item.get("scope", "global"),
                scope_ref=item.get("scope_ref"),
            )
        )
    return out
