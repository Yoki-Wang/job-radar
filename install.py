#!/usr/bin/env python3
"""job-radar 一键安装器（跨平台，纯标准库）。

用法：
    python install.py                     # 自动检测已装平台并全部安装
    python install.py --platform workbuddy
    python install.py --platform all --force
    python install.py --list              # 只检测，不落盘
    python install.py --target-dir ~/my/skills
    python install.py --home ~/data/job-radar
    python install.py --uninstall

设计原则：只做「复制技能目录 + 建数据目录」两件事，不写注册表、不改系统配置、不联网。
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
from pathlib import Path

# 输出统一走 UTF-8：管道/重定向时 Windows 会用系统代码页（cp936、cp1252 等），
# 中文与 ▸ ✓ 之类的符号直接抛 UnicodeEncodeError。与 skills/.../common.py 保持一致。
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

REPO_ROOT = Path(__file__).resolve().parent
SKILL_SRC = REPO_ROOT / "skills" / "job-radar"
DEFAULT_HOME = Path.home() / ".job-radar"

# 平台 → 技能安装目录（用户级）
PLATFORMS = {
    "workbuddy": {
        "label": "WorkBuddy",
        "skills_dir": Path.home() / ".workbuddy" / "skills",
        "detect": [Path.home() / ".workbuddy"],
        "tail": [
            "重启 WorkBuddy，在左侧「技能」里应能看到 job-radar。",
            "直接说「帮我找工作」或「你好」即可触发。",
        ],
    },
    "qwen": {
        "label": "千问办公",
        "skills_dir": Path.home() / ".qwenworkcn" / "skills",
        "detect": [Path.home() / ".qwenworkcn"],
        "tail": [
            "重启千问办公，在「技能」页确认 job-radar 已启用。",
            "直接说「帮我找工作」或「你好」即可触发。",
            "想用插件（而非技能）安装时，改用 dist/job-radar-qwen-plugin.zip。",
        ],
    },
    "doubao": {
        "label": "豆包工作",
        "skills_dir": Path.home() / ".doubaowork" / "skills",
        "detect": [Path.home() / ".doubaowork", Path(os.environ.get("APPDATA", "")) / "DoubaoWork"],
        "tail": [
            "重启豆包工作后确认技能已加载。",
            "部分版本只支持在插件页上传 zip：用 dist/job-radar-doubao-expert.zip。",
        ],
    },
}

GREEN, YELLOW, RED, DIM, RESET = "\033[32m", "\033[33m", "\033[31m", "\033[2m", "\033[0m"
USE_COLOR = False


def say(msg: str = "", color: str = "") -> None:
    if color and USE_COLOR:
        print(color + msg + RESET)
    else:
        print(msg)


def detect() -> list[str]:
    found = []
    for key, meta in PLATFORMS.items():
        if any(p.exists() for p in meta["detect"]):
            found.append(key)
    return found


def install_one(key: str, force: bool, dry_run: bool, home: Path) -> bool:
    meta = PLATFORMS[key]
    dest_root = meta["skills_dir"]
    dest = dest_root / "job-radar"

    say(f"\n▸ {meta['label']}")
    say(f"  来源  {SKILL_SRC}")
    say(f"  目标  {dest}")

    if dry_run:
        say("  [dry-run] 未写入", YELLOW)
        return True

    if dest.exists():
        if not force:
            say("  已存在同名技能，跳过（要覆盖请加 --force）", YELLOW)
            return False
        backup = dest.with_name("job-radar.bak")
        if backup.exists():
            shutil.rmtree(backup)
        shutil.move(str(dest), str(backup))
        say(f"  已备份旧版本 → {backup.name}", DIM)

    dest_root.mkdir(parents=True, exist_ok=True)
    shutil.copytree(SKILL_SRC, dest)
    # 清理可能的 __pycache__，保持安装目录干净
    for pyc in dest.rglob("__pycache__"):
        shutil.rmtree(pyc, ignore_errors=True)

    home.mkdir(parents=True, exist_ok=True)
    (home / "runs").mkdir(exist_ok=True)

    say("  已安装", GREEN)
    for line in meta["tail"]:
        say(f"  · {line}", DIM)
    return True


def uninstall(key: str, dry_run: bool) -> bool:
    dest = PLATFORMS[key]["skills_dir"] / "job-radar"
    if not dest.exists():
        say(f"  {PLATFORMS[key]['label']}：未安装，无需删除", DIM)
        return False
    if dry_run:
        say(f"  [dry-run] 将删除 {dest}", YELLOW)
        return True
    shutil.rmtree(dest)
    say(f"  {PLATFORMS[key]['label']}：已删除 {dest}", GREEN)
    return True


def main() -> int:
    parser = argparse.ArgumentParser(
        description="job-radar 一键安装器",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="示例：python install.py --platform workbuddy",
    )
    parser.add_argument("--platform", "-p", default="auto",
                        choices=["auto", "all", "workbuddy", "qwen", "doubao"], help="目标平台，默认 auto 自动检测")
    parser.add_argument("--target-dir", default=None, help="自定义技能安装目录（落盘为 <target-dir>/job-radar）")
    parser.add_argument("--home", default=None, help="数据目录，默认 ~/.job-radar")
    parser.add_argument("--force", action="store_true", help="已存在时覆盖（旧版备份为 job-radar.bak）")
    parser.add_argument("--dry-run", action="store_true", help="只显示将做什么，不落盘")
    parser.add_argument("--uninstall", action="store_true", help="删除已安装的技能目录（不动数据）")
    parser.add_argument("--list", action="store_true", help="只检测平台与安装状态")
    args = parser.parse_args()

    global USE_COLOR
    USE_COLOR = sys.stdout.isatty() and os.environ.get("NO_COLOR") is None
    say("求职雷达 Job Radar · 安装器", "")
    say("=" * 46)

    if not SKILL_SRC.exists():
        say(f"找不到技能源目录：{SKILL_SRC}", RED)
        say("请在仓库根目录运行本脚本。", DIM)
        return 2

    home = Path(os.path.expanduser(args.home)) if args.home else DEFAULT_HOME

    if args.list:
        say("\n平台检测：")
        for key, meta in PLATFORMS.items():
            mark = "已安装" if (meta["skills_dir"] / "job-radar").exists() else "未安装"
            hit = "检测到" if any(p.exists() for p in meta["detect"]) else "未检测到"
            say(f"  {meta['label']:<10} {hit:<6} {mark}  {meta['skills_dir']}")
        say(f"\n数据目录：{home}（{'存在' if home.exists() else '尚未创建'}）")
        return 0

    if args.target_dir:
        target = Path(os.path.expanduser(args.target_dir)).expanduser()
        dest = target / "job-radar"
        say(f"\n▸ 自定义目录\n  目标  {dest}")
        if args.dry_run:
            say("  [dry-run] 未写入", YELLOW)
            return 0
        if dest.exists() and not args.force:
            say("  已存在，跳过（加 --force 覆盖）", YELLOW)
        else:
            if dest.exists():
                shutil.rmtree(dest)
            target.mkdir(parents=True, exist_ok=True)
            shutil.copytree(SKILL_SRC, dest)
            say("  已安装", GREEN)
        home.mkdir(parents=True, exist_ok=True)
        return 0

    if args.platform in ("auto", "all"):
        targets = list(PLATFORMS) if args.platform == "all" else detect()
        if not targets:
            say("\n没有检测到任何已知平台。可以：", YELLOW)
            say("  1) 用 --platform all 全部安装；")
            say("  2) 用 --target-dir 指定您所用客户端的技能目录；")
            say("  3) 在插件页上传 dist/ 里的 zip。")
            return 1
    else:
        targets = [args.platform]

    if args.uninstall:
        say("\n卸载：")
        for key in targets:
            uninstall(key, args.dry_run)
        return 0

    ok = 0
    for key in targets:
        if install_one(key, args.force, args.dry_run, home):
            ok += 1

    say("\n" + "=" * 46)
    say(f"完成：{ok}/{len(targets)} 个平台", GREEN if ok else YELLOW)
    say(f"数据目录：{home}")
    if not args.dry_run and home.exists():
        say("首次使用会自动生成 profile.json / intent.json 等本地文件，全部明文，可随时删除。", DIM)
    say("\n下一步：打开客户端，说「你好」或「帮我找工作」。", "")
    say("依赖：Python 3.9+；解析 PDF/Word 简历时按需安装 pypdf / python-docx。", DIM)
    return 0


if __name__ == "__main__":
    sys.exit(main())
