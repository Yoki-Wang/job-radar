"""按简历画像与求职诉求给岗位打分排序。

用法：
    python score_jobs.py --profile <home>/profile.json --intent <home>/intent.json \
        --jobs <home>/jobs.jsonl --out <home>/scored.json --top 10

输出 scored.json：{generated_at, summary, filtered, jobs:[{...岗位, score, breakdown, conclusion, flags}]}
"""

import argparse
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from common import (  # noqa: E402
    data_home, days_since, edu_rank, load_json, load_rows, nowstamp,
    parse_exp, print_table, save_json, today_str,
)

WEIGHTS = {
    "direction": 30,
    "skills": 22,
    "salary": 14,
    "commute": 14,
    "seniority": 10,
    "platform": 6,
    "stability": 4,
}

# 技能词表：命中数与简历侧覆盖率的比值，用来估算 JD 要求被满足的程度
SKILL_LEXICON = {
    "product": [
        "需求分析", "需求评审", "需求管理", "产品设计", "产品规划", "原型", "prd",
        "用户研究", "用户调研", "竞品分析", "数据分析", "用户增长", "商业化",
        "项目管理", "跨部门", "版本迭代", "指标体系", "b端", "g端", "中台",
        "saas", "供应链", "电商", "crm", "erp", "会员", "交易", "支付",
        "风控", "定价", "履约", "结算", "营销", "推荐", "内容策略", "埋点",
    ],
    "tech": [
        "java", "python", "go", "前端", "后端", "数据库", "微服务", "分布式",
        "云原生", "docker", "k8s", "api", "架构", "算法", "大模型", "ai",
    ],
    "data": [
        "sql", "excel", "bi", "tableau", "power bi", "数据仓库", "ab测试",
        "ab 测试", "埋点", "指标体系", "dashboard", "报表",
    ],
    "ops": [
        "活动策划", "用户运营", "内容运营", "社群", "投放", "roi", "转化率",
        "私域", "渠道", "增长", "留存",
    ],
    "soft": [
        "沟通", "协调", "汇报", "团队管理", "带团队", "跨团队", "英文", "英语",
        "抗压", "owner", "闭环",
    ],
}
ALL_SKILLS = [word for group in SKILL_LEXICON.values() for word in group]

DEGREE_WORDS = {"博士": 6, "硕士": 5, "研究生": 5, "本科": 4, "大专": 3, "专科": 3, "高中": 2, "中专": 2}

MEDIATOR_WORDS = ("外包", "派遣", "驻场", "劳务", "人力资源", "中介", "代招")

LOW_LEVEL_WORDS = ("实习", "助理", "专员", "初级", "文员", "学徒")
HIGH_LEVEL_WORDS = ("总监", "vp", "副总裁", "总经理", "合伙人")

# 管理岗判定：标题里的这些词默认代表带团队；"经理"不算（中文里常只是职级名）
MANAGE_TITLE_WORDS = ("总监", "负责人", "主管", "团队长", "vp", "副总裁", "总经理", "合伙人")
MANAGE_JD_WORDS = ("带团队", "带领团队", "团队管理", "管理团队", "下属", "汇报人数",
                   "团队规模", "管理经验", "人员管理", "团队搭建")

# 站点信号：未收录的新站点按 1.0 中性处理，不会因为加了平台就吃亏
SITE_FRESHNESS = {"boss": 1.0, "liepin": 1.0, "yupao": 0.9, "manual": 0.85}


# ---------------------------------------------------------------- 打分

def profile_text(profile):
    return json.dumps(profile, ensure_ascii=False).lower()


def intent_of(intent, section):
    return (intent or {}).get(section) or {}


def salary_floors(hard):
    """统一薪资口径：返回月薪/年薪底线与用户选择的基准。"""
    basis = (hard.get("salary_basis") or "monthly").lower()
    months = hard.get("salary_months") or 12
    floor_m = hard.get("salary_floor_monthly")
    floor_a = hard.get("salary_floor_annual")
    if floor_m and not floor_a:
        floor_a = round(floor_m * months)
    if floor_a and not floor_m:
        floor_m = round(floor_a / 12)
    return {"basis": basis, "monthly": floor_m, "annual": floor_a, "months": months}


