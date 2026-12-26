"""熔断器纪律测试。"""

import pytest

from pixall.core.circuit_breaker import CircuitBreaker, CircuitBreakerTripped


def test_trips_at_threshold():
    br = CircuitBreaker(max_consecutive_errors=3)
    br.record_failure()
    br.record_failure()
    br.guard()  # 未跳闸
    br.record_failure()
    assert br.tripped
    with pytest.raises(CircuitBreakerTripped):
        br.guard()


def test_success_resets_counter():
    br = CircuitBreaker(max_consecutive_errors=3)
    br.record_failure()
    br.record_failure()
    br.record_success()
    br.record_failure()
    assert not br.tripped


def test_explicit_reset_pardons():
    br = CircuitBreaker(max_consecutive_errors=1)
    br.record_failure()
    assert br.tripped
    br.reset()
    br.guard()  # 复位后放行
