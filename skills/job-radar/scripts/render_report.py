"""生成巡检日报（Markdown + HTML）。

用法：
    python render_report.py daily --home <home> \
        --scored <home>/scored.json --summary <home>/summary.json \
        [--status <home>/status.json] [--date 2026-12-05] [--top 15] [--no-html]

status.json（可选）：
    {"sites": {"boss": "正常", "liepin": "未启用"}, "login": "正常", "notes": "首次运行"}
"""

import argparse
import html
import os
import sys
from datetime import date

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import data_home, load_json, nowstamp  # noqa: E402

SKILL_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TEMPLATE = os.path.join(SKILL_DIR, "assets", "templates", "daily.html")


def commute_of(job):
    detail = (job.get("breakdown") or {}).get("commute") or {}
    state = detail.get("district_state")
    if state == "hit":
        return detail.get("job_district") or "区内"
    if state == "miss":
        return f"跨区·{detail.get('job_district') or ''}".rstrip("·")
    if state == "unknown":
        return "地址未核验"
    minutes = job.get("commute_minutes") or job.get("commute_est_minutes")
    if not minutes:
        return "-"
    suffix = "（估）" if job.get("commute_source") == "haversine" and not job.get("commute_minutes") else ""
    return f"{minutes}min{suffix}"


def one_liner(summary):
    new = summary.get("new") or summary.get("added") or 0
    up = summary.get("salary_changed") or summary.get("salary_up") or 0
    gone = summary.get("gone") or 0
    parts = []
    if new:
        parts.append(f"新增 {new} 条")
    if up:
        parts.append(f"涨薪 {up} 条")
    if gone:
        parts.append(f"下线 {gone} 条")
    if not parts:
        return "本轮没有新增或变化的岗位。"
    return "，".join(parts) + "。"


def suggestion(summary):
    if (summary.get("new") or summary.get("added") or 0) == 0:
        return ["连续无新增时，优先放宽通勤上限到 60 分钟", "增加 2 个岗位名同义词后再跑一轮", "确认登录态是否正常，未登录会大幅减少召回"]
    return ["优先跟进 80 分以上岗位，24 小时内投递", "对 65–79 分岗位先补简历关键词再投"]


def generate_markdown(scored, summary, status, run_date, top):
    jobs = (scored.get("jobs") or [])[:top]
    lines = [f"# 求职雷达 · {run_date}", ""]
    lines.append(f"## 一句话\n{one_liner(summary)}")
    lines.append("")

    new_items = summary.get("new_items") or summary.get("added_items") or []
    if jobs:
        lines.append("## 本轮推荐（按匹配分）")
        lines.append("| # | 岗位 | 公司 | 薪资 | 通勤 | 匹配 | 结论 | 链接 |")
        lines.append("|---|---|---|---|---|---|---|---|")
        for idx, job in enumerate(jobs, start=1):
            title = (job.get("title") or "").replace("|", "/")
            company = (job.get("company") or "").replace("|", "/")
            line = f"| {idx} | {title} | {company} | {job.get('salary_text') or '-'} | {commute_of(job)} | {job.get('score')} | {job.get('conclusion')} | {job.get('url') or '-'} |"
            lines.append(line)
        lines.append("")

    if new_items:
        lines.append("## 新增岗位")
        for item in new_items[:10]:
            lines.append(f"- {item.get('title')} · {item.get('company')}")
        lines.append("")

    changed = summary.get("changed_items") or summary.get("salary_up_items") or []
    if changed:
        lines.append("## 变化")
        for item in changed:
            lines.append(f"- {item.get('title')} 薪资 {item.get('from')} → {item.get('to')}")
        lines.append("")

    if scored.get("filtered"):
        lines.append(f"## 剔除 {len(scored['filtered'])} 条")
        reasons = (scored.get("summary") or {}).get("filter_reasons") or {}
        if reasons:
            lines.append("原因分布：" + "，".join(f"{k} {v}" for k, v in reasons.items()))
        lines.append("")

    lines.append("## 状态")
    sites = (status or {}).get("sites") or {}
    for name, state in sites.items():
        lines.append(f"- {name}：{state}")
    lines.append(f"- 登录态：{(status or {}).get('login', '未记录')}")
    lines.append(f"- 抓取时间：{(scored.get('generated_at') or nowstamp())}")
    if (status or {}).get("notes"):
        lines.append(f"- 备注：{status['notes']}")
    lines.append("")

    lines.append("## 建议")
    for tip in suggestion(summary):
        lines.append(f"- {tip}")
    lines.append("")
    lines.append("> 岗位信息以抓取时页面为准，薪资口径请与 HR 沟通确认。")
    return "\n".join(lines)