def effective_weights(intent):
    """不在意通勤且没有区县要求时，把通勤 14 分让给方向与技能。

    指定了区县时通勤维度仍要保留：此时它考核的是"公司地址是否落在您要的区"。
    """
    weights = dict(WEIGHTS)
    hard = intent_of(intent, "hard")
    relax_commute = (hard.get("commute_any")
                     or not (hard.get("max_commute_minutes") or hard.get("max_commute_km")))
    if relax_commute and not (hard.get("districts") or []):
        weights["commute"] = 0
        weights["direction"] += 8
        weights["skills"] += 6
    return weights


def user_years(intent, profile):
    """用户工龄区间：优先用引导时确认的目标工龄段，其次用简历年限 ±2。"""
    band = (intent.get("soft") or {}).get("experience_band") or {}
    lo, hi = band.get("min"), band.get("max")
    if lo is not None or hi is not None:
        return {"min": lo if lo is not None else 0, "max": hi if hi is not None else 99,
                "source": "intent"}
    years = ((profile or {}).get("basic") or {}).get("years_of_experience")
    if isinstance(years, (int, float)):
        return {"min": max(0, int(years) - 2), "max": int(years) + 2, "source": "profile"}
    return {}


def job_exp(job):
    lo, hi = job.get("exp_min"), job.get("exp_max")
    if lo is None and hi is None:
        lo, hi = parse_exp(job.get("exp_req") or job.get("experience") or "")
    return lo, hi


def is_manage_job(job):
    """返回 (是否管理岗, 判定依据)。"""
    title = (job.get("title") or "").lower()
    for word in MANAGE_TITLE_WORDS:
        if word in title:
            return True, f"标题含“{word}”"
    jd = job.get("jd_text") or ""
    for word in MANAGE_JD_WORDS:
        if word in jd:
            return True, f"JD 提到“{word}”"
    return False, ""


def job_district(job):
    district = (job.get("district") or "").strip()
    if district:
        return district
    for key in ("address_text", "location", "address"):
        value = (job.get(key) or "").strip()
        if value:
            return value
    return ""


def district_match(job, districts):
    """区县是否匹配；返回 (状态, 说明)，状态为 hit / miss / unknown。"""
    target = job_district(job)
    if not target:
        return "unknown", "公司地址未核验"
    for district in districts:
        if district and (district in target or target in district):
            return "hit", target
    return "miss", target


