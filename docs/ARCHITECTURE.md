# 架构

## 一句话

**一套内容，三个外壳。** `skills/job-radar/` 是唯一真源，`platforms/*` 只放「让某个客户端认得出来」的清单与人格，`install.py` 负责把它落到各客户端的技能目录。

## 为什么合并

合并前是四份独立产物，内容已经漂移：

| 原产物 | 形态 | 问题 |
|---|---|---|
| 千问办公 `job-radar/` | 1 插件 + 4 个技能（find-jobs / tailor-resume / review-company / schedule-patrol） | SKILL 里写死 `~/QwenWork/job-radar` 数据根、`interaction_ask` 工具名 |
| 豆包工作专家包 v2.1 | 1 技能 + persona | 主体相同，但写了 `omni_device_use`、`doubao-map-moa` |
| WorkBuddy 专家包 v1.0.2 | 1 技能 + persona | **内容精简成另一条分支**（11 KB SKILL + 55 KB workflow），且取数策略不同 |
| WorkBuddy 技能包 v1.0.2 | 1 技能 | 与上面同一份，另存一份 |

同一句「不许编造」在四个文件里各写一遍，改一处就漏三处。现在只有一份，平台差异收敛成两张映射表。

## 分层

```
┌─────────────────────────────────────────────┐
│ 客户端（WorkBuddy / 千问 / 豆包）             │
│  读 SKILL.md frontmatter → 触发 → 按流程执行  │
└───────────────┬─────────────────────────────┘
                │ 安装时复制
┌───────────────▼─────────────────────────────┐
│ skills/job-radar/          ← 唯一真源        │
│   SKILL.md        主流程（14 节，含工具映射） │
│   references/     10 份细则：话术、契约、打分  │
│   scripts/        8 个脚本：解析→入库→打分→日报│
│   assets/         日报 HTML 模板              │
└───────────────▲─────────────────────────────┘
                │ 打包时引用（不复制内容）
┌───────────────┴─────────────────────────────┐
│ platforms/workbuddy|doubao|qwen               │
│   plugin.json   平台清单（名称/版本/技能路径）  │
│   agents/*.md   人格：说话方式 + 硬边界        │
│   avatars/      头像                          │
└─────────────────────────────────────────────┘
```

## 平台差异怎么收敛

差异只有两类，都写在 `SKILL.md` 的 §0.1 能力映射表里，**不在正文里分叉**：

| 差异 | 处理 |
|---|---|
| 工具名不同（卡片提问 / 检索 / 读页 / 脚本 / 定时 / 交付） | 正文按「能力」表述，执行时按当前会话真实可用的工具名替换；某能力不可用就换一条取数路径 |
| 清单格式不同（`.codebuddy-plugin/`、`.qwenwork-plugin/`、`plugin.json`） | 各自放 `platforms/{平台}/`，`tools/build.py` 组装 zip |

正文里不写任何平台专属的数据目录、模型名、连接器名。`tests/smoke_test.py` 有一条测试专门守这个：脚本里出现 `QwenWork` 就失败。

### 取数策略的统一

三个平台原来各写一套：千问／豆包是「问完条件 → 发 BOSS 登录入口 → 检查登录态 → 检索」，WorkBuddy 是「只读已打开页面」。合并后统一为**先引导登录、再取全量**：

| 步骤 | 做什么 |
|---|---|
| ① 发登录入口 | 只给 BOSS 入口，说明「账号密码您保管好，不需要发给我」、登录只在您本机进行；同时给一句「不登录也行，我用公开信息帮您找」 |
| ② 用户说「好了」 | 先真读页面再下结论；工具查不了就说「看不到您的登录状态」，**默认已登录继续查**，不要求重登 |
| ③ 开始推荐 + 同时开搜 | 不等简历，立刻按 A／B／C 三条 BOSS 取数路径检索 |

| 路径 | 方式 | 适用 |
|---|---|---|
| A | 浏览器连接器读登录态桌面版列表 | 用户已在浏览器登录 BOSS |
| B | 移动版列表 + 网页读取详情页 | 无浏览器连接器／桌面版被 canvas 渲染 |
| C | 给精准搜索链接，用户粘 3 条以内 JD | A、B 都不通 |

猎聘免登录直接查；鱼泡同 B／C；海外站点按 `_template.md` 接入。

理由：① 登录后才有薪资明文与完整 JD，先引导登录直接决定推荐质量；② A／B／C 是同一策略下的**换路**，不是拿残缺数据凑数；③ 账号密码始终不进对话，公开仓库的可信度靠这条站住。
## 执行链路

