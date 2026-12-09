# 求职雷达 · Job Radar

**一个装在 AI 办公助手里的求职 Skill：帮您挑「还在招」的岗位，再按岗位逐条改简历。**

支持 **WorkBuddy / 千问办公 / 豆包工作**，同一套内容，三条安装命令。

[English](README.en.md) · [安装说明](docs/INSTALL.md) · [架构](docs/ARCHITECTURE.md) · [隐私与合规](docs/PRIVACY.md)

---

## 它能做什么

| 能力 | 说明 |
|---|---|
| **找岗位** | 用卡片问清六项硬条件（工龄/带团队、目标岗位、年薪、通勤、城市、其他诉求），逐城检索全网**仍在招**的岗位，一次给齐：画像卡 + 诉求卡、推荐清单表、已剔除公司说明、逐岗位改写建议、汇总与行动建议 |
| **筛风评** | 查脉脉、小红书、微博等公开渠道。近三个月有明确证据的欠薪或强制无偿加班 → 剔出清单；PUA、过度内卷等 → 保留但打 ⚠️ 标记 |
| **改简历** | 按目标 JD 逐条给 `【原文】/【改写】/【依据】/【理由】` 四段式建议；只用六类操作（重排、合并、结构改写、关键词对齐、删冗余、统一术语）；缺口分「可包装／可学习／真缺口」 |
| **定时巡检** | 每天固定时段在本机跑一轮，只推增量（新岗/涨薪/重新挂出/JD 变更） |

**核心承诺：只调表述与重点，绝不编造经历。** 不新增公司、项目、学历、证书、头衔，不编数字，不改在职时间，不掩盖空窗期。

## 为什么它不像「AI 随便编岗位」

- **只放在招的**：列表页标「已关闭/已下线/停止招聘」直接跳过；详情页没有正常投递入口、或显示「已招满」一律剔除，剔掉就继续翻页补齐，补不满如实说「只有 N 条」，**不拿已关闭岗位凑数**。
- **方向是检索起点，不是硬卡**：长标题拆成核心词 + 细分词，每个方向跑 2–3 组词取并集，结果分精准/同族/相邻三档**全部保留**，不对口的只降序不删除。
- **打分能拉开**：内置 8 个 Python 脚本做入库、去重、打分、通勤估算与日报渲染。薪资覆盖率接近 0 会整轮报废，脚本会先自检「薪资列是否真有数字、分数是否拉开」，不合格不出报告。
- **可追溯**：每条简历改写必须有【依据】指向原文，没有依据的一律不写。

## 快速开始

需要 **Python 3.9+**（解析 PDF/Word 简历时按需装 `pypdf`、`python-docx`）。

```bash
git clone https://github.com/Yoki-Wang/job-radar.git
cd job-radar
python install.py            # 自动检测已装客户端并全部安装
```

macOS / Linux 也可以用 `bash install.sh`，Windows 可以用 `powershell -ExecutionPolicy Bypass -File .\install.ps1`。

常用参数：

```bash
python install.py --list                  # 只看检测到的平台与安装状态
python install.py -p workbuddy            # 只装某一个：workbuddy | qwen | doubao | all
python install.py --target-dir ~/my/skills  # 装到自定义技能目录
python install.py --force                 # 覆盖旧版（旧版备份为 job-radar.bak）
python install.py --uninstall             # 卸载技能（不动数据）
```

装完打开客户端，说一句 **「你好」** 或 **「帮我找工作」** 即可。

**不想用命令行？** `python tools/build.py` 会生成 4 个包，在客户端的插件/技能页面直接上传：

| 包 | 给谁 |
|---|---|
| `dist/job-radar-skill.zip` | 通用单技能包（手动安装用） |
| `dist/job-radar-workbuddy-expert.zip` | WorkBuddy 专家包 |
| `dist/job-radar-doubao-expert.zip` | 豆包工作专家包 |
| `dist/job-radar-qwen-plugin.zip` | 千问办公插件包 |

## 使用流程

