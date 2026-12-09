"""把详情页补到的字段合并回 jobs.jsonl（按 job_key 幂等更新）。

用法：
    python enrich.py --home <数据根> --in <patches.json>

patches.json 形如：
    [{"job_key": "boss:xxx", "salary_text": "20-40K·15薪",
      "address_text": "A 市 B 区某科技园 3 层", "publish_time": "",
      "company_tags": {"industry": "互联网", "scale": "1000-9999人",
                       "funding": "D轮及以上", "founded": "2011-02-25"}}]
"""

import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_home, load_json, load_rows, parse_salary, save_json, write_jsonl, nowstamp  # noqa: E402

MERGE_TOP = ("salary_text", "address_text", "publish_time", "district", "city", "jd_text", "publisher_type")


def apply_patch(job, patch):
    for field in MERGE_TOP:
        value = patch.get(field)
        if value:
            job[field] = value

    tags = patch.get("company_tags") or {}
    if tags:
        merged = dict(job.get("company_tags") or {})
        for key, value in tags.items():
            if value:
                merged[key] = value
        job["company_tags"] = merged

    if patch.get("salary_text"):
        salary = parse_salary(patch["salary_text"])
        for field in ("salary_min", "salary_max", "salary_months", "salary_type"):
            if salary.get(field):
                job[field] = salary[field]

    job["enriched_at"] = nowstamp()
    return job


def main():
    parser = argparse.ArgumentParser(description="合并详情页字段")
    parser.add_argument("--home")
    parser.add_argument("--jobs")
    parser.add_argument("--in", dest="infile", required=True)
    parser.add_argument("--out")
    args = parser.parse_args()

    home = data_home(args.home)
    jobs_path = args.jobs or os.path.join(home, "jobs.jsonl")
    patches = load_json(args.infile, [])
    rows = load_rows(jobs_path)

    index = {row.get("job_key"): row for row in rows}
    hit, miss = 0, []
    for patch in patches:
        key = patch.get("job_key")
        row = index.get(key)
        if not row:
            miss.append(key)
            continue
        apply_patch(row, patch)
        hit += 1

    out = args.out or jobs_path
    write_jsonl(out, rows)
    print(json.dumps({"jobs": jobs_path, "patched": hit, "missed": miss, "total": len(rows)},
                     ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
