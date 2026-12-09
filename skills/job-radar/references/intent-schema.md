# 求职诉求 schema（intent.json）

诉求决定搜什么、筛什么、怎么打分。写错这一层，后面全错。原则：**硬约束少量且明确，软偏好可空，缺的用默认值并在首轮后校准**。

引导话术与选项见 `onboarding.md`；本文件只定义字段契约与派生规则。

## 顶层结构

```json
{
  "schema_version": 1,
  "updated_at": "2026-12-05",
  "hard": {},
  "soft": {},
  "search_terms": [],
  "negative_terms": [],
  "home_base": {},
  "home_bases": [],
  "recommend": {"no_repeat_rounds": 3, "match_tiers": ["精准", "同族", "相邻"]},
  "company_review": {"enabled": true, "only_for_shortlist": true, "max_companies_per_run": 12},
  "sites_enabled": ["boss", "liepin"],
  "notes": ""
}
```

## hard（不满足直接剔除，或改变权重）

| 字段 | 类型 | 说明 |
|---|---|---|
| cities | 数组 | 可接受城市，如 `["A市","B市"]`；`cities_any` 为 true 时留空 |
| cities_any | 布尔 | 用户明确"不在意城市"时为 true，跳过城市硬筛 |
| districts | 数组 | 可接受区县，如 `["A区","B区"]`；空数组表示全市 |
| districts_strict | 布尔 | `true` 时区县不匹配直接剔除；`false` 时跨区只扣分 |
| max_commute_minutes | 数字 \| null | 通勤上限（单程，分钟）；与 `max_commute_km` 二选一 |
| max_commute_km | 数字 \| null | 通勤上限（单程，公里）——用户按距离说的时候用它，`commute_any` 时置 null |
| commute_any | 布尔 | 用户明确"不在意距离"时为 true，通勤项不计分 |
| commute_mode | 枚举 | `transit` / `driving`，决定用哪种方式算通勤 |
| publish_max_age_days | 数字 | 岗位发布最长时间，默认 30 天；超过即剔除（不要挂了一个月以上的岗） |
| company_size_min | 数字 \| null | 公司人数下限（如 20），用户在第 5 问提到才写 |
| company_age_min_years | 数字 \| null | 公司成立年限下限（如 1 年），用户提到才写 |
| salary_basis | 枚举 | `monthly` / `annual`，用户选择的薪资口径 |
| salary_floor_input | 数字 | 用户原话口径的底线（口径由 `salary_basis` 决定） |
| salary_floor_monthly | 数字 | 派生：税前月薪底线 |
| salary_floor_annual | 数字 | 派生：税前年薪底线 |
| salary_months | 数字 | 折算默认月数，通常 12 |
| edu_floor | 字符串 \| null | 学历底线，如"本科" |
| min_years | 数字 \| null | 期望最低年限 |
| exclude | 数组 | 排除词，命中即剔除 |

### 薪资派生规则

| 用户口径 | salary_floor_input | salary_floor_monthly | salary_floor_annual |
|---|---|---|---|
| monthly 25K | 25000 | 25000 | 300000 |
| annual 20 万 | 200000 | 16667 | 200000 |

- 一律按 12 个月折算，**不要擅自假设 13/14 薪**
- 引导时**直接问年薪**（`salary_basis` 默认 `annual`）；用户自己报月薪（"25K"）才改成 `monthly`
- **K 就是千**：1K = 1000 元，"25K" = 月薪 2.5 万；不要把它读成 2500 或 2.5 万以外的数
- 打分与硬筛按用户口径比较：年薪口径用 `岗位月薪上限 × 岗位月数` 对比 `salary_floor_annual`，这样 14 薪的岗位不会被低估
- 两个派生字段必须同时写入，避免下游任何一个缺失

### 城市与通勤的"不在意"

- `cities_any: true` → 城市硬筛跳过；报告里注明"城市不限，结果可能跨城，请注意异地成本"
- `commute_any: true` → `max_commute_minutes: null`，通勤权重归零，15 分让给方向（+8）与技能（+7），`home_base` 允许为空

## soft（影响打分，同时决定召回）

| 字段 | 说明 |
|---|---|
| target_family | **必填**。目标岗位族，如"产品经理"。缺失时方向门槛不生效、打分无意义，`score_jobs.py` 会直接报错退出 |
| seniority | 目标层级，如 `["高级","负责人"]`。**由社会工作经验与带团队意愿推导，不直接问用户、不用"职级"这个词**；影响检索词与层级对齐 |
| manage_required | **带团队意愿**：`no` 明确不带人／`ok` 都可以（默认）／`yes` 想带团队。`no` 时管理岗直接剔除；`yes` 时非管理岗在职级维度封顶 0.35 |
| manage_prefer | 布尔。用户说"管理岗优先"但没说不带人时用它，管理岗在职场维度 +0.15，不剔除别的岗 |
| experience_band | 目标工龄段，如 `{"min":5,"max":8}`，问的是**社会工作经验**（从第一份工作算起、断档累计）。岗位要求下限超过上限 3 年以上则剔除；**要求年限明显低于用户工龄不算不匹配**，标"观望·超配风险"、降优先级但不排除；缺失时用简历年限 ±2 兜底 |
| top_n | 每次推荐条数，默认 10，支持 30 以内。只影响展示，不用重抓即可改 |
| industries_prefer / industries_avoid | 行业偏好与规避 |
| company_scale_prefer | 规模偏好 |
| funding_prefer | 融资阶段偏好 |
| growth_vs_stability | 0–1，越大越看重成长性 |
| allow_headhunter | 是否接受猎头发布的岗位 |