```
「你好」 → 自我介绍（照原文发，说完停住）
   ↓
六轮卡片：工龄+带团队 → 目标岗位 → 年薪+通勤+城市 → 居住地址 → 其他诉求 → 开始推荐
   ↓
检索（读您浏览器里已打开的页面 → 公开页兜底 → 半自动粘 JD）
   ↓
一次给齐五块：画像卡+诉求卡 / 推荐清单表 / 已剔除公司 / 逐岗位改写 / 汇总
   ↓
想再刷一轮说「再找一轮」；想每天自动跑说「每天 9 点帮我找合适的岗位」
```

## 它不做的事

- **不接管您的账号**：登录只在您自己的浏览器里完成，**账号密码不需要发给我**，我不接收、不代填、不保管任何凭据。
- **不代投、不代聊、不自动打招呼**，纯浏览：不点收藏、不点「立即沟通」、不点「感兴趣」。
- **不写爬虫、不逆向接口、不绕验证码、不模拟设备指纹、不复制他人 cookie**。
- **不外发简历与住址**：全部只存在本机 `~/.job-radar/`，报告默认打码手机号与邮箱。
- 不会承诺「已为您投递」，也不会替您虚构一段没发生过的经历。

## 数据存在哪

默认 `~/.job-radar/`（Windows：`%USERPROFILE%\.job-radar\`），可用 `--home` 或环境变量 `JOB_RADAR_HOME` 改。

```
profile.json          简历画像
intent.json           求职诉求（硬条件 + 软偏好）
jobs.jsonl            岗位库
scored.json           最近一轮打分结果
recommend_history.json 轮次历史（默认 3 轮不重复）
feedback.jsonl        感兴趣/不感兴趣反馈
raw/resume.txt        简历纯文本
runs/                 每轮日报
```

全部明文，随时可删。字段定义见 [docs/DATA-SCHEMA.md](docs/DATA-SCHEMA.md)。

## 目录结构

```
skills/job-radar/           ← 唯一真源：SKILL.md + references + scripts + assets
platforms/workbuddy/        ← WorkBuddy 专家包适配（manifest + persona + 头像）
platforms/doubao/           ← 豆包工作专家包适配
platforms/qwen/             ← 千问办公插件适配
install.py / install.sh / install.ps1   ← 一键安装
tools/build.py              ← 组装各平台 zip
tests/smoke_test.py         ← 冒烟测试（不联网）
docs/                       ← 安装、架构、数据契约、隐私与合规
```

改内容只改 `skills/job-radar/`，三个平台自动同步——这是把原来四份互相漂移的包合并成一个仓库的原因。详见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

## 常见问题

**Q：需要登录 BOSS 直聘吗？**
需要，因为 BOSS 只有登录后才给全量薪资与完整 JD（猎聘不用登录，直接查）。流程会先把 BOSS 入口给您，**您在自己的浏览器里登录，账号密码一直握在您手里、不用发给我**；登录好了说一声「好了」，我再读页面。查不到登录状态时我不会反复要求您重登。不想登录也行，我用公开信息照样给结果，但薪资与地址可能不全，会标注「未核验」。

**Q：会不会投错简历 / 自动投递？**
不会。它只读不写，不点投递、不点沟通、不发消息。

**Q：为什么只支持电脑端？**
招聘网站没有面向个人的开放接口，取数依赖本机浏览器与本地脚本；定时任务也要跑在本机（需电脑开着）。报告可以导出到手机看。

**Q：能加智联、前程无忧吗？**
能。按 `skills/job-radar/references/sites/_template.md` 补一份站点手册即可，不用改主流程。

**Q：装在哪个客户端？**
三个都装也行，数据是同一份（同一 `--home`），换端不丢画像与历史。

## 贡献

见 [CONTRIBUTING.md](CONTRIBUTING.md)。欢迎补站点手册、改打分权重、提话术问题；**不接受**任何绕过风控、批量抓取、代投代聊的改动。

## 协议

[MIT](LICENSE)。版权人：`Yoki-Wang`。

**WorkBuddy 已上架官方平台**：无需 clone 仓库，直接在 WorkBuddy 客户端的「专家」或「技能」里搜索 **「找岗位改简历能手」** 即可安装使用。

> 免责声明：本工具只做信息检索与文本改写建议，不构成求职、法律或薪酬决策依据。岗位信息与公司风评均来自公开页面与公开讨论，可能滞后或有误，**投递前请自行核实**；请遵守各招聘网站的服务条款，自行承担使用风险。
