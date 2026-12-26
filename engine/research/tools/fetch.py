"""模块2：仓库深挖。输入 research/targets.txt（每行一个 owner/repo），输出 research/deep/<owner_repo>.txt（元数据+README头部）。已有自动跳过。"""
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I 隔离模式下脚本目录不在 sys.path
from pixall_config import load_config, ensure_dirs

README_LIMIT = 9000


def fetch_one(repo, out_path):
    """抓单个仓库元数据+README头部并落盘；返回 'done'/'fail'。"""
    print(f"FETCH {repo}")
    meta = subprocess.run(
        ["gh", "api", f"repos/{repo}",
         "--jq", "{full_name,description,stars:.stargazers_count,pushed_at,archived,topics,language,license:.license.spdx_id,homepage}"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    readme = subprocess.run(
        ["gh", "api", f"repos/{repo}/readme", "--jq", ".content"],
        capture_output=True, text=True, encoding="utf-8", errors="replace")
    if meta.returncode != 0:
        print(f"  FAIL: {meta.stderr.strip()[:200]}")
        return "fail"
    import base64
    try:
        readme_text = base64.b64decode(readme.stdout).decode("utf-8", errors="replace")[:README_LIMIT]
    except Exception:
        readme_text = ""
    with open(out_path, "w", encoding="utf-8") as f:
        f.write("===== META =====\n" + meta.stdout + "\n===== README (first %d chars) =====\n" % README_LIMIT + readme_text)
    time.sleep(2)
    return "done"


def main():
    cfg = load_config()
    ensure_dirs(cfg)
    targets_path = cfg["paths"]["targets_txt"]
    deep_dir = cfg["paths"]["deep_dir"]
    arg_filter = sys.argv[1] if len(sys.argv) > 1 else None
    done = fail = skip = 0
    with open(targets_path, encoding="utf-8") as f:
        for line in f:
            repo = line.strip()
            if not repo or repo.startswith("#"):
                continue
            if arg_filter and arg_filter not in repo:
                continue
            out_path = os.path.join(deep_dir, f"{repo.replace('/', '_')}.txt")
            if os.path.exists(out_path) and os.path.getsize(out_path) > 100:
                skip += 1
                continue
            outcome = fetch_one(repo, out_path)
            if outcome == "done":
                done += 1
            else:
                fail += 1
    print(f"FETCH SUMMARY: done={done} skip={skip} fail={fail}")


if __name__ == "__main__":
    main()