def hard_filter(job, intent, profile=None):
    """返回剔除原因列表；空列表表示通过。"""
    reasons = []
    hard = intent_of(intent, "hard")

    cities = hard.get("cities") or []
    job_city = (job.get("city") or "").strip()
    if not hard.get("cities_any") and cities and job_city:
        if not any(city in job_city or job_city in city for city in cities):
            reasons.append(f"城市不符（{job_city}）")

    floors = salary_floors(hard)
    salary_max = job.get("salary_max")
    if salary_max:
        if floors["basis"] == "annual" and floors["annual"]:
            months = job.get("salary_months") or floors["months"] or 12
            if salary_max * months < floors["annual"] * 0.8:
                reasons.append(f"年薪低于底线20%以上（{job.get('salary_text')}）")
        elif floors["monthly"] and salary_max < floors["monthly"] * 0.8:
            reasons.append(f"薪资低于底线20%以上（{job.get('salary_text')}）")

    edu_floor = hard.get("edu_floor")
    job_edu = edu_rank(job.get("edu_req"))
    floor_rank = DEGREE_WORDS.get(edu_floor or "")
    if floor_rank and job_edu and job_edu < floor_rank:
        reasons.append(f"学历不达标（{job.get('edu_req')}）")

    exclude = [w for w in (hard.get("exclude") or []) if w]
    haystack = " ".join([
        job.get("title") or "", job.get("company") or "",
        job.get("jd_text") or "", " ".join(job.get("skills") or []),
    ])
    for word in exclude:
        if word and word in haystack:
            reasons.append(f"命中排除项：{word}")

    negative = []
    for word in (intent.get("negative_terms") or []) + ((intent.get("hard") or {}).get("negative_terms") or []):
        if word and word not in negative:
            negative.append(word)
    title = job.get("title") or ""
    for word in negative:
        if word in title:
            reasons.append(f"岗位方向不符：{word}")

    soft = intent.get("soft") or {}
    if soft.get("target_family") or (intent.get("search_terms") or []):
        ratio, _ = score_direction(job, intent)
        if ratio <= 0.3:
            reasons.append("岗位方向不符（与目标岗位无交集）")

    band = user_years(intent, profile)
    exp_min, exp_max = job_exp(job)
    if band and exp_min is not None and exp_min > (band.get("max") or 99) + 3:
        reasons.append(
            f"工龄不符（岗位要求 {exp_min} 年以上，您为 {band.get('min')}-{band.get('max')} 年）"
        )

    if (soft.get("manage_required") or "ok") == "no":
        manage_flag, why = is_manage_job(job)
        if manage_flag:
            reasons.append(f"管理岗（{why}），您明确不做管理")

    districts = hard.get("districts") or []
    if districts and hard.get("districts_strict"):
        state, target = district_match(job, districts)
        if state == "miss":
            reasons.append(f"不在指定区县（{target}）")

    # 挂了超过一个月的岗位不要：发布/首次发现超过 publish_max_age_days（默认 30）
    max_age = hard.get("publish_max_age_days")
    if max_age is None:
        max_age = 30
    days = days_since(job.get("publish_time"))
    if days is None:
        days = days_since(job.get("first_seen"))
    if days is not None and days > max_age:
        reasons.append(f"发布已 {days} 天（超过 {max_age} 天）")

    size_floor = hard.get("company_size_min")
    if size_floor:
        size = scale_min(str((job.get("company_tags") or {}).get("scale") or ""))
        if size is not None and size < size_floor:
            reasons.append(f"公司规模低于 {size_floor} 人")

    age_floor = hard.get("company_age_min_years")
    if age_floor:
        years = company_age_years(job)
        if years is not None and years < age_floor:
            reasons.append(f"公司成立不足 {age_floor} 年")

    return reasons


def score_direction(job, intent):
    soft = intent_of(intent, "soft")
    title = (job.get("title") or "").lower()
    terms = [t for t in (intent.get("search_terms") or []) if t]
    target = soft.get("target_family") or ""
    if target:
        terms = [target] + terms

    hit_ratio = 0.0
    hit_term = ""
    for term in terms:
        term_l = term.lower()
        if term_l and term_l in title:
            ratio = min(1.0, 0.6 + 0.4 * len(term) / max(len(title), 1))
            if ratio > hit_ratio:
                hit_ratio, hit_term = ratio, term

    if not hit_ratio and target:
        for size in (2, 3):
            grams = {target[i:i + size] for i in range(len(target) - size + 1)}
            if any(gram.lower() in title for gram in grams if gram):
                hit_ratio = 0.5
                break
    if not hit_ratio:
        hit_ratio = 0.2

    seniority = [s.lower() for s in (soft.get("seniority") or [])]
    if seniority and any(word in title for word in seniority):
        hit_ratio = min(1.0, hit_ratio + 0.2)
    if any(word in title for word in LOW_LEVEL_WORDS):
        if any(word in ("高级", "负责人", "总监", "经理") for word in seniority):
            hit_ratio = min(hit_ratio, 0.5)
    if any(word in title for word in HIGH_LEVEL_WORDS) and seniority:
        if not any(word in title for word in seniority):
            hit_ratio = min(hit_ratio, 0.7)

    return hit_ratio, {"hit_term": hit_term, "title": job.get("title")}


