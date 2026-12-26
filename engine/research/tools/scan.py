"""模块1：GitHub 关键词搜索。输入 research/keywords.tsv（batch/keyword/outfile），输出 research/raw/<outfile>.json。已有结果自动跳过，可重复执行。"""
import csv
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I 隔离模式下脚本目录不在 sys.path
from pixall_config import load_config, ensure_dirs


def run_one(cfg, keyword, outfile):
    """执行单条关键词搜索并落盘；返回 'done' / 'skip' / 'fail'。"""
    raw_dir = cfg["paths"]["raw_dir"]
    out_path = os.path.join(raw_dir, f"{outfile}.json")
    if os.path.exists(out_path) and os.path.getsize(out_path) > 3:
        return "skip"
    gh = cfg["github"]
    cmd = [
        "gh", "search", "repos", keyword,
        "--sort", gh["sort"], "--limit", str(gh["limit"]),
        "--json", gh["fields"],
    ]
    print(f"SEARCH {keyword!r} -> {outfile}")
    result = subprocess.run(cmd, capture_output=True, text=True, encoding="utf-8", errors="replace")
    if result.returncode != 0:
        print(f"  FAIL: {result.stderr.strip()[:200]}")
        return "fail"
    with open(out_path, "w", encoding="utf-8") as f:
        f.write(result.stdout)
    time.sleep(gh["sleep_seconds"])
    return "done"


def main():
    cfg = load_config()
    ensure_dirs(cfg)
    keywords_path = cfg["paths"]["keywords_tsv"]
    batch_filter = sys.argv[1] if len(sys.argv) > 1 else None
    stats = {"done": 0, "skip": 0, "fail": 0}
    with open(keywords_path, encoding="utf-8") as f:
        for row in csv.DictReader(f, delimiter="\t"):
            if batch_filter and row["batch"] != batch_filter:
                continue
            outcome = run_one(cfg, row["keyword"].strip(), row["outfile"].strip())
            stats[outcome] += 1
    print(f"SCAN SUMMARY: {stats}")


if __name__ == "__main__":
    main()
