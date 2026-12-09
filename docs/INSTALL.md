# 安装说明

三种装法，任选一种。**推荐第一种**：一条命令装好，之后升级也只改一处。

- [一、命令行一键安装（推荐）](#一一键安装)
- [二、上传 zip 到客户端](#二上传-zip)
- [三、手动复制](#三手动复制)
- [各平台细节](#各平台细节)
- [升级与卸载](#升级与卸载)
- [排查](#排查)

---

## 前置条件

| 项 | 要求 | 说明 |
|---|---|---|
| Python | **3.9+** | 打分/入库/日报脚本需要；`python --version` 能跑就行 |
| 简历解析（可选） | `pypdf`、`python-docx` | 只在解析 PDF/Word 简历时用到，脚本首次调用会提示 |
| 浏览器 | 任意现代浏览器 | 想读「已打开的页面」时需要客户端具备页面读取能力；没有就走公开页 |
| 客户端 | WorkBuddy / 千问办公 / 豆包工作 | 三者装哪个都行，也可全装 |

> 数据目录默认 `~/.job-radar/`（Windows `%USERPROFILE%\.job-radar\`）。装多个客户端时共用同一份数据。

## 一一键安装

```bash
git clone https://github.com/Yoki-Wang/job-radar.git
cd job-radar
python install.py
```

不带参数时：**自动检测本机已装的客户端，并全部安装**。输出会逐平台打印落点路径。

```bash
python install.py --list                    # 只检测，不落盘
python install.py -p workbuddy              # 只装一个：workbuddy | qwen | doubao | all
python install.py --target-dir ~/my/skills  # 自定义技能目录（落盘为 <dir>/job-radar）
python install.py --home ~/data/job-radar   # 自定义数据目录
python install.py --force                   # 覆盖安装（旧版备份成 job-radar.bak）
python install.py --dry-run                 # 只打印将做什么
```

包装脚本（等价，自动找可用的 python）：

```bash
bash install.sh                             # macOS / Linux / Git Bash
powershell -ExecutionPolicy Bypass -File .\install.ps1 -Platform workbuddy   # Windows
```

装完在客户端里说 **「你好」** 或 **「帮我找工作」**。

## 二上传 zip

不想用命令行：

```bash
python tools/build.py
```

`dist/` 下会生成四个包，在客户端的插件/技能页面直接上传对应那个：

| 文件 | 用途 | 大小 |
|---|---|---|
| `job-radar-workbuddy-expert.zip` | WorkBuddy 专家包（含 persona 与头像） | ~380 KB |
| `job-radar-doubao-expert.zip` | 豆包工作专家包 | ~380 KB |
| `job-radar-qwen-plugin.zip` | 千问办公插件包 | ~86 KB |
| `job-radar-skill.zip` | 通用单技能包（手动安装兜底） | ~85 KB |

## 三手动复制

任何客户端，只要能读到某个技能目录，把 `skills/job-radar/` **整个文件夹**复制进去即可，名字保持 `job-radar`：

```text
<客户端技能目录>/job-radar/
├── SKILL.md
├── references/
├── scripts/
└── assets/
```

## 各平台细节

### WorkBuddy

- 技能目录：`~/.workbuddy/skills/job-radar/`
- 装完重启客户端，左侧「技能」里应能看到 `job-radar`
- 想用专家形态（带 persona 与头像）：上传 `dist/job-radar-workbuddy-expert.zip`

### 千问办公

- 技能目录：`~/.qwenworkcn/skills/job-radar/`
- 装完重启，在「技能」页确认已启用
- 想用插件形态：`dist/job-radar-qwen-plugin.zip`（内含 `.qwenwork-plugin/plugin.json`，技能位于 `skills/job-radar`）；也可把解压后的 `job-radar/` 放到 `%USERPROFILE%\.qwenworkcn\plugins-custom\` 下重启
- 卡片提问用 `AskUserQuestion` / `interaction_ask`，检索用 `qwenwork_web_search`，脚本走 `mcp__workspace__bash`

### 豆包工作

- 默认落点：`~/.doubaowork/skills/job-radar/`
- **注意**：豆包工作不同版本的自定义技能/插件目录不完全一致。若重启后没看到技能，用 `dist/job-radar-doubao-expert.zip` 在插件页上传，或用 `--target-dir` 指定您这一版的目录
- 工具名映射见 `skills/job-radar/SKILL.md` §0.1（`interaction_ask` / `general_search` / `web_fetch` / `omni_device_use`）

## 升级与卸载

```bash
git pull
python install.py --force      # 旧版自动备份为 job-radar.bak
```

```bash
python install.py --uninstall          # 删除技能目录
python install.py --uninstall -p all   # 三个平台都删
```

**数据不会跟着删**：`~/.job-radar/` 里是您的画像与历史，需要清就手动删。想连数据一起重置：删掉该目录，下次运行会重新引导。

## 排查

| 现象 | 原因与处理 |
|---|---|
| 跑 `install.py` 提示找不到技能源目录 | 没在仓库根目录运行。`cd job-radar` 再跑 |
| 客户端里看不到 `job-radar` | ① 没重启客户端；② 装错目录 → `--list` 看落点，用 `--target-dir` 重装；③ 上传 zip 走插件页 |
| 说「你好」没反应 | 确认技能已启用；直接把 `SKILL.md` 里的首次对话话术手动触发：「帮我找工作」 |
| `python` 不是 3.9+ | Windows 用 `py -3 install.py`；macOS 用 `python3 install.py` |
| 脚本报 `python-docx` / `pypdf` 缺失 | `pip install pypdf python-docx`（只影响解析 PDF/Word 简历） |
| 打分结果全是 70–77 分、薪资全是「面议」 | `salary_text` 没入库。检查取数是否只拿到了标题；详见 `SKILL.md` §6.1 |
| 读不到浏览器页面 | 先按 `SKILL.md` §4.2 判断：工具查不了就说「看不到您的登录状态」，默认已登录继续查；仍拿不到再走移动版列表／公开页，标注「未核验」。**账号密码始终不需要发给任何人** |

更多问题见 [../README.md 常见问题](../README.md#常见问题) 与 [COMPLIANCE.md](COMPLIANCE.md)。