def score_skills(job, profile):
    jd = (job.get("jd_text") or "") + " " + " ".join(job.get("skills") or [])
    if not jd.strip():
        return 0.6, {"required": 0, "covered": 0, "missing": [], "note": "JD 缺失，取中性分"}
    jd_l = jd.lower()
    ptx = profile_text(profile)
    required = [word for word in ALL_SKILLS if word in jd_l]
    if not required:
        return 0.6, {"required": 0, "covered": 0, "missing": [], "note": "JD 无可识别技能词"}
    covered = [word for word in required if word.lower() in ptx]
    missing = [word for word in required if word.lower() not in ptx]
    ratio = len(covered) / len(required)
    # 覆盖率偏低的现实岗位很常见，做一次温和放大，避免全挤在 0.2
    ratio = min(1.0, ratio * 1.25)
    return ratio, {"required": len(required), "covered": len(covered),
                   "missing": missing[:8], "hit": covered[:12]}


def score_seniority(job, intent, profile):
    """职级与工龄：既要看年限对不对得上，也要看是否符合带团队意愿。"""
    soft = intent_of(intent, "soft")
    band = user_years(intent, profile)
    exp_min, exp_max = job_exp(job)
    info = {
        "job_exp_min": exp_min,
        "job_exp_max": exp_max,
        "band_min": band.get("min"),
        "band_max": band.get("max"),
        "band_source": band.get("source"),
    }

    if not band or exp_min is None:
        ratio = 0.6
        info["note"] = "工龄信息不全，取中性分"
    else:
        lo, hi = band["min"], band["max"]
        if exp_min <= hi and (exp_max is None or exp_max >= lo):
            ratio = 1.0
        else:
            if exp_min > hi:
                gap = exp_min - hi
            else:
                gap = lo - (exp_max if exp_max is not None else lo)
            info["gap_years"] = gap
            ratio = 0.7 if gap <= 2 else (0.4 if gap <= 3 else 0.1)

    manage_req = soft.get("manage_required") or "ok"
    manage_flag, why = is_manage_job(job)
    info["manage_job"] = manage_flag
    info["manage_required"] = manage_req
    if manage_req == "no" and manage_flag:
        ratio = 0.0
        info["note"] = "管理岗与您的意愿冲突"
    elif manage_req == "yes":
        if manage_flag:
            ratio = min(1.0, ratio + 0.1)
        else:
            ratio = min(ratio, 0.35)
            info["note"] = "您要带团队，该岗位非管理岗"

    if soft.get("manage_prefer") and manage_flag:
        ratio = min(1.0, ratio + 0.15)
        info["note"] = "管理岗优先，加分"
    return ratio, info


def score_salary(job, intent):
    hard = intent_of(intent, "hard")
    floors = salary_floors(hard)
    info = {
        "salary_text": job.get("salary_text"),
        "basis": floors["basis"],
        "floor_monthly": floors["monthly"],
        "floor_annual": floors["annual"],
    }
    if job.get("salary_type") == "negotiable" or not job.get("salary_max"):
        info["note"] = "薪资面议/缺失，取中性分"
        return 0.55, info
    if not (floors["monthly"] or floors["annual"]):
        return 0.8, info

    if floors["basis"] == "annual" and floors["annual"]:
        months = job.get("salary_months") or floors["months"] or 12
        actual, target = job["salary_max"] * months, floors["annual"]
        info["job_annual"] = actual
    else:
        actual, target = job["salary_max"], floors["monthly"]

    ratio = actual / target if target else 1.0
    if ratio >= 1:
        return 1.0, info
    if ratio >= 0.9:
        return 0.67, info
    if ratio >= 0.8:
        return 0.33, info
    return 0.0, info