```
用户说话
   │
   ├─ 已建档？ ── 否 → check_setup.py → next_step=intake → §2 首次对话 → §3 六轮卡片
   │                └ 是 → next_step=ready → 直接检索
   │
   ├─ 六轮卡片：answer 写 intent.json（每轮落盘，中断不丢）
   │
   ├─ 发 BOSS 登录入口 → 用户说「好了」→ 真读页面 → 取数 A/B/C → new_jobs.jsonl
   │      └─ job_store.py upsert   （job_key 去重、跨站合并）
   │      └─ enrich.py             （详情页补 salary_text/address_text/company_tags）
   │
   ├─ score_jobs.py                （硬筛 → 8 维打分 → 匹配档 → 轮次去重）
   │      └─ 先试跑看「薪资有没有数字、分数有没有拉开」，再 --record 正式跑
   │
   ├─ 风评核查（只查「建议投」与「观望」，单轮 ≤12 家）
   │
   └─ 五块输出：画像卡+诉求卡 / 清单表 / 剔除说明 / 逐岗位改写 / 汇总
```

脚本之间只通过 `HOME` 下的 JSON 文件耦合，没有数据库、没有服务端。这意味着：可以单独跑某个脚本调试，也可以把整轮产物打包发给别人复核。

## 脚本职责

| 脚本 | 输入 | 输出 | 关键约束 |
|---|---|---|---|
| `check_setup.py` | `HOME` | JSON：`missing` / `next_step` | 引导入口，决定从哪一步开始 |
| `resume_text.py` | 简历文件 | `raw/resume.txt` | 只取文本，不改写；扫描件走 OCR |
| `job_store.py` | `new_jobs.jsonl` | `jobs.jsonl` | `job_key` 幂等，重复 upsert 不产生重复行 |
| `enrich.py` | `patches.json` | 合并进 `jobs.jsonl` | 按 `job_key` 幂等合并，不手改库 |
| `score_jobs.py` | profile + intent + jobs | `scored.json` | 默认不写历史；`--record` 才写 `recommend_history.json` |
| `commute.py` | 地址 + 站点 | `commute_result.json` | `plan` / `apply` 两段，缺地址按中性分 |
| `render_report.py` | `scored.json` | `runs/*.md`、`runs/*.html` | 模板在 `assets/templates/` |
| `common.py` | — | — | 路径、IO、薪资/经验/学历解析 |

## 打包

```
python tools/build.py
```

组装规则：

| 产物 | 结构 |
|---|---|
| `job-radar-skill.zip` | `job-radar/{SKILL.md,references,scripts,assets}` |
| `job-radar-workbuddy-expert.zip` | `job-radar/{.codebuddy-plugin/plugin.json,agents,avatars,skills/job-radar}` |
| `job-radar-doubao-expert.zip` | `job-radar/{plugin.json,agents,avatars,skills/job-radar}` |
| `job-radar-qwen-plugin.zip` | `job-radar/{.qwenwork-plugin/plugin.json,skills/job-radar}` |

打包前会自检：manifest 能解析、`SKILL.md` 有 frontmatter 与 `name`/`description`、关键文件齐全。任一不过直接失败，不产出半成品。

## 扩展点

| 想加什么 | 改哪 |
|---|---|
| 新招聘站点 | 加 `references/sites/{site}.md`（照 `_template.md`）→ 登记 `intent.sites_enabled` → 冒烟测试 1 词 1 页 |
| 新岗位族 | 加 `references/role-terms.md` 的词表映射 |
| 调打分权重 | `references/scoring.md` 写口径 → `scripts/score_jobs.py` 改实现 → 补一条 smoke test |
| 新平台 | 加 `platforms/{x}/`（清单 + persona）→ `install.py` 的 `PLATFORMS` 加一条 → `tools/build.py` 加一个 build 函数 |

## 设计取舍

- **不做服务端**：求职数据是个人敏感信息，服务端只会增加泄露面和合规负担；本地 JSON 够用。
- **不做自动投递**：技术上可行，但会让用户承担平台封号与简历错投的代价，收益远小于风险。
- **不内置岗位源**：岗位数据有强时效性，内置就等于提供过期数据；改成「现场读页面 + 明确标注」比「看起来完整」更诚实。
- **脚本用标准库、不引依赖**：降低安装门槛，避免为了装一个技能先配虚拟环境。
