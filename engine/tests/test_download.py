"""下载单文件与完整性校验测试（fetcher 注入手法，来自 v2）。"""

from pathlib import Path

from pixall.core.circuit_breaker import CircuitBreaker
from pixall.core.download import download_one
from pixall.core.verify import verify_content_length


def test_ok_download(tmp_path: Path):
    dest = tmp_path / "sub" / "f.bin"

    def fake_fetch(url, path):
        Path(path).write_bytes(b"hello")
        return True, 5, None

    res = download_one("u", str(dest), fetcher=fake_fetch)
    assert res.ok and res.path == str(dest)
    assert dest.read_bytes() == b"hello"


def test_content_length_mismatch_deletes_file(tmp_path: Path):
    dest = tmp_path / "f.bin"

    def fake_fetch(url, path):
        Path(path).write_bytes(b"trunc")
        return True, 100, None

    res = download_one("u", str(dest), fetcher=fake_fetch)
    assert not res.ok and res.error == "content-length mismatch"
    assert not dest.exists()  # 半成品已物理删除


def test_fetcher_failure_records_breaker(tmp_path: Path):
    dest = tmp_path / "f.bin"
    br = CircuitBreaker(max_consecutive_errors=1)

    def bad_fetch(url, path):
        return False, None, "HTTP 429"

    res = download_one("u", str(dest), fetcher=bad_fetch, breaker=br)
    assert not res.ok
    assert br.tripped


def test_tripped_breaker_blocks(tmp_path: Path):
    br = CircuitBreaker(max_consecutive_errors=1)
    br.record_failure()

    import pytest

    from pixall.core.circuit_breaker import CircuitBreakerTripped

    with pytest.raises(CircuitBreakerTripped):
        download_one("u", str(tmp_path / "f.bin"), breaker=br)


def test_verify_passes_when_unknown_size(tmp_path: Path):
    f = tmp_path / "f.bin"
    f.write_bytes(b"abc")
    assert verify_content_length(str(f), None)
