"""命名模板 DSL 测试：新语法/旧语法双兼容 + 净化。"""

import pytest

from pixall.core.naming import TemplateError, render, sanitize


def test_v1_percent_syntax():
    out = render("%image_id%_p%page%", {"image_id": 123, "page": 2})
    assert out == "123_p2"


def test_brace_syntax():
    out = render("{creator_dir}/{pid}_{title}", {"creator_dir": "abc", "pid": 1, "title": "T"})
    assert out == "abc/1_T"


def test_strict_missing_field_raises():
    with pytest.raises(TemplateError):
        render("%image_id%_p%page%", {"image_id": 1})


def test_lenient_missing_field_empty():
    out = render("{pid}_{subtitle}", {"pid": 7}, strict=False)
    assert out == "7_"


def test_sanitize_illegal_chars():
    assert sanitize('a*b/c"d:e<f>g|h\\i?j|k') == "abcdefghijk"
    assert sanitize("  spaced . ") == "spaced"


def test_render_sanitizes_title():
    out = render("%image_id%_%title%", {"image_id": 1, "title": "a/b:c"})
    assert out == "1_abc"