def score_commute(job, intent):
    hard = intent_of(intent, "hard")
    districts = [d for d in (hard.get("districts") or []) if d]
    if districts:
        state, target = district_match(job, districts)
        info = {"district_state": state, "job_district": target, "districts": districts}
        if state == "hit":
            return 1.0, info
        if state == "unknown":
            info["note"] = "公司地址未核验，取中性分"
            return 0.5, info
        info["note"] = "跨区，通勤需另行核实"
        return 0.3, info
    if hard.get("commute_any"):
        return 1.0, {"minutes": None, "limit": None, "note": "用户不在意通勤，该项不计分"}
    minutes = job.get("commute_minutes") or job.get("commute_est_minutes")
    limit = hard.get("max_commute_minutes") or 45
    if not minutes:
        return 0.53, {"minutes": None, "limit": limit, "note": "通勤未测算"}
    if minutes <= 30:
        return 1.0, {"minutes": minutes, "limit": limit}
    if minutes <= 45:
        return 0.67, {"minutes": minutes, "limit": limit}
    if minutes <= 60:
        return 0.33, {"minutes": minutes, "limit": limit}
    return 0.0, {"minutes": minutes, "limit": limit}


def score_platform(job, intent):
    soft = intent_of(intent, "soft")
    days = days_since(job.get("publish_time"))
    if days is None:
        days = days_since(job.get("first_seen"))
    if days is None:
        fresh = 0.6
    elif days <= 3:
        fresh = 1.0
    elif days <= 7:
        fresh = 0.85
    elif days <= 30:
        fresh = 0.6
    else:
        fresh = 0.3

    tags = job.get("company_tags") or {}
    scale = str(tags.get("scale") or "")
    funding = str(tags.get("funding") or "")
    bonus = 0.0
    if any(word in scale for word in ("1000", "500-999", "10000")):
        bonus += 0.08
    if funding and "未融资" not in funding and "未公开" not in funding:
        bonus += 0.05

    if job.get("publisher_type") == "headhunter" and not soft.get("allow_headhunter", True):
        fresh *= 0.6

    site = (job.get("site") or "").lower()
    if job.get("publisher_type") == "manual":
        site_factor = SITE_FRESHNESS["manual"]
    else:
        site_factor = SITE_FRESHNESS.get(site, 1.0)
    fresh *= site_factor

    return min(1.0, fresh + bonus), {"fresh_days": days, "scale": scale, "funding": funding,
                                     "site": site, "site_factor": site_factor}


def score_stability(job, intent, profile):
    soft = intent_of(intent, "soft")
    prefer = [w for w in (soft.get("industries_prefer") or []) if w]
    industry = str((job.get("company_tags") or {}).get("industry") or "")
    if prefer and industry and any(word in industry for word in prefer):
        base = 1.0
    elif industry:
        base = 0.7
    else:
        base = 0.5
    days = days_since(job.get("publish_time"))
    if days and days > 60:
        base -= 0.3
    jd = job.get("jd_text") or ""
    if jd and len(jd) < 120:
        base -= 0.2
    return max(0.0, min(1.0, base)), {"industry": industry, "jd_len": len(jd)}


def risk_flags(job, intent):
    flags = list(job.get("risk_flags") or [])
    def add(text):
        if text not in flags:
            flags.append(text)

    if job.get("salary_type") == "negotiable" or not job.get("salary_max"):
        add("薪资面议")
    if job.get("publisher_type") == "headhunter":
        add("猎头岗")
    if job.get("publisher_type") == "agency":
        add("中介/人力公司")
    hay = " ".join([job.get("title") or "", job.get("company") or "", job.get("jd_text") or ""])
    if any(word in hay for word in MEDIATOR_WORDS):
        add("疑似中介/外包")
    days = days_since(job.get("publish_time"))
    if days and days > 30:
        add(f"挂岗 {days} 天")
    jd = job.get("jd_text") or ""
    if jd and len(jd) < 120:
        add("JD 过短")
    if is_manage_job(job)[0]:
        add("管理岗")
    band = (intent_of(intent, "soft") or {}).get("experience_band") or {}
    exp_min, exp_max = job_exp(job)
    if exp_max is not None and band.get("min") and band["min"] >= exp_max + 3:
        add("超配·年限偏高")
    districts = [d for d in (intent_of(intent, "hard").get("districts") or []) if d]
    if districts:
        state, target = district_match(job, districts)
        if state == "unknown":
            add("公司地址未核验")
        elif state == "miss":
            add(f"跨区（{target}）")
    elif not (job.get("district") or job.get("address_text") or job.get("lat")):
        add("地址缺失")
    return flags


