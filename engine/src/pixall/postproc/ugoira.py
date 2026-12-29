"""Ugoira 转换（FR-N2）：ZIP 帧包 + delays → WebM/GIF/APNG/MP4。

FFmpeg concat demuxer + mkvmerge 时序思路（gallery-dl 先例）。
runner 可注入（测试用 fake runner 捕获命令行）；转换失败返回 False，不影响 ZIP。
"""

from __future__ import annotations

import json
import os
import shutil
import tempfile
import zipfile


def build_concat_file(frames_dir: str, delays_ms: list[int], count: int) -> str:
    """生成 ffmpeg concat 清单：每帧按 delays 交错时长。"""
    lines = []
    for i in range(count):
        ext = _frame_ext(frames_dir, i)
        dur = (delays_ms[i] if i < len(delays_ms) else delays_ms[-1] if delays_ms else 100) / 1000.0
        lines.append(f"file '{i:06d}{ext}'")
        lines.append(f"duration {dur:.3f}")
    path = os.path.join(frames_dir, "concat.txt")
    with open(path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    return path


def _frame_ext(frames_dir: str, index: int) -> str:
    for ext in (".jpg", ".jpeg", ".png", ".gif", ".bmp"):
        if os.path.exists(os.path.join(frames_dir, f"{index:06d}{ext}")):
            return ext
    return ".jpg"


def build_ffmpeg_args(
    ffmpeg_bin: str, concat_path: str, out_path: str, fmt: str, frames_dir: str
) -> list[str]:
    """按输出格式构造 ffmpeg 参数（三种主流格式与 gallery-dl/PixivUtil2 对齐）。"""
    out_map = {
        "webm": ["-c:v", "libvpx-vp9", "-b:v", "2M", "-an"],
        "mp4": ["-c:v", "libx264", "-pix_fmt", "yuv420p", "-an"],
        "gif": ["-vf", "fps=30", "-loop", "0"],
        "apng": ["-plays", "0"],
        "webp": ["-vf", "fps=30", "-loop", "0"],
    }
    if fmt not in out_map:
        raise ValueError(f"unknown ugoira format: {fmt}")
    return [ffmpeg_bin, "-f", "concat", "-safe", "0", "-i", concat_path, *out_map[fmt], "-y", out_path]


def convert(
    zip_path: str,
    delays_ms: list[int],
    out_path: str,
    *,
    fmt: str = "webm",
    ffmpeg_bin: str = "ffmpeg",
    runner=None,
) -> bool:
    """主入口：解压 → concat 清单 → 调 runner（默认 subprocess ffmpeg）→ 清理。

    runner: (args: list[str]) -> int（返回 0 视为成功）；可注入测试。
    """
    if fmt == "none":
        return True
    if runner is None:
        import subprocess

        def runner(args: list[str]) -> int:
            return subprocess.run(args, check=False).returncode

    with tempfile.TemporaryDirectory() as td:
        with zipfile.ZipFile(zip_path) as z:
            z.extractall(td)
        count = len([n for n in os.listdir(td) if not n.endswith(".txt") and not n.endswith(".json")])
        if count == 0:
            return False
        concat = build_concat_file(td, delays_ms, count)
        args = build_ffmpeg_args(ffmpeg_bin, concat, out_path, fmt, td)
        return runner(args) == 0


def load_delays(ugoira_meta: dict) -> list[int]:
    """从 ugoira 元数据提取 delays（兼容 pixiv delays 数组或 frames 结构）。"""
    if "delays" in ugoira_meta:
        return [int(d) for d in ugoira_meta["delays"]]
    frames = ugoira_meta.get("frames") or []
    return [int(f.get("delay", 100)) for f in frames]


def cleanup_zip(zips_dir: str, *, keep: bool = True) -> None:
    """ZIP 永存纪律：默认保留；显式 allow 删除时才清。"""
    if keep:
        return
    shutil.rmtree(zips_dir, ignore_errors=True)


_ = json  # 占位导入保持（meta 文件可能是 json）
