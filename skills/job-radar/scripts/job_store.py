"""岗位库维护：入库去重、增量识别、状态与变化追踪。

子命令：
    upsert     合并本轮抓取的岗位（自动补薪资/经验字段、识别涨薪与重新挂出）
    summary    输出新增/涨薪/重新挂出/下线统计
    mark-gone  把连续多轮未命中的岗位标记为 gone
    list       按状态列出岗位

示例：
    python job_store.py upsert --db <home>/jobs.jsonl --in new_jobs.jsonl
    python job_store.py summary --db <home>/jobs.jsonl --since 2026-12-05
"""

import argparse
import json
import os
import re
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (  # noqa: E402
    days_since, data_home, fingerprint, load_rows, parse_exp, parse_salary,
    read_jsonl, today_str, write_jsonl,
)

TITLE_NOISE = re.compile(r"[（(].*?[)）]|[\s/·\-]+")


def norm_key(text):
    if not text:
        return ""
    return TITLE_NOISE.sub("", str(text)).lower()


def normalize_job(job, run_date):
    """补齐派生字段，返回规整后的岗位记录。"""
    for key in ("job_key", "title", "company", "city", "url"):
        job.setdefault(key, "")

    if not job["job_key"]:
        site = job.get("site") or "manual"
        fp = job.get("fingerprint") or fingerprint(job)
        job["job_key"] = f"{site}:{fp}"

    job["fingerprint"] = job.get("fingerprint") or fingerprint(job)

    salary = parse_salary(job.get("salary_text"))
    for field in ("salary_min", "salary_max", "salary_months", "salary_type"):
        if not job.get(field):
            job[field] = salary[field]

    if job.get("exp_min") is None:
        exp_min, exp_max = parse_exp(job.get("exp_req"))
        job["exp_min"], job["exp_max"] = exp_min, exp_max

    job.setdefault("skills", [])
    job.setdefault("risk_flags", [])
    job.setdefault("publisher_type", "hr")
    job.setdefault("status", "active")
    job.setdefault("first_seen", run_date)
    job["last_seen"] = run_date
    return job


def cross_site_marks(rows):
    groups = {}
    for row in rows:
        key = (norm_key(row.get("title")), norm_key(row.get("company")), row.get("city") or "")
        groups.setdefault(key, []).append(row)

    for key, items in groups.items():
        if len(items) < 2:
            continue
        sites = {item.get("site") for item in items}
        if len(sites) < 2 or ("" in sites):
            continue
        for item in items:
            item["site"] = "+".join(sorted(sites))
            flags = item.setdefault("risk_flags", [])
            if "多平台同招" not in flags:
                flags.append("多平台同招")


