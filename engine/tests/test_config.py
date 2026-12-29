"""三层配置加载测试：默认文件 + 用户文件 + 环境变量 + CLI 覆盖。"""

import json
from pathlib import Path

from pixall.config.loader import _deep_merge, _env_layer, find_user_config, load_config


def test_defaults_load(tmp_path: Path):
    cfg = load_config(file_path=tmp_path / "nonexistent.toml", env={})
    assert cfg["engine"]["scheduling_strategy"] == "round_robin"
    assert cfg["breaker"]["max_consecutive_errors"] == 10


def test_user_file_overrides_default(tmp_path: Path):
    user = tmp_path / "user.toml"
    user.write_text("[engine]\ndownload_workers = 8\n", encoding="utf-8")
    cfg = load_config(file_path=user, env={})
    assert cfg["engine"]["download_workers"] == 8
    assert cfg["engine"]["scheduling_strategy"] == "round_robin"  # 未覆盖键保持默认


def test_env_layer_parsing():
    layer = _env_layer(
        {
            "PIXALL_ENGINE__DOWNLOAD_WORKERS": "12",
            "PIXALL_NET__PROXY_URL": "http://127.0.0.1:7890",
            "PIXALL_STORAGE__BACKEND": "postgresql",
            "UNRELATED_X": "1",
        }
    )
    assert layer["engine"]["download_workers"] == 12
    assert layer["net"]["proxy_url"] == "http://127.0.0.1:7890"
    assert "unrelated_x" not in layer


def test_env_overrides_user_file(tmp_path: Path):
    user = tmp_path / "user.toml"
    user.write_text("[engine]\ndownload_workers = 8\n", encoding="utf-8")
    cfg = load_config(file_path=user, env={"PIXALL_ENGINE__DOWNLOAD_WORKERS": "16"})
    assert cfg["engine"]["download_workers"] == 16


def test_cli_overrides_highest(tmp_path: Path):
    user = tmp_path / "user.toml"
    user.write_text("[engine]\ndownload_workers = 8\n", encoding="utf-8")
    cfg = load_config(
        file_path=user,
        env={"PIXALL_ENGINE__DOWNLOAD_WORKERS": "16"},
        overrides={"engine": {"download_workers": 32}},
    )
    assert cfg["engine"]["download_workers"] == 32


def test_find_user_config_cwd(tmp_path: Path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    (tmp_path / "pixall.toml").write_text("[engine]\ndownload_workers = 4\n", encoding="utf-8")
    found = find_user_config(env={})
    assert found is not None and found.name == "pixall.toml"


def test_deep_merge_nested():
    out = _deep_merge({"a": {"b": 1, "c": 2}}, {"a": {"b": 3}, "d": 4})
    assert out == {"a": {"b": 3, "c": 2}, "d": 4}


def test_config_json_serializable(tmp_path: Path):
    cfg = load_config(file_path=tmp_path / "none.toml", env={})
    json.dumps(cfg)  # 不抛即可
