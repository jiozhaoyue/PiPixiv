"""共享配置加载模块：读 config.json，解析相对路径。所有工具模块唯一依赖。"""
import json
import os

_REPO_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))


def load_config():
    """读唯一配置源 research/config.json，路径字段解析为绝对路径。"""
    cfg_path = os.path.join(_REPO_ROOT, "research", "config.json")
    with open(cfg_path, encoding="utf-8") as f:
        cfg = json.load(f)
    for key, val in cfg.get("paths", {}).items():
        cfg["paths"][key] = os.path.normpath(os.path.join(_REPO_ROOT, val))
    return cfg


def ensure_dirs(cfg):
    """确保输出目录存在。"""
    for key in ("raw_dir", "deep_dir"):
        os.makedirs(cfg["paths"][key], exist_ok=True)
