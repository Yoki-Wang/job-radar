"""job-radar 公共工具：路径、IO、薪资/经验/学历解析。

数据根目录默认 ~/.job-radar（用户目录下），
可用环境变量 JOB_RADAR_HOME 或 --home 覆盖。
"""

import hashlib
import json
import os
import re
import sys
from datetime import date, datetime

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")

DEFAULT_HOME = os.path.expanduser(os.path.join("~", ".job-radar"))


# ---------------------------------------------------------------- paths / io

def data_home(override=None):
    home = override or os.environ.get("JOB_RADAR_HOME") or DEFAULT_HOME
    os.makedirs(home, exist_ok=True)
    os.makedirs(os.path.join(home, "runs"), exist_ok=True)
    return home


def path_in(home, name):
    return os.path.join(home, name)


def today_str():
    return date.today().isoformat()


def load_json(path, default=None):
    if not os.path.exists(path):
        return default
    with open(path, "r", encoding="utf-8-sig") as fh:
        return json.load(fh)


def save_json(path, obj):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(obj, fh, ensure_ascii=False, indent=2)


def read_jsonl(path):
    if not os.path.exists(path):
        return []
    rows = []
    with open(path, "r", encoding="utf-8-sig") as fh:
        for line in fh:
            line = line.strip()
            if not line:
                continue
            try:
                rows.append(json.loads(line))
            except json.JSONDecodeError:
                continue
    return rows


def write_jsonl(path, rows):
    os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        for row in rows:
            fh.write(json.dumps(row, ensure_ascii=False) + "\n")
    os.replace(tmp, path)


def load_rows(path):
    """同时接受 .json（数组）与 .jsonl。"""
    if path.lower().endswith(".json"):
        data = load_json(path, [])
        if isinstance(data, dict):
            data = data.get("jobs") or data.get("rows") or [data]
        return data
    return read_jsonl(path)


def fingerprint(job):
    raw = "|".join(
        str(job.get(k) or "").strip().lower()
        for k in ("title", "company", "city", "salary_text")
    )
    return hashlib.sha1(raw.encode("utf-8")).hexdigest()[:16]


# ---------------------------------------------------------------- 数值解析

_CN_UNIT = {"万": 10000, "千": 1000, "k": 1000, "K": 1000, "w": 10000, "W": 10000}
_NUM = re.compile(r"(\d+(?:\.\d+)?)\s*(万|千|k|K|w|W)?")
_NEGOTIABLE = ("面议", "面谈", "薪资面议", "negotiable")

_MONTH_WORKDAYS = 21.75
_DAY_HOURS = 8


def _to_number(value, unit):
    mult = _CN_UNIT.get(unit or "", 1)
    return float(value) * mult


def parse_salary(text):
    """解析薪资文案，返回统一为「月薪（元）」的区间。

    支持：20-30K·14薪 / 9千-1.2万/月 / 300-500/天 / 30元/小时 / 面议 / 20-25k
    """
    result = {
        "salary_min": None,
        "salary_max": None,
        "salary_months": None,
        "salary_type": "month",
    }
    if not text:
        return result
    raw = str(text).strip()
    if any(word in raw for word in _NEGOTIABLE):
        result["salary_type"] = "negotiable"
        return result

    months = re.search(r"[·\*x×]\s*(\d{1,2})\s*薪", raw)
    if months:
        result["salary_months"] = int(months.group(1))

    lowered = raw.lower()
    if "/天" in raw or "元/天" in raw or "日结" in raw or "/日" in raw:
        result["salary_type"] = "day"
    elif "小时" in raw or "元/时" in raw or "/时" in raw:
        result["salary_type"] = "hour"

    matches = _NUM.findall(raw)
    if not matches:
        return result

    # 中文薪资写法常见 "20-30K"：第一个数字没有单位，继承后一个的单位
    unit = ""
    for value, u in matches:
        if u:
            unit = u
            break
    nums = [_to_number(v, u or unit) for v, u in matches[:2]]
    lo, hi = (nums[0], nums[0]) if len(nums) == 1 else (nums[0], nums[1])
    if hi < lo:
        lo, hi = hi, lo

    # 明显是"月薪口径的整数"（如 20000-30000），保持原值
    if result["salary_type"] == "day":
        lo, hi = lo * _MONTH_WORKDAYS, hi * _MONTH_WORKDAYS
    elif result["salary_type"] == "hour":
        lo, hi = lo * _DAY_HOURS * _MONTH_WORKDAYS, hi * _DAY_HOURS * _MONTH_WORKDAYS

    result["salary_min"] = round(lo)
    result["salary_max"] = round(hi)
    return result


_EXP_PATTERNS = [
    (r"经验不限|不限经验|无经验", (0, 99)),
    (r"应届|在校|实习", (0, 0)),
    (r"(\d+)\s*-\s*(\d+)\s*年", None),
    (r"(\d+)\s*年以上", None),
    (r"(\d+)\s*年以内", None),
]


def parse_exp(text):
    """返回 (最低年限, 最高年限)。"""
    if not text:
        return (None, None)
    raw = str(text)
    for pattern, fixed in _EXP_PATTERNS:
        found = re.search(pattern, raw)
        if not found:
            continue
        if fixed:
            return fixed
        if "以上" in raw:
            return (int(found.group(1)), 99)
        if "以内" in raw:
            return (0, int(found.group(1)))
        return (int(found.group(1)), int(found.group(2)))
    return (None, None)


_EDU_LEVELS = [
    ("不限", 0), ("学历不限", 0), ("初中", 1), ("高中", 2), ("中专", 2),
    ("大专", 3), ("专科", 3), ("本科", 4), ("硕士", 5), ("研究生", 5), ("博士", 6),
]


def edu_rank(text):
    if not text:
        return None
    for word, rank in _EDU_LEVELS:
        if word in str(text):
            return rank
    return None


def days_since(date_str, ref=None):
    """'2026-12-01' / '2026-12-01 10:00' / '12-01' → 距今天数；解析不了返回 None。"""
    if not date_str:
        return None
    raw = str(date_str).strip().replace("/", "-")
    if raw in ("今天", "刚刚", "今日"):
        return 0
    if raw in ("昨天",):
        return 1
    found = re.search(r"(20\d{2})-(\d{1,2})-(\d{1,2})", raw)
    if not found:
        found = re.search(r"(\d{1,2})-(\d{1,2})", raw)
        if not found:
            return None
        month, day = int(found.group(1)), int(found.group(2))
        year = (ref or date.today()).year
    else:
        year, month, day = (int(x) for x in found.groups())
    try:
        then = date(year, month, day)
    except ValueError:
        return None
    return max((((ref or date.today()) - then).days), 0)


def nowstamp():
    return datetime.now().strftime("%Y-%m-%d %H:%M")


# ---------------------------------------------------------------- 输出

def print_table(headers, rows, max_width=28):
    widths = []
    for idx, head in enumerate(headers):
        cells = [str(row[idx]) if idx < len(row) else "" for row in rows]
        width = max([len(head)] + [len(c) for c in cells]) if cells else len(head)
        widths.append(min(width, max_width))

    def cut(text, width):
        text = str(text)
        return text if len(text) <= width else text[: max(width - 1, 0)] + "…"

    line = " | ".join(cut(h, widths[i]).ljust(widths[i]) for i, h in enumerate(headers))
    print(line)
    print("-+-".join("-" * w for w in widths))
    for row in rows:
        print(" | ".join(
            cut(row[i] if i < len(row) else "", widths[i]).ljust(widths[i])
            for i in range(len(headers))
        ))