def cmd_upsert(args):
    db = args.db or os.path.join(data_home(args.home), "jobs.jsonl")
    run_date = args.date or today_str()
    incoming = load_rows(args.input)
    existing = {row.get("job_key"): row for row in read_jsonl(db)}

    added, updated, reactivated, salary_up = [], [], [], []

    for raw in incoming:
        job = normalize_job(dict(raw), run_date)
        key = job["job_key"]
        old = existing.get(key)

        if not old:
            job["salary_history"] = (
                [{"date": run_date, "text": job.get("salary_text") or ""}]
                if job.get("salary_text") else []
            )
            existing[key] = job
            added.append(job)
            continue

        was_gone = old.get("status") == "gone"
        old_text = old.get("salary_text") or ""
        new_text = job.get("salary_text") or ""

        for field, value in job.items():
            if value in (None, "", [], {}):
                continue
            if field in ("first_seen", "salary_history", "status"):
                continue
            old[field] = value

        old["last_seen"] = run_date
        old["status"] = "active"
        old["first_seen"] = old.get("first_seen") or job["first_seen"]

        if new_text and new_text != old_text:
            history = old.setdefault("salary_history", [])
            history.append({"date": run_date, "text": new_text})
            old_min, new_min = parse_salary(old_text).get("salary_min"), job.get("salary_min")
            if new_min and old_min and new_min > old_min:
                salary_up.append({
                    "job_key": key,
                    "title": old.get("title"),
                    "company": old.get("company"),
                    "from": old_text,
                    "to": new_text,
                })

        if was_gone:
            reactivated.append({"job_key": key, "title": old.get("title"), "company": old.get("company")})
        else:
            updated.append({"job_key": key, "title": old.get("title")})

    rows = list(existing.values())
    if not args.no_cross_site:
        cross_site_marks(rows)
    write_jsonl(db, rows)

    summary = {
        "db": db,
        "run_date": run_date,
        "total": len(rows),
        "incoming": len(incoming),
        "added": len(added),
        "updated": len(updated),
        "reactivated": len(reactivated),
        "salary_up": len(salary_up),
        "added_items": [
            {"job_key": j["job_key"], "title": j.get("title"), "company": j.get("company"),
             "salary": j.get("salary_text"), "city": j.get("city")}
            for j in added
        ],
        "salary_up_items": salary_up,
        "reactivated_items": reactivated,
    }
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(summary, fh, ensure_ascii=False, indent=2)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def cmd_summary(args):
    db = args.db or os.path.join(data_home(args.home), "jobs.jsonl")
    rows = read_jsonl(db)
    since = args.since or today_str()
    new_rows = [r for r in rows if (r.get("first_seen") or "") >= since]
    gone_rows = [r for r in rows if r.get("status") == "gone"]
    changed = [
        r for r in rows
        if len(r.get("salary_history") or []) > 1
        and (r["salary_history"][-1].get("date") or "") >= since
    ]
    stale = [
        r for r in rows
        if r.get("status") == "active" and (days_since(r.get("publish_time")) or 0) > 60
    ]
    summary = {
        "total": len(rows),
        "active": len([r for r in rows if r.get("status") != "gone"]),
        "new": len(new_rows),
        "salary_changed": len(changed),
        "gone": len(gone_rows),
        "long_posting": len(stale),
        "new_items": [{"job_key": r["job_key"], "title": r.get("title"), "company": r.get("company")} for r in new_rows],
        "changed_items": [
            {"job_key": r["job_key"], "title": r.get("title"),
             "from": r["salary_history"][-2].get("text"), "to": r["salary_history"][-1].get("text")}
            for r in changed
        ],
        "gone_items": [{"job_key": r["job_key"], "title": r.get("title")} for r in gone_rows],
    }
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return summary


def cmd_mark_gone(args):
    db = args.db or os.path.join(data_home(args.home), "jobs.jsonl")
    rows = read_jsonl(db)
    ref = args.date or today_str()
    marked = []
    ref_date = date.fromisoformat(ref)
    for row in rows:
        if row.get("status") == "gone":
            continue
        gap = days_since(row.get("last_seen"), ref=ref_date)
        if gap is None:
            continue
        if gap >= args.days:
            row["status"] = "gone"
            marked.append({"job_key": row["job_key"], "title": row.get("title")})
    write_jsonl(db, rows)
    print(json.dumps({"marked_gone": len(marked), "items": marked}, ensure_ascii=False, indent=2))
    return marked


def cmd_list(args):
    db = args.db or os.path.join(data_home(args.home), "jobs.jsonl")
    rows = read_jsonl(db)
    if args.status and args.status != "all":
        rows = [r for r in rows if r.get("status", "active") == args.status]
    if args.site:
        rows = [r for r in rows if args.site in (r.get("site") or "")]
    rows = rows[: args.limit]
    print(json.dumps(rows, ensure_ascii=False, indent=2))
    return rows


def main():
    parser = argparse.ArgumentParser(description="岗位库维护")
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_up = sub.add_parser("upsert")
    p_up.add_argument("--home")
    p_up.add_argument("--db")
    p_up.add_argument("--in", dest="input", required=True)
    p_up.add_argument("--date")
    p_up.add_argument("--json-out")
    p_up.add_argument("--no-cross-site", action="store_true")
    p_up.set_defaults(func=cmd_upsert)

    p_sum = sub.add_parser("summary")
    p_sum.add_argument("--home")
    p_sum.add_argument("--db")
    p_sum.add_argument("--since")
    p_sum.set_defaults(func=cmd_summary)

    p_gone = sub.add_parser("mark-gone")
    p_gone.add_argument("--home")
    p_gone.add_argument("--db")
    p_gone.add_argument("--days", type=int, default=3)
    p_gone.add_argument("--date")
    p_gone.set_defaults(func=cmd_mark_gone)

    p_list = sub.add_parser("list")
    p_list.add_argument("--home")
    p_list.add_argument("--db")
    p_list.add_argument("--status", default="active")
    p_list.add_argument("--site")
    p_list.add_argument("--limit", type=int, default=50)
    p_list.set_defaults(func=cmd_list)

    args = parser.parse_args()
    args.func(args)


if __name__ == "__main__":
    main()
