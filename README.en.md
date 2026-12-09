# Job Radar

**A job-hunting skill that runs inside your AI workspace: it finds roles that are still open, then tailors your resume to each one.**

Works with **WorkBuddy / Qwen Office / Doubao Work** — one set of content, three install commands.

**Available on the official WorkBuddy marketplace**: no need to clone this repo — search for **「找岗位改简历能手」** under Experts or Skills in the WorkBuddy client and install it there.

> **Current version 0.1.0 (pre-release)**: the main flows work and are covered by smoke tests, but this has not been validated end to end yet — prompts and data contracts may still change. Issues are welcome.

[中文说明](README.md) · [Install guide](docs/INSTALL.md) · [Architecture](docs/ARCHITECTURE.md) · [Privacy & compliance](docs/PRIVACY.md)

---

## What it does


| Capability           | Detail                                                                                                                                                                                                                                                                                                                          |
| -------------------- | ------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| **Find jobs**        | Asks six hard constraints with selectable cards (years of experience & team size, target roles, annual salary, commute, cities, other preferences), searches city by city for roles **still open**, then returns one report: profile card + brief, shortlist table, excluded companies, per-role resume rewrites, and a summary |
| **Screen employers** | Checks public sources (Maimai, Xiaohongshu, Weibo). Unpaid wages or forced unpaid overtime with evidence in the last 3 months → excluded; toxic culture, extreme overtime → kept but flagged ⚠️                                                                                                                                 |
| **Tailor resume**    | Per JD, returns `[Original] / [Rewrite] / [Evidence] / [Reason]` blocks. Only six operations allowed: reorder, merge, restructure, keyword alignment, cut redundancy, unify terminology. Gaps graded as packagable / learnable / real gap                                                                                       |
| **Scheduled patrol** | Runs a local pass at a fixed time and pushes only deltas (new roles, pay raises, relisted roles, changed JDs)                                                                                                                                                                                                                   |


**Core promise: wording and emphasis only — never fabricated experience.** No invented employers, projects, degrees, certificates, titles or numbers; no altered employment dates; no hidden gaps.

## Why it doesn't invent jobs

- **Open roles only.** Listings marked closed/offline/stopped are skipped; details pages without a normal apply entry, or showing "filled", are dropped and backfilled. If only N roles qualify, it says N.
- **Role direction is a starting point, not a filter.** Long titles are split into core function + niche terms; 2–3 query variants per direction are unioned; results are graded exact / same-family / adjacent and **all kept**, just ordered lower.
- **Scores that actually spread.** Eight Python scripts handle ingestion, dedup, scoring, commute estimation and report rendering. It self-checks salary coverage and score spread before delivering — a flat 70–77 board is treated as a failed run, not a report.
- **Traceable rewrites.** Every suggestion must cite the original line. No evidence, no suggestion.



## Quick start

Requires **Python 3.9+** (`pypdf`, `python-docx` optional, only for PDF/Word resumes).

```bash
git clone https://github.com/Yoki-Wang/job-radar.git
cd job-radar
python install.py            # auto-detect installed clients, install to all
```

On macOS/Linux you can also run `bash install.sh`; on Windows, `powershell -ExecutionPolicy Bypass -File .\install.ps1`.

```bash
python install.py --list                    # detect platforms & install status
python install.py -p workbuddy              # workbuddy | qwen | doubao | all
python install.py --target-dir ~/my/skills  # custom skills directory
python install.py --force                   # overwrite (old copy kept as job-radar.bak)
python install.py --uninstall               # remove skill, keep data
```

Then open your client and say **"你好"** (hello) or **"帮我找工作"** (find jobs for me).

**No terminal?** `python tools/build.py` produces four upload-ready packages in `dist/`:


