"""调度策略纯函数测试（移植自 v2 测试纪律）。"""

from pixall.core.scheduling import PendingItem, order_pending


def _item(aid, pid, page=0):
    return PendingItem(image_id=f"{aid}-{pid}-{page}", artist_id=aid, post_id=pid, page=page)


def test_fifo_orders_by_post_and_page():
    items = [_item("a", "2"), _item("b", "1", 1), _item("a", "1")]
    out = order_pending(items, "fifo")
    assert [(x.post_id, x.page) for x in out] == [("1", 0), ("1", 1), ("2", 0)]


def test_sjf_puts_small_artists_first():
    items = [_item("big", f"p{i}") for i in range(5)] + [_item("small", "s0"), _item("small", "s1")]
    out = order_pending(items, "shortest_job_first")
    assert all(x.artist_id == "small" for x in out[:2])


def test_round_robin_interleaves_artists():
    items = [_item("a", f"a{i}") for i in range(3)] + [_item("b", f"b{i}") for i in range(3)]
    out = order_pending(items, "round_robin")
    seq = [x.artist_id for x in out]
    assert seq == ["a", "b", "a", "b", "a", "b"]


def test_round_robin_does_not_mutate_input():
    items = [_item("a", "a0"), _item("b", "b0")]
    snapshot = list(items)
    order_pending(items, "round_robin")
    assert items == snapshot


def test_unknown_strategy_raises():
    import pytest

    with pytest.raises(ValueError):
        order_pending([_item("a", "a0")], "bogus")


def test_empty_input():
    assert order_pending([], "round_robin") == []
