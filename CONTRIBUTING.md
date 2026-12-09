# 贡献指南

欢迎提 PR。这个仓库最需要三类贡献：**站点手册**、**打分口径**、**话术打磨**。

## 先看这个

- 内容只改 `skills/job-radar/`。三个平台共用这一份，**不要**在 `platforms/` 里复制内容。
- 提 PR 前跑一遍：

```bash
python tests/smoke_test.py     # 全部通过
python tools/build.py          # 四个包都能产出
```

## 不接受

以下改动会被直接关闭（原因见 [docs/COMPLIANCE.md](docs/COMPLIANCE.md)）：

- 绕过验证码/风控、逆向接口、伪造指纹
- 批量抓取、并发拉取、整站导出
- 代投、代聊、自动打招呼、自动发消息
- 索取账号密码，或引导用户为取数去登录/授权
- 在仓库里写入真实个人信息
- 把「不编造」的约束放松成「合理推测」

## 目录约定

```
skills/job-radar/
├── SKILL.md          主流程。改流程改这里，别在 references 里另起一套
├── references/       细则。每份都要能被 SKILL.md 里的某一节指到
│   ├── onboarding.md / interview.md        话术原文
│   ├── output-templates.md                 五块输出模板
│   ├── resume-rewrite.md                   改写规则
│   ├── scoring.md / role-terms.md          打分与词表
│   ├── intent-schema.md / profile-schema.md 数据契约
│   └── sites/*.md                          站点手册
├── scripts/          只依赖标准库
└── assets/templates/ 日报模板
```

## 加一个招聘站点

1. 复制 `skills/job-radar/references/sites/_template.md`，改名成 `{site}.md`
2. 按模板填：**可见内容判定**（能读到什么 / 读不到什么 / 读不到怎么办）、检索入口与筛选参数、分页方式、配额、降级方案
3. 不写登录引导、不写 cookie 复用、不写接口逆向
4. 在 `SKILL.md` §4.1 的站点表加一行
5. 冒烟测试：1 个关键词、1 页，确认能拿到至少 5 条有效岗位

站点手册的判断标准只有一条：**读不到的时候，用户会不会被误导？** 会，就必须写清「标注未核验」。

## 改打分

1. 先在 `references/scoring.md` 写清口径（为什么这么算、边界在哪）
2. 再改 `scripts/score_jobs.py`
3. 在 `tests/smoke_test.py` 的 `test_store_and_score` 里补一条断言，确保**分数会拉开**（不是全挤在 70–77）

需要守住的两条：

- 岗位要求年限 **≤ 用户总工龄 → 够格投**，不因年限小于工龄而排除
- 要求年限明显偏低属**超配**——不排除、不判不匹配，标「观望·超配风险」

## 改话术

- 话术的唯一来源是 `references/onboarding.md` 与 `references/interview.md`，`SKILL.md` 里只做引用不复制全文
- 全程用「您」；不出现「职级」；不写「您可能想问」「下一步可以…」这类关联追问
- 输出用表格 + 汇总，不写大段散文（用户明确反感）
- 改完自查：一个从没用过的人照着念，会不会卡住？

## 加一个平台

1. `platforms/{name}/` 放 manifest 与 persona（persona 可直接复用 `platforms/doubao/agents/job-radar.md`，改工具名即可）
2. `install.py` 的 `PLATFORMS` 加一条（技能目录 + 检测路径 + 收尾提示）
3. `tools/build.py` 加一个 build 函数
4. 在 `README.md` / `docs/INSTALL.md` 的平台章节补一段
5. 若该平台的工具名与现有映射不同，补进 `SKILL.md` §0.1 的能力表

**不要**为了某个平台在 SKILL.md 正文里写死数据目录、工具名或连接器名——`tests/smoke_test.py::test_no_platform_lockin` 会拦。

## 提交信息

```
feat(sites): 新增智联招聘站点手册
fix(scoring): 年薪口径按岗位月数换算，避免 14 薪被低估
docs(readme): 补充豆包技能目录不确定的说明
```

## 行为准则

- 对事不对人。评审说「这条不行」时，说的是规则，不是您。
- 不贴他人隐私。举例用「某公司」「某候选人」，不要用真实姓名、公司名、手机号。
- 涉及争议（如某公司风评），只讨论规则怎么定，不讨论具体公司的对错。
