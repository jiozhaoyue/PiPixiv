"""CSV 规则导入导出（FR-R4）。"""

from __future__ import annotations

import csv
import io

from pixall.rules.scope import RuleSpec

_HEADER = ["mode", "rule_type", "rule_value", "scope", "scope_ref"]


def export_rules(rules: list[RuleSpec]) -> str:
    buf = io.StringIO()
    writer = csv.writer(buf)
    writer.writerow(_HEADER)
    for r in rules:
        writer.writerow([r.mode, r.rule_type, r.rule_value, r.scope, r.scope_ref or ""])
    return buf.getvalue()


def import_rules(text: str) -> list[RuleSpec]:
    out: list[RuleSpec] = []
    for row in csv.DictReader(io.StringIO(text)):
        if not row.get("mode"):
            continue
        out.append(
            RuleSpec(
                mode=row["mode"],
                rule_type=row["rule_type"],
                rule_value=row["rule_value"],
                scope=row.get("scope") or "global",
                scope_ref=row.get("scope_ref") or None,
            )
        )
    return out
