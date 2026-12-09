"""首次使用自检：判断该从引导的哪一步开始。

用法：
    python check_setup.py [--home <数据根目录>]

输出 JSON：has_intent / has_profile / missing / next_step
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_home, load_json  # noqa: E402


def intent_missing(hard, intent):
    missing = []
    soft = intent.get("soft") or {}
    if not (soft.get("target_family") or intent.get("search_terms")):
        missing.append("target_role")
    if not hard.get("cities") and not hard.get("cities_any"):
        missing.append("city")
    if not (hard.get("salary_floor_monthly") or hard.get("salary_floor_annual")):
        missing.append("salary")
    if not hard.get("commute_any") and not (hard.get("max_commute_km") or hard.get("max_commute_minutes")):
        missing.append("commute")
    if not hard.get("commute_any") and not (intent.get("home_base") or {}).get("text"):
        missing.append("home_base")
    return missing


def main():
    parser = argparse.ArgumentParser(description="求职雷达首次使用自检")
    parser.add_argument("--home")
    args = parser.parse_args()
    home = data_home(args.home)

    profile = load_json(os.path.join(home, "profile.json"))
    intent = load_json(os.path.join(home, "intent.json"))
    has_resume_text = os.path.exists(os.path.join(home, "raw", "resume.txt"))

    runs_dir = os.path.join(home, "runs")
    has_run = os.path.isdir(runs_dir) and any(
        name.endswith((".md", ".html")) for name in os.listdir(runs_dir)
    )

    hard = (intent or {}).get("hard") or {}
    missing = []
    if not intent:
        missing.append("intent")
    else:
        missing.extend(intent_missing(hard, intent))
    if not profile:
        missing.append("profile")

    if not intent:
        next_step, hint = "intake", "未建档：先自我介绍，再逐个问求职问题（目标岗位/年薪/城市/通勤/其他诉求）"
    elif missing:
        next_step, hint = "finish_intake", f"诉求信息不全：{missing}，先补齐再要简历"
    elif not has_run:
        next_step, hint = "first_run", "已建档：可以直接确认后跑第一轮"
    else:
        next_step, hint = "ready", "已建档且跑过：按需检索或做增量巡检"

    print(json.dumps({
        "home": home,
        "has_intent": bool(intent),
        "has_profile": bool(profile),
        "has_resume_text": has_resume_text,
        "has_run": has_run,
        "missing": missing,
        "next_step": next_step,
        "hint": hint,
    }, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
