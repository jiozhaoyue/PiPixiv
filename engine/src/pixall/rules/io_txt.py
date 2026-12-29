"""TXT 规则导入导出（FR-R4）：每行一条，懒惰输入的最简契约（v1 兼容）。

行格式（竖线分隔，可省略尾部字段）：
  mode|rule_type|value|scope|scope_ref
  简写： tag名（默认 black|tag|global）
"""

from __future__ import annotations

from pixall.rules.scope import RuleSpec


def export_rules(rules: list[RuleSpec]) -> str:
    lines = []
    for r in rules:
        lines.append("|".join([r.mode, r.rule_type, r.rule_value, r.scope, r.scope_ref or ""]))
    return "\n".join(lines) + ("\n" if lines else "")


def import_rules(text: str) -> list[RuleSpec]:
    out: list[RuleSpec] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        parts = [p.strip() for p in line.split("|")]
        if len(parts) == 1:
            out.append(RuleSpec(mode="black", rule_type="tag", rule_value=parts[0]))
            continue
        mode, rule_type, value = parts[0], parts[1], parts[2]
        scope = parts[3] if len(parts) > 3 and parts[3] else "global"
        scope_ref = parts[4] if len(parts) > 4 and parts[4] else None
        out.append(
            RuleSpec(mode=mode, rule_type=rule_type, rule_value=value, scope=scope, scope_ref=scope_ref)
        )
    return out
