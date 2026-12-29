"""规则引擎测试：作用域否决 / 白名单 / 回溯审计 / 全格式导入导出 / upsert。"""

import pytest

from pixall.core.ports import PostDTO
from pixall.rules import io as rules_io
from pixall.rules.scope import RuleSpec, evaluate
from pixall.storage.engine import build_engine, init_db, make_session_factory

DTO = PostDTO(
    platform="pixiv",
    post_id="1",
    creator_id="42",
    title="My Great Title",
    post_type="illust",
    page_count=1,
    tags=("風景", "R-18"),
    meta={"caption": "hello caption"},
)

RULES = [
    RuleSpec("black", "tag", "R-18"),  # global 黑
    RuleSpec("black", "tag", "AI生成", scope="account", scope_ref="acc1"),  # 账号级黑
    RuleSpec("black", "keyword", "great", scope="target", scope_ref="ranking"),  # 目标级黑
    RuleSpec("white", "tag", "風景", scope="creator", scope_ref="42"),  # 画师白名单
]


def test_global_black_veto():
    d = evaluate(DTO, RULES)
    assert d.vetoed and "black:tag:R-18" in d.reason


def test_account_scope_only_applies_to_that_account():
    benign = PostDTO(
        platform="pixiv",
        post_id="2",
        creator_id="7",
        title="t",
        post_type="illust",
        page_count=1,
        tags=("AI生成",),
    )
    assert evaluate(benign, RULES, context_account_id="acc1").vetoed
    assert not evaluate(benign, RULES, context_account_id="acc2").vetoed


def test_target_scope_keyword_veto():
    benign = PostDTO(
        platform="pixiv",
        post_id="3",
        creator_id="7",
        title="My Great Title",
        post_type="illust",
        page_count=1,
        tags=(),
    )
    assert evaluate(benign, RULES, context_target="ranking").vetoed
    assert not evaluate(benign, RULES, context_target="tag_search").vetoed


def test_creator_whitelist_requires_match():
    plain = PostDTO(
        platform="pixiv",
        post_id="4",
        creator_id="42",
        title="x",
        post_type="illust",
        page_count=1,
        tags=("无关",),
    )
    d = evaluate(plain, [RULES[3]])
    assert d.vetoed and "white_only" in d.reason
    ok = PostDTO(
        platform="pixiv",
        post_id="5",
        creator_id="42",
        title="x",
        post_type="illust",
        page_count=1,
        tags=("風景",),
    )
    assert not evaluate(ok, [RULES[3]]).vetoed


def test_whitelist_only_binds_its_creator():
    other = PostDTO(
        platform="pixiv",
        post_id="6",
        creator_id="99",
        title="x",
        post_type="illust",
        page_count=1,
        tags=("无关",),
    )
    assert not evaluate(other, [RULES[3]]).vetoed  # 白名单只约束 scope_ref 指定的画师


def _db():
    engine = build_engine(
        {"storage": {"backend": "sqlite", "sqlite_path": ":memory:", "postgres_dsn": "", "mysql_dsn": ""}}
    )
    init_db(engine)
    return make_session_factory(engine)


def test_reactive_and_upsert():
    from pixall.download.ingestion import ingest
    from pixall.rules.retroactive import reevaluate_pending
    from pixall.storage.orm import File

    with _db()() as s:
        ingest(s, DTO)  # 会被 R-18 黑名单否决 → pending 清出
        pending_before = (
            s.execute(__import__("sqlalchemy").select(File).where(File.status == "pending")).scalars().all()
        )
        assert pending_before
        vetoed = reevaluate_pending(s, RULES)
        assert vetoed and len(vetoed) == 1
        pending_after = (
            s.execute(__import__("sqlalchemy").select(File).where(File.status == "pending")).scalars().all()
        )
        assert not pending_after


FORMATS_SAMPLES = {
    "json": None,  # 由 export 生成
    "txt": "black|tag|R-18|global|\nwhite|tag|風景|creator|42\n",
    "csv": None,
    "toml": None,
    "yaml": None,
}


def test_roundtrip_all_formats():
    for fmt in ["json", "txt", "csv", "toml", "yaml"]:
        text = rules_io.export_rules(RULES, fmt)
        parsed = rules_io.import_rules(text, fmt)
        assert len(parsed) == len(RULES), f"format {fmt}"
        assert parsed[0].mode == RULES[0].mode
        assert parsed[0].rule_value == RULES[0].rule_value
        assert parsed[1].scope == RULES[1].scope


def test_txt_shorthand_and_comments():
    specs = rules_io.import_rules("# comment\nグロ\n", "txt")
    assert specs[0] == RuleSpec("black", "tag", "グロ")


def test_unknown_format_raises():
    with pytest.raises(ValueError):
        rules_io.export_rules([], "xml")
    with pytest.raises(ValueError):
        rules_io.import_rules("", "xml")


def test_import_upsert_dedup():
    from pixall.rules.io import import_upsert

    with _db()() as s:
        added, skipped = import_upsert(s, RULES)
        assert added == 4 and skipped == 0
        added2, skipped2 = import_upsert(s, RULES)
        assert added2 == 0 and skipped2 == 4
