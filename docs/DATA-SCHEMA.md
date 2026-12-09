# 数据契约

全部文件都在数据目录下（默认 `~/.job-radar/`），**明文 JSON / JSONL，无数据库、无服务端**。

完整字段级契约在技能里，本文只给速查；以 `skills/job-radar/references/` 为准：

| 文件 | 权威定义 |
|---|---|
| `profile.json` | [`references/profile-schema.md`](../skills/job-radar/references/profile-schema.md) |
| `intent.json` | [`references/intent-schema.md`](../skills/job-radar/references/intent-schema.md) |
| 打分口径 | [`references/scoring.md`](../skills/job-radar/references/scoring.md) |
| 输出结构 | [`references/output-templates.md`](../skills/job-radar/references/output-templates.md) |

## 目录

```text
~/.job-radar/
├── profile.json            简历画像
├── intent.json             求职诉求
├── jobs.jsonl              岗位库（一行一个岗位）
├── new_jobs.jsonl          本轮新抓（入库前的暂存）
├── patches.json            详情页补丁（enrich 用）
├── scored.json             最近一轮打分结果
├── recommend_history.json  轮次历史（去重用）
├── feedback.jsonl          感兴趣/不感兴趣
├── commute_result.json     通勤计算结果（commute.py 中间产物）
├── runs/                   每轮日报（.md / .html）
└── raw/
    └── resume.txt          简历纯文本（解析产物）
```

## profile.json（简历画像）

```json
{
  "schema_version": 1,
  "basic": {
    "name": null, "city": "上海", "years_of_experience": 8,
    "highest_education": "本科", "job_status": "在职", "target_family": "产品经理"
  },
  "education": [{"school": "", "major": "", "degree": "本科", "start": "", "end": "", "full_time": true, "evidence": ""}],
  "experience": [{
    "company": "", "industry": "", "company_scale": "", "title": "",
    "start": "2019-03", "end": "至今", "duration_months": 60, "team_size": 5,
    "highlights": [], "quantified_results": [], "skills_used": [], "evidence": ""
  }],
  "projects": [], "skills": [{"name": "SQL", "level": "熟练", "years": null, "evidence": ""}],
  "certs": [], "constraints": {}, "gaps": [], "red_flags": []
}
```

**铁律**：抽得到就写实，抽不到就留 `null` 并记进 `gaps`，**绝不用推测值填坑**。`level` 严格按原文措辞映射（精通/熟练/熟悉/了解），原文没写熟练度默认「熟悉」并记一条 gap。

## intent.json（求职诉求）

```json
{
  "schema_version": 1,
  "hard": {
    "cities": ["上海"], "cities_any": false,
    "salary_floor_input": 40000, "salary_floor_monthly": 40000, "salary_floor_annual": 480000,
    "commute_any": true, "max_commute_minutes": 45
  },
  "soft": {
    "target_family": "产品经理", "manage_required": "any", "top_n": 10, "no_repeat_rounds": 3
  },
  "search_terms": ["产品经理", "信贷产品经理", "B端产品经理"],
  "negative_terms": ["外包", "代招"],
  "home_base": {"text": "上海市徐汇区"},
  "sites_enabled": ["boss", "liepin"],
  "company_review": {"only_for_shortlist": true},
  "notes": ""
}
```

| 段 | 语义 |
|---|---|
| `hard` | 不满足直接剔除（城市、薪资底线、通勤），或改变权重 |
| `soft` | 影响打分与召回；`target_family` 必填，缺失时 `score_jobs.py` 直接报错退出 |
| `search_terms` | 岗位名同义词矩阵，决定召回广度；每站逐个检索 |
| `negative_terms` | 命中即剔除（外包、代招等） |

**薪资口径**：一律问年薪；用户报月薪按 **12 个月**折算，不擅自假设 13/14 薪。打分时用「岗位月薪上限 × 岗位月数」对比 `salary_floor_annual`，避免 14 薪岗位被低估。

## jobs.jsonl（岗位库）

一行一个岗位。`job_key` 是唯一键，重复 `upsert` 幂等。

```json
{
  "job_key": "boss:a1b2c3d4", "site": "boss", "url": "https://www.zhipin.com/job_detail/xxx.html",
  "title": "信贷产品经理", "company": "某某科技", "city": "上海", "district": "徐汇区",
  "salary_text": "45-60K·14薪", "salary_min": 45000, "salary_max": 60000,
  "salary_months": 14, "salary_type": "monthly",
  "exp_min": 5, "exp_max": 10, "edu_req": "本科",
  "jd_text": "岗位职责全文……", "skills": ["需求分析", "SQL"],
  "company_tags": {"scale": "500-999人", "industry": "互联网金融", "financing": "C轮"},
  "publisher_type": "hr", "risk_flags": [], "status": "active",
  "publish_time": "2026-12-08", "first_seen": "2026-12-09", "last_seen": "2026-12-09",
  "commute_minutes": 38
}
```

| 字段 | 说明 |
|---|---|
| `job_key` | 唯一键，缺省时由 `site + fingerprint` 生成 |
| `salary_text` | **必须落到这个字段名**（列表页叫 `salary` 要改名）。缺失会导致整轮按「面议」打分、分数全挤在 70–77 |
| `salary_min/max/months` | 由 `salary_text` 解析；解析不出留空，不估算 |
| `publisher_type` | `hr` / `headhunter` / `agency` / `manual`；猎头代招按规则剔除 |
| `risk_flags` | `多平台同招`、风评标记等 |
| `status` | `active` / `gone`；已关闭岗位不进清单 |

## scored.json

```json
{
  "generated_at": "2026-12-09",
  "jobs": [
    {"job_key": "boss:a1b2c3d4", "score": 86.4, "tier": "精准", "verdict": "投",
     "reasons": ["..."], "risk_flags": []}
  ],
  "excluded": [{"job_key": "...", "reason": "薪资低于底线 20% 以上"}]
}
```

试跑与正式跑的区别只有一个：**正式跑加 `--record` 才会写 `recommend_history.json`**。这避免了「预览一轮把自己的正式轮挡在门外」。

## recommend_history.json

```json
{"rounds": [{"date": "2026-12-09", "job_keys": ["boss:a1b2c3d4"], "delivered": true}]}
```

保留 5 轮，默认最近 3 轮不重复。若达标条数不足 `top_n`，自动回补上轮岗位并标注「上轮已推荐过、仍在招」。

## 隐私相关

- `basic.name` / `phone` / `email` **只用于展示**，报告默认打码。
- `home_base.text` 只用于本机算通勤，不写入任何网站、不出现在对外文本里。
- 整个目录随时可删；删了下次运行会重新引导。