def generate_html(scored, summary, status, run_date, top):
    jobs = (scored.get("jobs") or [])[:top]
    esc = html.escape

    rows = []
    for idx, job in enumerate(jobs, start=1):
        conclusion = job.get("conclusion") or ""
        badge = {"投": "go", "观望": "wait", "不投": "no"}.get(conclusion, "wait")
        rows.append(
            "<tr>"
            f"<td class='rank'>{idx}</td>"
            f"<td class='title'><a href='{esc(job.get('url') or '#')}' target='_blank'>{esc(job.get('title') or '')}</a>"
            f"<div class='flags'>{esc('、'.join(job.get('flags') or []))}</div></td>"
            f"<td>{esc(job.get('company') or '')}</td>"
            f"<td class='num'>{esc(job.get('salary_text') or '-')}</td>"
            f"<td class='num'>{esc(commute_of(job))}</td>"
            f"<td class='score'>{job.get('score')}</td>"
            f"<td><span class='badge {badge}'>{esc(conclusion)}</span></td>"
            "</tr>"
        )

    sites = (status or {}).get("sites") or {}
    site_line = "　".join(f"<span class='chip'>{esc(k)} {esc(v)}</span>" for k, v in sites.items())

    body = f"""
<section class="hero">
  <h1>求职雷达 · {esc(run_date)}</h1>
  <p class="lead">{esc(one_liner(summary))}</p>
  <div class="chips">{site_line}<span class='chip'>登录态 {esc((status or {}).get('login','未记录'))}</span></div>
</section>

<section>
  <h2>本轮推荐</h2>
  <table>
    <thead><tr><th>#</th><th>岗位</th><th>公司</th><th>薪资</th><th>通勤</th><th>匹配</th><th>结论</th></tr></thead>
    <tbody>{''.join(rows) or '<tr><td colspan="7" class="empty">本轮无通过筛选的岗位</td></tr>'}</tbody>
  </table>
</section>

<section class="grid">
  <div>
    <h2>剔除统计</h2>
    <p class="muted">共剔除 {len(scored.get('filtered') or [])} 条</p>
    <ul>{''.join(f"<li>{esc(k)} <b>{v}</b></li>" for k, v in ((scored.get('summary') or {}).get('filter_reasons') or {}).items()) or '<li>无</li>'}</ul>
  </div>
  <div>
    <h2>建议</h2>
    <ul>{''.join(f"<li>{esc(t)}</li>" for t in suggestion(summary))}</ul>
  </div>
</section>

<footer>生成于 {esc(scored.get('generated_at') or nowstamp())}　岗位信息以抓取时页面为准，薪资口径请与 HR 沟通确认。</footer>
"""
    with open(TEMPLATE, "r", encoding="utf-8") as fh:
        tpl = fh.read()
    return tpl.replace("{{TITLE}}", f"求职雷达 · {run_date}").replace("{{BODY}}", body)


def main():
    parser = argparse.ArgumentParser(description="生成巡检日报")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("daily")
    p.add_argument("--home")
    p.add_argument("--scored")
    p.add_argument("--summary")
    p.add_argument("--status")
    p.add_argument("--intent")
    p.add_argument("--date")
    p.add_argument("--top", type=int, default=None,
                   help="日报条数；不传时取 intent.soft.top_n，再退默认 15")
    p.add_argument("--no-html", action="store_true")
    p.set_defaults(func="daily")

    args = parser.parse_args()
    home = data_home(args.home)
    run_date = args.date or date.today().isoformat()

    scored = load_json(args.scored or os.path.join(home, "scored.json"), {}) or {}
    summary = load_json(args.summary or os.path.join(home, "summary.json"), {}) or {}
    status = load_json(args.status or os.path.join(home, "status.json"), {}) or {}
    intent = load_json(args.intent or os.path.join(home, "intent.json"), {}) or {}
    top = args.top or (intent.get("soft") or {}).get("top_n") or 15

    md = generate_markdown(scored, summary, status, run_date, top)
    md_path = os.path.join(home, "runs", f"{run_date}.md")
    os.makedirs(os.path.dirname(md_path), exist_ok=True)
    with open(md_path, "w", encoding="utf-8") as fh:
        fh.write(md)
    print(f"已写入：{md_path}")

    if not args.no_html:
        page = generate_html(scored, summary, status, run_date, top)
        html_path = os.path.join(home, "runs", f"{run_date}.html")
        with open(html_path, "w", encoding="utf-8") as fh:
            fh.write(page)
        print(f"已写入：{html_path}")


if __name__ == "__main__":
    main()
