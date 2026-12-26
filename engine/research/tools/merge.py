"""模块3：登记册合并。输入 research/raw/*.json + config.json 规则，输出 registry.json + registry.md。可重复执行。"""
import glob
import json
import os
import re
import sys
from collections import Counter
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))  # -I 隔离模式下脚本目录不在 sys.path
from pixall_config import load_config, ensure_dirs


def is_relevant(cfg, full_name, desc, outfile_stem):
    """相关性判定：正则命中全名/描述，或属于 topic 查询结果。"""
    if re.search(cfg["relevance_regex"], full_name, re.I):
        return True
    if re.search(cfg["relevance_regex"], desc or "", re.I):
        return True
    return outfile_stem in set(cfg["topic_files"])


def categorize(cfg, full_name, desc):
    """按 config.json 的 category_rules 顺序匹配第一个命中的分类。"""
    text = f"{full_name} {desc or ''}".lower()
    for rule in cfg["category_rules"]:
        if re.search(rule["regex"], text, re.I):
            return rule["cat"]
    return cfg["default_category"]


def load_and_merge(cfg):
    """读全部 raw JSON -> 去重 -> 过滤 -> 分类。返回按星数降序的仓库列表。"""
    raw_dir = cfg["paths"]["raw_dir"]
    repos = {}
    for path in sorted(glob.glob(os.path.join(raw_dir, "*.json"))):
        stem = os.path.splitext(os.path.basename(path))[0]
        try:
            with open(path, encoding="utf-8") as f:
                data = json.load(f)
        except Exception as e:
            print(f"BAD JSON {path}: {e}", file=sys.stderr)
            continue
        if not isinstance(data, list):
            continue
        for r in data:
            fn = r.get("fullName")
            if not fn:
                continue
            desc = (r.get("description") or "").strip()
            if not is_relevant(cfg, fn, desc, stem):
                continue
            if fn in repos:
                old = repos[fn]
                if stem not in old["matched"]:
                    old["matched"].append(stem)
                if r.get("stargazersCount", 0) > old["stars"]:
                    old["stars"] = r["stargazersCount"]
            else:
                repos[fn] = {
                    "fullName": fn,
                    "stars": r.get("stargazersCount", 0),
                    "lang": r.get("language") or "",
                    "desc": desc,
                    "updatedAt": (r.get("updatedAt") or "")[:10],
                    "archived": bool(r.get("isArchived")),
                    "fork": bool(r.get("isFork")),
                    "matched": [stem],
                    "cat": categorize(cfg, fn, desc),
                }
    return sorted(repos.values(), key=lambda x: (-x["stars"], x["fullName"]))


def write_outputs(cfg, all_repos):
    cats = Counter(r["cat"] for r in all_repos)
    langs = Counter(r["lang"] for r in all_repos)
    with open(cfg["paths"]["registry_json"], "w", encoding="utf-8") as f:
        json.dump(all_repos, f, ensure_ascii=False, indent=1)
    lines = [
        "# PixivALL GitHub 登记册（机器扫描版）", "",
        f"生成: {datetime.now().strftime('%Y-%m-%d %H:%M')} | 收录仓库: {len(all_repos)}", "",
        f"分类统计: {dict(cats.most_common())}", "",
        f"语言统计 Top10: {dict(langs.most_common(10))}", "",
    ]
    current = None
    for r in all_repos:
        if r["cat"] != current:
            current = r["cat"]
            lines.append(f"\n## 分类: {current}（{cats[current]} 个）\n")
            lines.append("| 仓库 | Stars | 语言 | 最近更新 | 状态 | 描述 |")
            lines.append("|------|-------|------|----------|------|------|")
        flag = "archived" if r["archived"] else ("fork" if r["fork"] else "")
        desc = r["desc"].replace("|", "\\|")[:160]
        lines.append(f"| [{r['fullName']}](https://github.com/{r['fullName']}) | {r['stars']} | {r['lang']} | {r['updatedAt']} | {flag} | {desc} |")
    with open(cfg["paths"]["registry_md"], "w", encoding="utf-8") as f:
        f.write("\n".join(lines))
    print(f"OK: {len(all_repos)} repos -> registry.md")
    print("cats:", dict(cats.most_common()))


def main():
    cfg = load_config()
    ensure_dirs(cfg)
    write_outputs(cfg, load_and_merge(cfg))


if __name__ == "__main__":
    main()
