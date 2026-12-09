#!/usr/bin/env python3
"""冒烟测试：不联网、不依赖第三方库，验证「装完就能跑」。

覆盖：
1. 所有脚本可编译（py_compile）
2. check_setup.py 在空目录给出 intake
3. job_store.py 入库 → score_jobs.py 打分 → scored.json 有分且能拉开
4. 三份平台 manifest 可解析、SKILL.md frontmatter 合规

用法：python tests/smoke_test.py      （或 pytest tests/）
"""

from __future__ import annotations

import json
import py_compile
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skills" / "job-radar" / "scripts"
PY = sys.executable

PROFILE = {
    "schema_version": 1,
    "basic": {"city": "上海", "years_of_experience": 8, "target_family": "产品经理"},
    "education": [{"school": "示例大学", "degree": "本科", "full_time": True}],
    "experience": [
        {
            "company": "示例科技",
            "title": "高级产品经理",
            "start": "2019-03",
            "end": "至今",
            "duration_months": 60,
            "team_size": 5,
            "highlights": ["负责信贷产品线，主导额度系统重构"],
            "quantified_results": ["审批时效缩短 40%"],
            "skills_used": ["需求分析", "数据分析"],
        }
    ],
    "skills": [{"name": "SQL", "level": "熟练"}, {"name": "Axure", "level": "熟悉"}],
    "constraints": {},
    "gaps": [],
    "red_flags": [],
}

INTENT = {
    "schema_version": 1,
    "hard": {
        "cities": ["上海"],
        "salary_floor_input": 40000,
        "salary_floor_monthly": 40000,
        "salary_floor_annual": 480000,
        "commute_any": True,
    },
    "soft": {
        "target_family": "产品经理",
        "manage_required": "any",
        "top_n": 10,
        "no_repeat_rounds": 3,
    },
    "search_terms": ["产品经理", "信贷产品经理", "B端产品经理"],
    "negative_terms": [],
    "home_base": {"text": "上海市徐汇区"},
    "sites_enabled": ["boss", "liepin"],
}


def _job(i: int, title: str, salary_min: int, salary_max: int) -> dict:
    return {
        "job_key": f"test-{i}",
        "site": "boss",
        "url": f"https://example.com/job/{i}",
        "title": title,
        "company": f"示例公司{i}",
        "city": "上海",
        "district": "徐汇区",
        "salary_text": f"{salary_min // 1000}-{salary_max // 1000}K",
        "salary_min": salary_min,
        "salary_max": salary_max,
        "salary_months": 12,
        "exp_min": 3,
        "exp_max": 5,
        "edu_req": "本科",
        "jd_text": "负责信贷产品需求分析、额度系统设计，熟悉风控流程与数据分析。",
        "skills": ["需求分析", "数据分析", "SQL"],
        "publish_time": "2026-12-08",
        "status": "active",
    }


class SmokeTest(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name)

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def run_script(self, name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run(
            [PY, str(SCRIPTS / name), *args],
            capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=120,
        )

    def test_scripts_compile(self) -> None:
        scripts = sorted(SCRIPTS.glob("*.py"))
        self.assertGreaterEqual(len(scripts), 8, "脚本数量异常")
        for s in scripts:
            py_compile.compile(str(s), doraise=True, cfile=str(self.home / (s.stem + ".pyc")))

    def test_check_setup_fresh_home(self) -> None:
        proc = self.run_script("check_setup.py", "--home", str(self.home / "data"))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["next_step"], "intake")
        self.assertIn("intent", out["missing"])

    def test_check_setup_ready(self) -> None:
        home = self.home / "data"
        home.mkdir()
        (home / "profile.json").write_text(json.dumps(PROFILE, ensure_ascii=False), encoding="utf-8")
        (home / "intent.json").write_text(json.dumps(INTENT, ensure_ascii=False), encoding="utf-8")
        proc = self.run_script("check_setup.py", "--home", str(home))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        out = json.loads(proc.stdout)
        self.assertIn(out["next_step"], {"first_run", "ready"})

    def test_store_and_score(self) -> None:
        home = self.home / "data"
        home.mkdir()
        (home / "profile.json").write_text(json.dumps(PROFILE, ensure_ascii=False), encoding="utf-8")
        (home / "intent.json").write_text(json.dumps(INTENT, ensure_ascii=False), encoding="utf-8")

        jobs = [
            _job(1, "信贷产品经理", 45000, 60000),
            _job(2, "产品经理（消费金融）", 30000, 38000),
            _job(3, "B端产品负责人", 55000, 70000),
        ]
        feed = home / "new_jobs.jsonl"
        feed.write_text("\n".join(json.dumps(j, ensure_ascii=False) for j in jobs), encoding="utf-8")

        proc = self.run_script("job_store.py", "upsert", "--db", str(home / "jobs.jsonl"), "--in", str(feed))
        self.assertEqual(proc.returncode, 0, proc.stderr)
        stored = (home / "jobs.jsonl").read_text(encoding="utf-8").strip().splitlines()
        self.assertEqual(len(stored), 3, "入库条数不对")

        out = home / "scored.json"
        proc = self.run_script(
            "score_jobs.py",
            "--profile", str(home / "profile.json"),
            "--intent", str(home / "intent.json"),
            "--jobs", str(home / "jobs.jsonl"),
            "--out", str(out),
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertTrue(out.exists(), "未生成 scored.json")

        data = json.loads(out.read_text(encoding="utf-8"))
        rows = data.get("jobs") or data.get("items") or data
        if isinstance(rows, dict):
            rows = list(rows.values())
        self.assertTrue(rows, "打分结果为空")
        scores = [r.get("score", 0) for r in rows if isinstance(r, dict)]
        self.assertTrue(scores, "没有可用的 score 字段")
        self.assertGreater(max(scores) - min(scores), 0, "分数没有拉开（可能是薪资字段没入库）")

    def test_manifests_and_frontmatter(self) -> None:
        for rel in [
            "platforms/workbuddy/.codebuddy-plugin/plugin.json",
            "platforms/doubao/plugin.json",
            "platforms/qwen/.qwenwork-plugin/plugin.json",
        ]:
            p = ROOT / rel
            self.assertTrue(p.exists(), f"缺少 {rel}")
            data = json.loads(p.read_text(encoding="utf-8"))
            self.assertEqual(data["name"], "job-radar")
            self.assertIn("version", data)

        skill_md = (ROOT / "skills" / "job-radar" / "SKILL.md").read_text(encoding="utf-8")
        self.assertTrue(skill_md.startswith("---"), "SKILL.md 缺少 frontmatter")
        head = skill_md.split("---")[1]
        self.assertIn("name: job-radar", head)
        self.assertIn("description:", head)

    def test_no_platform_lockin(self) -> None:
        """单一真源里不应残留某个平台的默认数据目录。"""
        for p in (ROOT / "skills" / "job-radar" / "scripts").glob("*.py"):
            text = p.read_text(encoding="utf-8")
            self.assertNotIn("QwenWork", text, f"{p.name} 仍写死千问数据目录")


if __name__ == "__main__":
    unittest.main(verbosity=2)