| Package                               | For                         |
| ------------------------------------- | --------------------------- |
| `dist/job-radar-skill.zip`            | Generic single-skill bundle |
| `dist/job-radar-workbuddy-expert.zip` | WorkBuddy expert package    |
| `dist/job-radar-doubao-expert.zip`    | Doubao Work expert package  |
| `dist/job-radar-qwen-plugin.zip`      | Qwen Office plugin          |




## Flow

```
"你好" → self-introduction (verbatim, then stop and wait)
   ↓
Six card rounds: experience+team → target roles → salary+commute+cities → home address → other preferences → start
   ↓
Retrieval (send the BOSS login link → you log in locally → read the page → mobile list / public pages / semi-manual JD paste)
   ↓
One report with five blocks: profile+brief / shortlist / excluded companies / per-role rewrites / summary
   ↓
"再找一轮" for another round; "每天 9 点帮我找合适的岗位" for a daily local run
```



## What it never does

- **Never takes over your account**: you log in inside your own browser, credentials are never sent to the model, stored, or typed on your behalf.
- **Never applies, messages or greets on your behalf.** Read-only browsing: no favorites, no "chat now", no "interested".
- **No scrapers, no reverse-engineered APIs, no captcha bypass, no fingerprint spoofing, no reusing anyone's cookies.**
- **Never uploads your resume or address.** Everything stays in `~/.job-radar/`; phone numbers and emails are masked in reports.
- Never claims it applied for you, and never invents an experience you did not have.



## Where data lives

Default `~/.job-radar/` (`%USERPROFILE%\.job-radar\` on Windows), overridable via `--home` or `JOB_RADAR_HOME`.

```
profile.json            resume profile
intent.json             job intent (hard constraints + soft preferences)
jobs.jsonl              job store
scored.json             latest scoring result
recommend_history.json  round history (3-round no-repeat by default)
feedback.jsonl          interested / not-interested signals
raw/resume.txt          resume plain text
runs/                   per-round reports
```

Plain text, deletable at any time. Field definitions: [docs/DATA-SCHEMA.md](docs/DATA-SCHEMA.md).

## Repository layout

```
skills/job-radar/           ← single source of truth: SKILL.md + references + scripts + assets
platforms/workbuddy/        ← WorkBuddy expert adapter (manifest + persona + avatar)
platforms/doubao/           ← Doubao Work expert adapter
platforms/qwen/             ← Qwen Office plugin adapter
install.py / install.sh / install.ps1   ← one-command install
tools/build.py              ← assemble per-platform zips
tests/smoke_test.py         ← offline smoke tests
docs/                       ← install, architecture, data contract, privacy & compliance
```

Edit only `skills/job-radar/`; all three platforms follow. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## FAQ

**Do I need to log in to BOSS Zhipin?**
Yes for full data — BOSS only exposes complete salary and JD text once logged in (Liepin needs no login). The skill sends you the BOSS entry link, **you log in inside your own browser and keep the credentials**, then say "done" and it reads the page. If the login state cannot be read, it will not keep asking you to log in again. Declining is fine too: it falls back to public pages and marks the fields "unverified".

**Will it apply to the wrong job?**
No. Read-only: no apply, no chat, no messages.

**Why desktop only?**
Job boards have no personal open API; retrieval depends on your local browser and local scripts. Scheduled runs also need your machine on. Reports can be exported to mobile.

**Can I add more job boards?**
Yes. Add a site playbook per `skills/job-radar/references/sites/_template.md`; the main flow stays unchanged.

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Site playbooks, scoring weights and wording fixes are welcome. **Not accepted:** anything that bypasses rate limits or captchas, bulk-scrapes, or applies/messages on a user's behalf.

## License

[MIT](LICENSE). Copyright holder: `Yoki-Wang`.

> Disclaimer: this tool provides information retrieval and text-rewriting suggestions only — not career, legal or compensation advice. Job data and employer reputation come from public pages and public discussions, and may be stale or wrong. **Verify before you apply**, respect each job board's terms of service, and use at your own risk.

