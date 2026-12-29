"""YAML 规则导入导出（FR-R4）。"""

from __future__ import annotations

import yaml

from pixall.rules.scope import RuleSpec


def export_rules(rules: list[RuleSpec]) -> str:
    data = {
        "rules": [
            {
                "mode": r.mode,
                "rule_type": r.rule_type,
                "rule_value": r.rule_value,
                "scope": r.scope,
                "scope_ref": r.scope_ref,
            }
            for r in rules
        ]
    }
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False)


def import_rules(text: str) -> list[RuleSpec]:
    data = yaml.safe_load(text) or {}
    out: list[RuleSpec] = []
    for item in data.get("rules", []):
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