def commute_label(job):
    """表格里的通勤列：限定区县时显示区，而非分钟。"""
    detail = (job.get("breakdown") or {}).get("commute") or {}
    state = detail.get("district_state")
    if state == "hit":
        return detail.get("job_district") or "区内"
    if state == "miss":
        return f"跨区·{detail.get('job_district') or ''}".rstrip("·")
    if state == "unknown":
        return "地址未核验"
    minutes = job.get("commute_minutes") or job.get("commute_est_minutes")
    return f"{minutes}min" if minutes else "-"


def salary_label(job):
    """展示用薪资区间：优先用解析出的月薪区间（K = 千），否则退回原文。"""
    lo, hi = job.get("salary_min"), job.get("salary_max")
    if lo and hi:
        months = job.get("salary_months") or 12
        text = f"{round(lo / 1000)}-{round(hi / 1000)}K/月"
        if months > 12:
            text += f"·{months}薪"
        return text
    return (job.get("salary_text") or "").strip() or "面议"


def addr_label(job):
    """展示用地址：优先详细地址，其次城市+区，都没有就标未核验。"""
    for key in ("address_text", "location"):
        value = (job.get(key) or "").strip()
        if value:
            return value
    city = (job.get("city") or "").strip()
    district = (job.get("district") or "").strip()
    if city and district:
        return f"{city}·{district}"
    return city or district or "地址未核验"


def scale_min(scale):
    """把“20-99人”“500-999人”“1000人以上”转成人数下限；取不到返回 None。"""
    m = re.findall(r"(\d+)", scale or "")
    if not m:
        return None
    return int(m[0])


def company_age_years(job):
    """公司成立年限：优先 tags 里的成立年份，其次成立年限字段。"""
    tags = job.get("company_tags") or {}
    age = tags.get("company_age_years")
    if isinstance(age, (int, float)):
        return int(age)
    raw = str(tags.get("founded") or tags.get("found_date") or job.get("founded") or "")
    m = re.search(r"(19|20)\d{2}", raw)
    if m:
        years = int(today_str()[:4]) - int(m.group(0))
        if 0 <= years <= 60:
            return years
    return None


def conclusion_of(score):
    if score >= 80:
        return "投"
    if score >= 65:
        return "观望"
    return "不投"


def tier_of(ratio):
    """匹配档：精准（标题直接命中检索词/目标岗位）/ 同族（核心职能词命中、细分不同）/ 相邻（大类相近）。"""
    if ratio >= 0.7:
        return "精准"
    if ratio >= 0.45:
        return "同族"
    return "相邻"


def score_job(job, profile, intent):
    parts = {}
    points = 0.0
    weights = effective_weights(intent)
    for key, weight in weights.items():
        if key == "direction":
            ratio, detail = score_direction(job, intent)
        elif key == "skills":
            ratio, detail = score_skills(job, profile)
        elif key == "salary":
            ratio, detail = score_salary(job, intent)
        elif key == "commute":
            ratio, detail = score_commute(job, intent)
        elif key == "seniority":
            ratio, detail = score_seniority(job, intent, profile)
        elif key == "platform":
            ratio, detail = score_platform(job, intent)
        else:
            ratio, detail = score_stability(job, intent, profile)
        detail["ratio"] = round(ratio, 3)
        detail["points"] = round(ratio * weight, 1)
        parts[key] = detail
        points += ratio * weight

    scored = dict(job)
    scored["score"] = round(points, 1)
    scored["breakdown"] = parts
    scored["conclusion"] = conclusion_of(points)
    scored["match_tier"] = tier_of((parts.get("direction") or {}).get("ratio", 0))
    scored["flags"] = risk_flags(job, intent)
    return scored


