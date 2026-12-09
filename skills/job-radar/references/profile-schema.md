# 简历画像 schema（profile.json）

用于把任意格式简历转成结构化、可复核的画像。核心约束：**抽得到就写实，抽不到就留 null 并入 gaps，绝不用推测值填坑**。

## 顶层结构

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-05",
  "source_files": ["简历-王某-2026.pdf"],
  "basic": {},
  "education": [],
  "experience": [],
  "projects": [],
  "skills": [],
  "certs": [],
  "constraints": {},
  "gaps": [],
  "red_flags": []
}
```

## basic

| 字段 | 说明 | 缺失处理 |
|---|---|---|
| name | 姓名 | 留 null，报告里用"您"指代 |
| city | 现居城市 | 留 null，建档时问 |
| years_of_experience | 总工作年限（数字） | 由经历起止推算，推算不出留 null |
| highest_education | 最高学历 | 留 null |
| job_status | 在职 / 离职 / 应届 | 留 null |
| target_family | 目标岗位族（如"产品经理"） | 留 null，建档时问 |
| phone / email / age | 联系方式与年龄 | 只用于展示，报告默认打码 |

## education[]

```json
{"school":"","major":"","degree":"本科|硕士|大专|博士","start":"2015-09","end":"2019-06","full_time":true,"evidence":"原文片段"}
```

`full_time` 仅在原文出现"全日制/统招/非全日制/自考/成人"等表述时填写，否则留 null——很多岗位卡全日制，不能猜。

## experience[]

```json
{
  "company":"","industry":"","company_scale":"","title":"","level":"",
  "start":"2021-03","end":"2024-06","duration_months":39,
  "team_size":null,
  "highlights":["负责XX业务，主导YY项目"],
  "quantified_results":["DAU 从 12 万提升到 30 万"],
  "skills_used":["需求分析","数据分析"],
  "evidence":"原文片段"
}
```

- `level` 只填原文写明的职级（如 P7、高级、负责人、总监），不推断。
- `highlights` 保留原文措辞，不要在这一层做润色——润色发生在改写阶段（见 `resume-rewrite.md`）。
- `quantified_results` 只收原文里已有的数字；没有就留空数组，不要估算。

## projects[]

```json
{"name":"","role":"","goal":"","actions":[""],"results":[""],"skills":[],"evidence":""}
```

## skills[]

```json
{"name":"Axure","level":"了解|熟悉|熟练|精通","years":null,"evidence":"原文表述"}
```

`level` 严格按原文措辞映射：精通→精通、熟练→熟练、熟悉→熟悉、了解/接触过→了解。**原文没写熟练度的，默认 `熟悉`，并在 gaps 里记一条"X 技能熟练度未标注"**。

## certs[]

```json
{"name":"PMP","issuer":"PMI","date":"2023-06","evidence":""}
```

## constraints（求职硬约束的简历侧线索）

```json
{"available_from":null,"accept_travel":null,"accept_outsourcing":null,
 "accept_six_day":null,"min_salary":null,"max_commute_minutes":null,
 "preferred_districts":[]}
```

这一块多数简历里没有，`null` 是正常状态；建档时用 3–4 个问题补齐，补到的值同时写进 `intent.json` 的 hard 段，两处保持一致。

## gaps 与 red_flags

- `gaps`：影响匹配判断的缺失信息，例如"未写期望城市""2022 年后经历缺项目成果""技能熟练度未标注"。
- `red_flags`：需要提示但不必隐瞒的事实，例如"2020-08 至 2021-02 有 6 个月空窗""三段经历均为 1 年内"。仅记录，不改写、不美化。

## 抽取流程

1. `python scripts/resume_text.py <简历文件> --out <数据根>/raw/resume.txt` 取纯文本（docx/pdf/txt 直接处理）。
2. 图片或扫描件 PDF：交给 OCR 能力取文字，再写回同一个 txt。
3. 按上述 schema 生成 JSON，逐字段填 `evidence`（原文片段，20 字以内）。
4. 自检三条：**有没有凭空新增公司/学历/数字；熟练度是否来自原文；时间线是否连续可解释**。
