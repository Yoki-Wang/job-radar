#!/usr/bin/env python3
"""把 skills/job-radar 与 platforms/* 组装成各平台可上传/可分发的 zip。

产物（dist/）：
    job-radar-skill.zip            通用单技能包（SKILL.md 在 job-radar/ 根下）
    job-radar-workbuddy-expert.zip WorkBuddy 专家包
    job-radar-doubao-expert.zip    豆包工作专家包
    job-radar-qwen-plugin.zip      千问办公插件包

用法：python tools/build.py [--out dist]
"""

from __future__ import annotations

import argparse
import json
import shutil
import sys
import zipfile
from pathlib import Path

# 输出统一走 UTF-8，理由同 install.py：Windows 重定向到管道时默认系统代码页会崩。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / "skills" / "job-radar"
PLATFORMS = ROOT / "platforms"

SKIP_DIRS = {"__pycache__", ".pytest_cache", ".DS_Store"}
SKIP_SUFFIX = {".pyc", ".pyo"}


def iter_files(base: Path):
    for p in sorted(base.rglob("*")):
        if p.is_dir():
            continue
        if any(part in SKIP_DIRS for part in p.parts):
            continue
        if p.suffix in SKIP_SUFFIX:
            continue
        yield p


def add_tree(zf: zipfile.ZipFile, src: Path, prefix: str) -> int:
    n = 0
    for f in iter_files(src):
        arc = f"{prefix}/{f.relative_to(src).as_posix()}"
        zf.write(f, arc)
        n += 1
    return n


def build_skill(out: Path) -> Path:
    target = out / "job-radar-skill.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        add_tree(zf, SKILL, "job-radar")
    return target


def build_expert(out: Path, platform: str, manifest: Path, name: str) -> Path:
    target = out / name
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest, f"job-radar/{manifest.relative_to(PLATFORMS / platform).as_posix()}")
        add_tree(zf, PLATFORMS / platform / "agents", "job-radar/agents")
        add_tree(zf, PLATFORMS / platform / "avatars", "job-radar/avatars")
        add_tree(zf, SKILL, "job-radar/skills/job-radar")
    return target


def build_qwen(out: Path) -> Path:
    target = out / "job-radar-qwen-plugin.zip"
    manifest = PLATFORMS / "qwen" / ".qwenwork-plugin" / "plugin.json"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.write(manifest, "job-radar/.qwenwork-plugin/plugin.json")
        add_tree(zf, SKILL, "job-radar/skills/job-radar")
    return target


def validate() -> None:
    """打包前自检：manifest 可解析、技能必需文件齐全、SKILL.md 有 name/description。"""
    problems = []
    manifests = [
        PLATFORMS / "workbuddy" / ".codebuddy-plugin" / "plugin.json",
        PLATFORMS / "doubao" / "plugin.json",
        PLATFORMS / "qwen" / ".qwenwork-plugin" / "plugin.json",
    ]
    for m in manifests:
        try:
            json.loads(m.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            problems.append(f"{m.relative_to(ROOT)} 解析失败：{exc}")

    for name in ["SKILL.md", "references/company-review.md", "scripts/check_setup.py"]:
        if not (SKILL / name).exists():
            problems.append(f"缺少 skills/job-radar/{name}")

    skill_md = (SKILL / "SKILL.md").read_text(encoding="utf-8")
    if not skill_md.startswith("---"):
        problems.append("SKILL.md 缺少 YAML frontmatter")
    for key in ("name:", "description:"):
        if key not in skill_md.split("---")[1]:
            problems.append(f"SKILL.md frontmatter 缺少 {key}")

    if problems:
        print("打包前自检未通过：", file=sys.stderr)
        for p in problems:
            print("  - " + p, file=sys.stderr)
        raise SystemExit(1)


def main() -> int:
    ap = argparse.ArgumentParser(description="组装 job-radar 各平台安装包")
    ap.add_argument("--out", default="dist", help="输出目录，默认 dist/")
    args = ap.parse_args()

    validate()
    out = Path(args.out)
    if not out.is_absolute():
        out = ROOT / out
    out.mkdir(parents=True, exist_ok=True)
    for old in out.glob("job-radar*.zip"):
        old.unlink()

    built = [
        build_skill(out),
        build_expert(out, "workbuddy", PLATFORMS / "workbuddy" / ".codebuddy-plugin" / "plugin.json",
                     "job-radar-workbuddy-expert.zip"),
        build_expert(out, "doubao", PLATFORMS / "doubao" / "plugin.json",
                     "job-radar-doubao-expert.zip"),
        build_qwen(out),
    ]

    print("已生成：")
    for p in built:
        size = p.stat().st_size / 1024
        print(f"  {p.relative_to(ROOT)}  ({size:.1f} KB)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