`target_family` 由引导时的问题直接采集（见 `onboarding.md` 的 Q1），不要只靠简历推断。`manage_required` 与 `experience_band` 也在同一问里问出来，缺了就按默认走，不要反复追问。

## search_terms / negative_terms

`search_terms` 是**岗位名同义词矩阵**，直接决定召回广度，每站逐个检索。生成规则与常见岗位族的映射见 `role-terms.md`，要点：

1. 岗位族 + 层级变异（高级产品经理 / 产品负责人 / 产品总监）
2. 职能细分（B 端产品经理 / 增长产品经理 / 数据产品经理）
3. 不写城市、行业、公司名（平台按标题召回，加了会漏）
4. 控制在 5–8 个：太多被平台限流，太少漏岗位

`search_terms` 与 `target_family` 共同构成**方向硬门槛**：标题与之毫无交集的岗位在 `hard_filter` 阶段就被剔除（≥0.5 的同义命中可通过），不会进入打分。

`negative_terms` 用于标题级排除，如 `销售`、`实习`、`助理`（目标不是这些时）。

## home_base 与多城市地址

单城市用 `home_base`，多城市用 `home_bases`（第 4 轮一次问完）：

```json
{"home_base":{"text":"A 市 B 区某街道","lat":null,"lng":null}}
{"home_bases":[{"city":"A市","text":"A 市 B 区某小区","estimated":false},{"city":"B市","text":null,"estimated":true}]}
```

- `text` 原样记录用户给的地址（小区/街道/地铁站都行），**不简化、不改写**
- 用户选"按市中心估算" → `estimated: true`，报告标"通勤按市中心估算"
- 用户选"不方便提供" → 该城 `text: null` 且 `commute_any: true`，报告标"通勤未测算"，**不再追问**
- `lat/lng` 由地图能力解析后回填；只填 text 时脚本会放进待精算清单

## recommend（轮次重复与匹配档）

| 字段 | 说明 |
|---|---|
| no_repeat_rounds | 默认 3：最近两轮推荐过的岗位先剔除，本轮结果写回 `recommend_history.json`（保留 5 轮），第 4 轮起旧岗才可能再现。**若达标条数不足 `top_n`，自动回补上轮岗位并标"上轮已推荐过、仍在招"**；用户明确说"允许重复"就设为 0 |
| match_tiers | 固定三档 `精准/同族/相邻`，三档都保留，精准排前；某城市精准不足 3 条自动扩面并在汇总说明 |

## company_review（风评核查）

| 字段 | 说明 |
|---|---|
| enabled | 默认 true；用户说"不用查风评"才关 |
| only_for_shortlist | 默认 true：只查"建议投"和"观望"的公司，"不建议"的不查，省配额 |
| max_companies_per_run | 默认 12 家/轮；没查完在汇总写"余下 N 家本轮未核查" |

门槛与证据规则见 `company-review.md`，字段落到每条岗位的 `review` 对象。

## sites_enabled

启用的招聘站点，决定 B3 的检索顺序。默认 `["boss","liepin"]`，蓝领岗位族再加 `yupao`。

加平台不需要改脚本：写一份 `sites/{site}.md`（照 `sites/_template.md`），把标识加进这个数组即可。未在 `SITE_FRESHNESS` 登记的新站点按中性信号分处理，不会因为"新"而吃亏。

## 区县与通勤的配合

- `districts` 非空时，通勤维度考核的是"公司地址是否在指定区"：命中 1.0／跨区 0.3／地址缺失 0.5
- 即使 `commute_any: true`，只要 `districts` 非空，通勤维度**权重保留**（它是区县核验，不是时长）
- 地址缺失的岗位一律标"公司地址未核验"，不能当成已核实

## 默认值

| 缺失项 | 默认 |
|---|---|
| commute_mode | transit（有车或明确偏好驾车再改 driving） |
| salary_months | 12 |
| allow_headhunter | true |
| growth_vs_stability | 0.6 |
| edu_floor / min_years | null（不设限，避免误杀） |
| publish_max_age_days | 30（挂超过一个月的不看） |
| company_size_min / company_age_min_years | null（用户第 5 问提到才写） |
| exclude | 外包、派遣、中介、大小周、单休、夜班、销售 |

**薪资与城市没有默认值**：这两项必须来自用户回答；用户说"都可以"时给建议值让他确认，不要自行编造。

## 变更规则

- 用户改条件 → 只改对应字段 + 更新 `updated_at` + 同步两个薪资派生字段
- 改 `top_n`、`sites_enabled`（仅启用已接入站点）、`districts`、`manage_required` → **不重抓**，用现有岗位库重打分重出报告
- 岗位库不用重建；下一轮用新 intent 重打分即可
- 放宽条件时，报告里说明"因放宽了 X，新增 N 条"