# ---------------------------------------------------------------- 主流程

def main():
    parser = argparse.ArgumentParser(description="岗位打分排序")
    parser.add_argument("--profile", required=True)
    parser.add_argument("--intent", required=True)
    parser.add_argument("--jobs", required=True)
    parser.add_argument("--out")
    parser.add_argument("--home")
    parser.add_argument("--top", type=int, default=None,
                        help="展示条数；不传时取 intent.soft.top_n，再退默认 10")
    parser.add_argument("--explain", type=int, default=3)
    parser.add_argument("--include-gone", action="store_true")
    parser.add_argument("--history", help="推荐历史文件，默认 <home>/recommend_history.json")
    parser.add_argument("--record", action="store_true",
                        help="把本轮结果记入推荐历史（只有正式给用户的一轮才加；试跑/预览默认不写）")
    parser.add_argument("--no-record", action="store_true", help="兼容旧写法，等同于不写历史（默认即不写）")
    args = parser.parse_args()

    profile = load_json(args.profile)
    intent = load_json(args.intent)
    if not profile:
        raise SystemExit(f"缺少简历画像：{args.profile}（先完成建档）")
    if not intent:
        raise SystemExit(f"缺少求职诉求：{args.intent}（先完成建档）")
    if not ((intent.get("soft") or {}).get("target_family") or intent.get("search_terms")):
        raise SystemExit(
            "缺少目标岗位：intent.soft.target_family 与 intent.search_terms 都为空。"
            "先问清目标岗位（做什么、做几年、带不带人），再按 references/role-terms.md 生成检索词，否则无从判断匹配。"
        )

    jobs = load_rows(args.jobs)
    if not args.include_gone:
        jobs = [j for j in jobs if j.get("status", "active") != "gone"]

    # 连续 N 轮不重复推荐：读最近 (N-1) 轮推荐过的岗位，本轮先剔除
    hist_path = args.history or os.path.join(data_home(args.home), "recommend_history.json")
    history = load_json(hist_path, {"rounds": []}) or {"rounds": []}
    soft_cfg = intent.get("soft") or {}
    no_repeat = soft_cfg.get("no_repeat_rounds")
    if no_repeat is None:
        no_repeat = (intent.get("hard") or {}).get("no_repeat_rounds")
    try:
        no_repeat = int(no_repeat)
    except (TypeError, ValueError):
        no_repeat = 3
    prev_rounds = (history.get("rounds") or [])[-(no_repeat - 1):] if no_repeat > 1 else []
    banned = {k for r in prev_rounds for k in (r.get("job_keys") or []) if k}

    top_n = args.top or (intent.get("soft") or {}).get("top_n") or 10
    if not isinstance(top_n, int) or top_n <= 0:
        top_n = 10

    scored, filtered = [], []
    for job in jobs:
        if job.get("job_key") in banned:
            filtered.append({
                "job_key": job.get("job_key"),
                "title": job.get("title"),
                "company": job.get("company"),
                "reasons": [f"最近 {no_repeat} 轮内已推荐过，暂不重复"],
            })
            continue
        reasons = hard_filter(job, intent, profile)
        if reasons:
            filtered.append({
                "job_key": job.get("job_key"),
                "title": job.get("title"),
                "company": job.get("company"),
                "reasons": reasons,
            })
            continue
        scored.append(score_job(job, profile, intent))

    scored.sort(key=lambda j: (
        -j["score"],
        -(j.get("salary_max") or 0),
        j.get("breakdown", {}).get("platform", {}).get("fresh_days") if j.get("breakdown", {}).get("platform", {}).get("fresh_days") is not None else 999,
        j.get("commute_minutes") or j.get("commute_est_minutes") or 999,
    ))

    summary = {
        "total_input": len(jobs),
        "passed": len(scored),
        "filtered": len(filtered),
        "filter_reasons": {},
        "top_score": scored[0]["score"] if scored else None,
        "avg_score": round(sum(j["score"] for j in scored) / len(scored), 1) if scored else None,
    }
    for item in filtered:
        for reason in item["reasons"]:
            key = reason.split("（")[0].split("：")[0]
            summary["filter_reasons"][key] = summary["filter_reasons"].get(key, 0) + 1

    hard = intent_of(intent, "hard")
    soft = intent_of(intent, "soft")
    payload = {
        "generated_at": nowstamp(),
        "criteria": {
            "target_family": soft.get("target_family"),
            "top_n": top_n,
            "cities_any": bool(hard.get("cities_any")),
            "cities": hard.get("cities") or [],
            "districts": hard.get("districts") or [],
            "districts_strict": bool(hard.get("districts_strict")),
            "commute_any": bool(hard.get("commute_any")),
            "max_commute_minutes": hard.get("max_commute_minutes"),
            "max_commute_km": hard.get("max_commute_km"),
            "publish_max_age_days": hard.get("publish_max_age_days") or 30,
            "company_size_min": hard.get("company_size_min"),
            "company_age_min_years": hard.get("company_age_min_years"),
            "salary_basis": (hard.get("salary_basis") or "monthly"),
            "manage_required": soft.get("manage_required") or "ok",
            "experience_band": soft.get("experience_band") or user_years(intent, profile),
            "sites_enabled": intent.get("sites_enabled") or [],
            "no_repeat_rounds": no_repeat,
            "banned_by_history": len(banned),
        },
        "weights": effective_weights(intent),
        "summary": summary,
        "filtered": filtered,
        "jobs": scored,
    }

    out = args.out or os.path.join(data_home(args.home), "scored.json")
    save_json(out, payload)
    print(f"已写入：{out}")

    print(f"\n输入 {summary['total_input']} 条，通过 {summary['passed']} 条，剔除 {summary['filtered']} 条")
    if summary["filter_reasons"]:
        print("剔除原因：" + "，".join(f"{k} {v}" for k, v in summary["filter_reasons"].items()))

    top = scored[: top_n]
    if top:
        print()
        print_table(
            ["#", "岗位", "公司", "薪资", "地址", "匹配", "结论"],
            [
                [
                    idx + 1,
                    (j.get("title") or "")[:22],
                    (j.get("company") or "")[:16],
                    salary_label(j)[:14],
                    addr_label(j)[:20],
                    j["score"],
                    j["conclusion"],
                ]
                for idx, j in enumerate(top)
            ],
        )

    # 默认不写历史：试跑、预览、重排都不该占掉"最近 3 轮不重复"的名额，
    # 否则试跑会把自己正式那一轮挡在门外。只有显式 --record 才落盘。
    if args.record and not args.no_record:
        history.setdefault("rounds", []).append({
            "date": nowstamp(),
            "top_n": top_n,
            "job_keys": [j.get("job_key") for j in top if j.get("job_key")],
        })
        history["rounds"] = history["rounds"][-5:]
        save_json(hist_path, history)
        print(f"\n本轮已记入推荐历史：{hist_path}（保留最近 {len(history['rounds'])} 轮，最近 {no_repeat} 轮内不重复）")
    else:
        print("\n本次为预览，未记入推荐历史（不占用“最近几轮不重复”名额）。"
              "确认要作为正式一轮交付时，加 --record 再跑一次。")

    for idx, job in enumerate(scored[: args.explain], start=1):
        print(f"\n[{idx}] {job.get('title')} · {job.get('company')} · {salary_label(job)} · {addr_label(job)} · {job['score']} 分")
        for key, detail in job["breakdown"].items():
            print(f"  {key:<9} {detail['points']:>5} 分  ratio={detail['ratio']}")
        if job["flags"]:
            print("  风险：" + "、".join(job["flags"]))
        print(f"  链接：{job.get('url') or '-'}")


if __name__ == "__main__":
    main()
