"""通勤测算：先用直线距离粗筛，再交给地图能力精算。

两种用法：

1) 生成待精算清单（粗筛 + 回填估算值）
    python commute.py plan --jobs <home>/jobs.jsonl --intent <home>/intent.json \
        --scored <home>/scored.json --limit 15 --out <home>/commute_todo.json

2) 回填地图精算结果
    python commute.py apply --jobs <home>/jobs.jsonl --resolved <home>/commute_result.json

commute_result.json 格式：[{"job_key":"boss:xxx","minutes":32}] 或 {"boss:xxx":32}
地图精算由 Agent 在浏览器/地图工具中完成，本脚本只消费结果。
"""

import argparse
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_home, load_json, load_rows, save_json, write_jsonl  # noqa: E402

# 粗略折算：线性距离 → 分钟（含绕行与等待），仅用于粗筛排序，不作为最终通勤值
MIN_PER_KM = {"transit": 3.4, "driving": 2.2, "cycling": 4.8, "walking": 12.5}
FIXED_OVERHEAD = {"transit": 12, "driving": 8, "cycling": 3, "walking": 2}


def haversine_km(lat1, lon1, lat2, lon2):
    radius = 6371.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi = math.radians(lat2 - lat1)
    dlambda = math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dlambda / 2) ** 2
    return 2 * radius * math.asin(math.sqrt(a))


def dest_text_of(job):
    city = job.get("city") or ""
    district = job.get("district") or ""
    addr = job.get("address_text") or ""
    if addr:
        if city and city not in addr:
            return city + addr
        return addr
    if district:
        return city + district
    return job.get("company") or job.get("title") or ""


def estimate_minutes(distance_km, mode):
    factor = MIN_PER_KM.get(mode, 3.4)
    overhead = FIXED_OVERHEAD.get(mode, 12)
    return round(distance_km * factor + overhead)


def cmd_plan(args):
    home = data_home(args.home)
    jobs_path = args.jobs or os.path.join(home, "jobs.jsonl")
    rows = load_rows(jobs_path)
    intent = load_json(args.intent or os.path.join(home, "intent.json"), {}) or {}
    hard = intent.get("hard") or {}
    mode = hard.get("commute_mode") or "transit"
    base = intent.get("home_base") or {}
    limit = args.limit

    if args.scored and os.path.exists(args.scored):
        scored = load_json(args.scored, {}) or {}
        keys = [j.get("job_key") for j in (scored.get("jobs") or [])[:limit]]
        rows = [r for r in rows if r.get("job_key") in keys] or rows[:limit]
    else:
        rows = [r for r in rows if r.get("status", "active") != "gone"][:limit]

    home_lat, home_lng = base.get("lat"), base.get("lng")
    todo, estimated = [], 0

    for row in rows:
        if row.get("commute_minutes"):
            continue
        lat, lng = row.get("lat"), row.get("lng")
        if home_lat and home_lng and lat and lng:
            minutes = estimate_minutes(haversine_km(home_lat, home_lng, lat, lng), mode)
            row["commute_est_minutes"] = minutes
            row["commute_source"] = "haversine"
            estimated += 1
            continue
        todo.append({
            "job_key": row.get("job_key"),
            "title": row.get("title"),
            "company": row.get("company"),
            "origin": base.get("text") or "",
            "destination": dest_text_of(row),
            "mode": mode,
        })

    write_jsonl(jobs_path, merge_back(jobs_path, rows))
    out = args.out or os.path.join(home, "commute_todo.json")
    save_json(out, todo)

    print(json.dumps({
        "mode": mode,
        "origin": base.get("text"),
        "estimated": estimated,
        "todo": len(todo),
        "todo_out": out,
    }, ensure_ascii=False, indent=2))
    if todo:
        print("\n需要用地图能力精算（起终点）：")
        for item in todo[:10]:
            print(f"  - {item['job_key']}　{item['origin']} → {item['destination']}")


def merge_back(jobs_path, updated_rows):
    """把 commute 字段合并回原库，保留其他行。"""
    base_rows = load_rows(jobs_path)
    by_key = {r.get("job_key"): r for r in base_rows}
    for row in updated_rows:
        key = row.get("job_key")
        if key in by_key:
            for field in ("commute_minutes", "commute_est_minutes", "commute_source"):
                if row.get(field):
                    by_key[key][field] = row[field]
    return list(by_key.values())


def cmd_apply(args):
    home = data_home(args.home)
    jobs_path = args.jobs or os.path.join(home, "jobs.jsonl")
    payload = load_json(args.resolved)
    if isinstance(payload, dict):
        items = [{"job_key": k, "minutes": v} for k, v in payload.items()]
    else:
        items = payload or []

    rows = load_rows(jobs_path)
    by_key = {r.get("job_key"): r for r in rows}
    applied = []
    for item in items:
        key = item.get("job_key")
        minutes = item.get("minutes")
        if not key or not minutes:
            continue
        row = by_key.get(key)
        if not row:
            continue
        row["commute_minutes"] = int(minutes)
        row["commute_source"] = "route"
        applied.append({"job_key": key, "minutes": int(minutes)})

    write_jsonl(jobs_path, rows)
    print(json.dumps({"applied": len(applied), "items": applied}, ensure_ascii=False, indent=2))


def main():
    parser = argparse.ArgumentParser(description="通勤测算")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_plan = sub.add_parser("plan")
    p_plan.add_argument("--home")
    p_plan.add_argument("--jobs")
    p_plan.add_argument("--intent")
    p_plan.add_argument("--scored")
    p_plan.add_argument("--limit", type=int, default=15)
    p_plan.add_argument("--out")
    p_plan.set_defaults(func=cmd_plan)

    p_apply = sub.add_parser("apply")
    p_apply.add_argument("--home")
    p_apply.add_argument("--jobs")
    p_apply.add_argument("--resolved", required=True)
    p_apply.set_defaults(func=cmd_apply)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
