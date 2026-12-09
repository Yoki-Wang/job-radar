## 这个 PR 做了什么

<!-- 一句话说清。改流程请引用 SKILL.md 的节号。 -->

## 类型

- [ ] 修 bug
- [ ] 新增站点手册
- [ ] 打分 / 匹配逻辑
- [ ] 话术与输出
- [ ] 平台适配
- [ ] 文档

## 自检

- [ ] `python tests/smoke_test.py` 全绿
- [ ] `python tools/build.py` 能产出四个包
- [ ] 只改了 `skills/job-radar/`（内容），没有在 `platforms/` 里复制内容
- [ ] 没有引入绕过风控、批量抓取、代投代聊的能力
- [ ] 没有写入任何真实个人信息（姓名、手机号、邮箱、住址、任职公司）
- [ ] 改了打分或话术的，同步更新了 `references/` 与 `CHANGELOG.md`
