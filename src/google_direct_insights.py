import os
from datetime import datetime
from collections import defaultdict

import requests
from dotenv import load_dotenv

# -----------------------------
# LOAD .ENV
# -----------------------------
load_dotenv()

OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
OPENAI_BASE_URL = os.getenv("OPENAI_BASE_URL", "https://openrouter.ai/api/v1")
MODEL_NAME = os.getenv("MODEL_NAME", "x-ai/grok-4.1-fast")
MODEL_TEMPERATURE = float(os.getenv("MODEL_TEMPERATURE", "0.2"))
MODEL_MAX_TOKENS = int(os.getenv("MODEL_MAX_TOKENS", "12000"))

DATA_FOLDER = "google_data_test"

# -----------------------------
# IMPORT GOOGLE DATA FUNCTIONS
# -----------------------------
# Assumes google_test.py is in the same folder
from google_test import (
    get_today_data,
    get_yesterday_data,
    get_last_7_days_data,
    get_last_30_days_data,
)

# -----------------------------
# FUNCTION REGISTRY
# -----------------------------
FETCH_FUNCTIONS = {
    "today": get_today_data,
    "yesterday": get_yesterday_data,
    "last7": get_last_7_days_data,
    "last30": get_last_30_days_data,
}


# -----------------------------
# HELPERS
# -----------------------------
def ensure_folder(folder_path: str):
    os.makedirs(folder_path, exist_ok=True)


def save_txt(text: str, filename: str):
    ensure_folder(DATA_FOLDER)
    path = os.path.join(DATA_FOLDER, filename)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    print(f"✅ Saved report to {path}")


def to_money(cost_micros):
    return round((cost_micros or 0) / 1_000_000, 2)


def safe_div(a, b):
    return a / b if b else 0


def pct_change(current, baseline):
    if baseline == 0:
        if current == 0:
            return 0.0
        return 100.0
    return round(((current - baseline) / baseline) * 100, 2)


# -----------------------------
# NORMALIZE RAW GOOGLE DATA
# -----------------------------
def normalize_google_rows(raw_data):
    """
    Input:
      [
        {"account": "...", "customer_id": "...", "data": [...]},
        ...
      ]

    Output:
      flat rows with derived fields
    """
    rows = []

    for account_block in raw_data:
        account_name = account_block.get("account")
        customer_id = account_block.get("customer_id")

        for row in account_block.get("data", []):
            impressions = row.get("impressions", 0) or 0
            clicks = row.get("clicks", 0) or 0
            cost = to_money(row.get("cost", 0))
            conversions = row.get("conversions", 0) or 0

            ctr = round(safe_div(clicks, impressions) * 100, 2)
            cpc = round(safe_div(cost, clicks), 2)
            cvr = round(safe_div(conversions, clicks) * 100, 2) if clicks > 0 else 0
            cpa = round(safe_div(cost, conversions), 2) if conversions > 0 else None
            efficiency_score = round(safe_div(conversions, cost), 4) if cost > 0 else 0

            rows.append({
                "account": account_name,
                "customer_id": customer_id,
                "campaign": row.get("campaign"),
                "impressions": impressions,
                "clicks": clicks,
                "cost": cost,
                "conversions": conversions,
                "ctr": ctr,
                "cpc": cpc,
                "cvr": cvr,
                "cpa": cpa,
                "efficiency_score": efficiency_score,
                "revenue_proxy": round(conversions * 100, 2),
            })

    return rows


# -----------------------------
# PERIOD SCALING
# -----------------------------
def dailyize_rows(rows, source_name):
    """
    To compare apples-to-apples:
    - today, yesterday => 1 day actual
    - last7 => divide by 7 to get daily baseline
    - last30 => divide by 30 to get daily baseline
    """
    days_map = {
        "today": 1,
        "yesterday": 1,
        "last7": 7,
        "last30": 30,
    }
    days = days_map.get(source_name, 1)

    if days == 1:
        return rows

    scaled = []
    for r in rows:
        impressions = r["impressions"] / days
        clicks = r["clicks"] / days
        cost = r["cost"] / days
        conversions = r["conversions"] / days

        ctr = round(safe_div(clicks, impressions) * 100, 2)
        cpc = round(safe_div(cost, clicks), 2)
        cvr = round(safe_div(conversions, clicks) * 100, 2) if clicks > 0 else 0
        cpa = round(safe_div(cost, conversions), 2) if conversions > 0 else None
        efficiency_score = round(safe_div(conversions, cost), 4) if cost > 0 else 0

        scaled.append({
            **r,
            "impressions": round(impressions, 2),
            "clicks": round(clicks, 2),
            "cost": round(cost, 2),
            "conversions": round(conversions, 2),
            "ctr": ctr,
            "cpc": cpc,
            "cvr": cvr,
            "cpa": cpa,
            "efficiency_score": efficiency_score,
            "revenue_proxy": round(conversions * 100, 2),
        })

    return scaled


# -----------------------------
# INTELLIGENCE FLAGS
# -----------------------------
def add_intelligence_flags(rows):
    enriched = []

    for r in rows:
        flags = []

        if r["cost"] > 50 and r["conversions"] == 0:
            flags.append("wasteful_spend")

        if r["clicks"] > 20 and r["conversions"] == 0:
            flags.append("traffic_not_converting")

        if r["impressions"] > 100 and r["ctr"] < 2:
            flags.append("low_ad_engagement")

        if r["cpc"] > 5:
            flags.append("expensive_clicks")

        if r["clicks"] > 10 and r["cvr"] < 2:
            flags.append("low_conversion_rate")

        if r["impressions"] > 1000 and r["clicks"] > 25 and r["conversions"] == 0:
            flags.append("high_visibility_no_leads")

        if r["ctr"] >= 3 and r["clicks"] >= 15 and r["conversions"] == 0:
            flags.append("post_click_problem_likely")

        if r["clicks"] >= 15 and r["cpc"] < 3 and r["conversions"] == 0:
            flags.append("cheap_traffic_no_results")

        if r["conversions"] > 0 and r["cpa"] is not None and r["cpa"] < 50:
            flags.append("efficient_lead_generator")

        enriched.append({
            **r,
            "flags": flags,
        })

    return enriched


# -----------------------------
# AGGREGATION
# -----------------------------
def summarize_rows(rows):
    total_impressions = sum(r["impressions"] for r in rows)
    total_clicks = sum(r["clicks"] for r in rows)
    total_cost = sum(r["cost"] for r in rows)
    total_conversions = sum(r["conversions"] for r in rows)

    ctr = round(safe_div(total_clicks, total_impressions) * 100, 2)
    cpc = round(safe_div(total_cost, total_clicks), 2)
    cvr = round(safe_div(total_conversions, total_clicks) * 100, 2) if total_clicks > 0 else 0
    cpa = round(safe_div(total_cost, total_conversions), 2) if total_conversions > 0 else None

    return {
        "impressions": round(total_impressions, 2),
        "clicks": round(total_clicks, 2),
        "cost": round(total_cost, 2),
        "conversions": round(total_conversions, 2),
        "ctr": ctr,
        "cpc": cpc,
        "cvr": cvr,
        "cpa": cpa,
    }


def group_by_campaign(rows):
    grouped = defaultdict(lambda: {
        "account": None,
        "campaign": None,
        "impressions": 0,
        "clicks": 0,
        "cost": 0,
        "conversions": 0,
        "flag_counts": defaultdict(int),
    })

    for r in rows:
        key = (r["account"], r["campaign"])
        grouped[key]["account"] = r["account"]
        grouped[key]["campaign"] = r["campaign"]
        grouped[key]["impressions"] += r["impressions"]
        grouped[key]["clicks"] += r["clicks"]
        grouped[key]["cost"] += r["cost"]
        grouped[key]["conversions"] += r["conversions"]

        for flag in r.get("flags", []):
            grouped[key]["flag_counts"][flag] += 1

    output = []
    for _, g in grouped.items():
        impressions = g["impressions"]
        clicks = g["clicks"]
        cost = g["cost"]
        conversions = g["conversions"]

        ctr = round(safe_div(clicks, impressions) * 100, 2)
        cpc = round(safe_div(cost, clicks), 2)
        cvr = round(safe_div(conversions, clicks) * 100, 2) if clicks > 0 else 0
        cpa = round(safe_div(cost, conversions), 2) if conversions > 0 else None
        efficiency_score = round(safe_div(conversions, cost), 4) if cost > 0 else 0

        output.append({
            "account": g["account"],
            "campaign": g["campaign"],
            "impressions": round(impressions, 2),
            "clicks": round(clicks, 2),
            "cost": round(cost, 2),
            "conversions": round(conversions, 2),
            "ctr": ctr,
            "cpc": cpc,
            "cvr": cvr,
            "cpa": cpa,
            "efficiency_score": efficiency_score,
            "flags": sorted(list(g["flag_counts"].keys())),
        })

    return output


def compare_summaries(current, baseline):
    return {
        "impressions_pct": pct_change(current["impressions"], baseline["impressions"]),
        "clicks_pct": pct_change(current["clicks"], baseline["clicks"]),
        "cost_pct": pct_change(current["cost"], baseline["cost"]),
        "conversions_pct": pct_change(current["conversions"], baseline["conversions"]),
        "ctr_pct": pct_change(current["ctr"], baseline["ctr"]),
        "cpc_pct": pct_change(current["cpc"], baseline["cpc"]),
        "cvr_pct": pct_change(current["cvr"], baseline["cvr"]),
        "cpa_pct": pct_change(
            current["cpa"] if current["cpa"] is not None else 0,
            baseline["cpa"] if baseline["cpa"] is not None else 0,
        ),
    }


# -----------------------------
# SPIKE DETECTION
# -----------------------------
def detect_spikes(current, baseline):
    spikes = {}

    for key in ["impressions", "clicks", "cost", "conversions"]:
        cur = current.get(key, 0)
        base = baseline.get(key, 0)

        if base == 0:
            if cur > 0:
                spikes[key] = "activity present now while baseline was zero"
            continue

        ratio = cur / base

        if ratio >= 2:
            spikes[key] = f"{round(ratio, 2)}x higher than baseline"
        elif ratio <= 0.5:
            spikes[key] = f"{round(ratio, 2)}x lower than baseline"

    return spikes


# -----------------------------
# CAMPAIGN COMPARISON
# -----------------------------
def compare_campaigns(current_rows, baseline_rows):
    current_map = {(r["account"], r["campaign"]): r for r in current_rows}
    baseline_map = {(r["account"], r["campaign"]): r for r in baseline_rows}

    keys = set(current_map.keys()) | set(baseline_map.keys())
    changes = []

    for key in keys:
        cur = current_map.get(key, {
            "account": key[0], "campaign": key[1],
            "impressions": 0, "clicks": 0, "cost": 0, "conversions": 0,
            "ctr": 0, "cpc": 0, "cvr": 0, "cpa": None, "efficiency_score": 0,
            "flags": [],
        })
        base = baseline_map.get(key, {
            "account": key[0], "campaign": key[1],
            "impressions": 0, "clicks": 0, "cost": 0, "conversions": 0,
            "ctr": 0, "cpc": 0, "cvr": 0, "cpa": None, "efficiency_score": 0,
            "flags": [],
        })

        changes.append({
            "account": key[0],
            "campaign": key[1],
            "current_impressions": cur["impressions"],
            "baseline_impressions": base["impressions"],
            "impressions_pct": pct_change(cur["impressions"], base["impressions"]),
            "current_clicks": cur["clicks"],
            "baseline_clicks": base["clicks"],
            "clicks_pct": pct_change(cur["clicks"], base["clicks"]),
            "current_cost": cur["cost"],
            "baseline_cost": base["cost"],
            "cost_pct": pct_change(cur["cost"], base["cost"]),
            "current_conversions": cur["conversions"],
            "baseline_conversions": base["conversions"],
            "conversions_pct": pct_change(cur["conversions"], base["conversions"]),
            "current_ctr": cur["ctr"],
            "baseline_ctr": base["ctr"],
            "ctr_pct": pct_change(cur["ctr"], base["ctr"]),
            "current_cvr": cur["cvr"],
            "baseline_cvr": base["cvr"],
            "cvr_pct": pct_change(cur["cvr"], base["cvr"]),
            "current_flags": cur.get("flags", []),
        })

    return changes


# -----------------------------
# BUSINESS SIGNALS
# -----------------------------
def build_business_signals(rows):
    total_cost = sum(r["cost"] for r in rows)
    total_clicks = sum(r["clicks"] for r in rows)
    total_conversions = sum(r["conversions"] for r in rows)

    waste_cost = sum(r["cost"] for r in rows if "wasteful_spend" in r["flags"])
    traffic_not_converting_cost = sum(r["cost"] for r in rows if "traffic_not_converting" in r["flags"])
    expensive_click_cost = sum(r["cost"] for r in rows if "expensive_clicks" in r["flags"])
    post_click_problem_cost = sum(r["cost"] for r in rows if "post_click_problem_likely" in r["flags"])

    converting_campaigns = [r for r in rows if r["conversions"] > 0]
    non_converting_campaigns = [r for r in rows if r["conversions"] == 0]

    return {
        "total_cost": round(total_cost, 2),
        "total_clicks": round(total_clicks, 2),
        "total_conversions": round(total_conversions, 2),
        "active_campaigns": len(rows),
        "converting_campaigns": len(converting_campaigns),
        "non_converting_campaigns": len(non_converting_campaigns),
        "wasted_spend": round(waste_cost, 2),
        "waste_percentage": round(safe_div(waste_cost, total_cost) * 100, 2),
        "traffic_not_converting_cost": round(traffic_not_converting_cost, 2),
        "expensive_click_cost": round(expensive_click_cost, 2),
        "post_click_problem_cost": round(post_click_problem_cost, 2),
        "avg_clicks_per_campaign": round(safe_div(total_clicks, len(rows)), 2) if rows else 0,
        "avg_cost_per_campaign": round(safe_div(total_cost, len(rows)), 2) if rows else 0,
    }


# -----------------------------
# DETERMINISTIC FINDINGS
# -----------------------------
def build_findings(current_rows, baseline_rows):
    findings = {}

    current_summary = summarize_rows(current_rows)
    baseline_summary = summarize_rows(baseline_rows)
    summary_change = compare_summaries(current_summary, baseline_summary)
    spikes = detect_spikes(current_summary, baseline_summary)

    current_campaign_rows = group_by_campaign(current_rows)
    baseline_campaign_rows = group_by_campaign(baseline_rows)

    campaign_changes = compare_campaigns(current_campaign_rows, baseline_campaign_rows)

    high_spend_no_leads = [
        r for r in current_rows
        if r["cost"] >= 50 and r["conversions"] == 0
    ]

    low_ctr = [
        r for r in current_rows
        if r["impressions"] >= 100 and r["ctr"] < 2.0
    ]

    costly_clicks_no_leads = [
        r for r in current_rows
        if r["clicks"] >= 10 and r["conversions"] == 0 and r["cpc"] >= 5
    ]

    post_click_problem_likely = [
        r for r in current_rows
        if "post_click_problem_likely" in r["flags"]
    ]

    efficient_lead_generators = [
        r for r in current_rows
        if "efficient_lead_generator" in r["flags"]
    ]

    biggest_click_gainers = sorted(
        campaign_changes, key=lambda x: x["clicks_pct"], reverse=True
    )[:10]

    biggest_click_decliners = sorted(
        campaign_changes, key=lambda x: x["clicks_pct"]
    )[:10]

    biggest_conv_decliners = sorted(
        campaign_changes, key=lambda x: x["conversions_pct"]
    )[:10]

    biggest_cvr_decliners = sorted(
        campaign_changes, key=lambda x: x["cvr_pct"]
    )[:10]

    findings["current_summary"] = current_summary
    findings["baseline_summary"] = baseline_summary
    findings["summary_change"] = summary_change
    findings["spikes"] = spikes
    findings["business_signals_current"] = build_business_signals(current_rows)
    findings["business_signals_baseline"] = build_business_signals(baseline_rows)

    findings["high_spend_no_leads"] = sorted(
        high_spend_no_leads, key=lambda x: x["cost"], reverse=True
    )[:15]

    findings["low_ctr"] = sorted(
        low_ctr, key=lambda x: x["impressions"], reverse=True
    )[:15]

    findings["costly_clicks_no_leads"] = sorted(
        costly_clicks_no_leads, key=lambda x: x["cost"], reverse=True
    )[:15]

    findings["post_click_problem_likely"] = sorted(
        post_click_problem_likely, key=lambda x: x["cost"], reverse=True
    )[:15]

    findings["efficient_lead_generators"] = sorted(
        efficient_lead_generators, key=lambda x: x["conversions"], reverse=True
    )[:15]

    findings["biggest_click_gainers"] = biggest_click_gainers
    findings["biggest_click_decliners"] = biggest_click_decliners
    findings["biggest_conv_decliners"] = biggest_conv_decliners
    findings["biggest_cvr_decliners"] = biggest_cvr_decliners

    return findings


# -----------------------------
# HUMAN-READABLE EVIDENCE
# -----------------------------
def findings_to_text(label_a, label_b, findings):
    s1 = findings["current_summary"]
    s0 = findings["baseline_summary"]
    ch = findings["summary_change"]
    bs1 = findings["business_signals_current"]
    bs0 = findings["business_signals_baseline"]

    normalization_note = f"""
IMPORTANT CONTEXT:
- {label_a} is the current comparison period.
- {label_b} is the baseline period.
- For fair comparison, multi-day baseline windows like last7 and last30 are converted into per-day averages.
- This means the baseline represents typical daily performance, not the raw total over 7 or 30 days.
- Differences below therefore reflect deviation from normal daily performance, not simple raw totals.
"""

    lines = []
    lines.append(normalization_note.strip())
    lines.append("")
    lines.append(f"Comparison: {label_a} vs {label_b}")
    lines.append("")

    lines.append("Overall metrics")
    lines.append(
        f"- {label_a}: impressions={s1['impressions']}, clicks={s1['clicks']}, cost={s1['cost']}, "
        f"conversions={s1['conversions']}, ctr={s1['ctr']}%, cpc={s1['cpc']}, cvr={s1['cvr']}%, cpa={s1['cpa']}"
    )
    lines.append(
        f"- {label_b}: impressions={s0['impressions']}, clicks={s0['clicks']}, cost={s0['cost']}, "
        f"conversions={s0['conversions']}, ctr={s0['ctr']}%, cpc={s0['cpc']}, cvr={s0['cvr']}%, cpa={s0['cpa']}"
    )
    lines.append("")

    lines.append("Percentage change")
    lines.append(f"- Impressions: {ch['impressions_pct']}%")
    lines.append(f"- Clicks: {ch['clicks_pct']}%")
    lines.append(f"- Cost: {ch['cost_pct']}%")
    lines.append(f"- Conversions: {ch['conversions_pct']}%")
    lines.append(f"- CTR: {ch['ctr_pct']}%")
    lines.append(f"- CPC: {ch['cpc_pct']}%")
    lines.append(f"- CVR: {ch['cvr_pct']}%")
    lines.append(f"- CPA: {ch['cpa_pct']}%")
    lines.append("")

    lines.append("Performance deviation signals")
    if findings.get("spikes"):
        for k, v in findings["spikes"].items():
            lines.append(f"- {k}: {v}")
    else:
        lines.append("- No major spike or collapse detected against baseline")
    lines.append("")

    lines.append("Business signals (current period)")
    for k, v in bs1.items():
        lines.append(f"- {k}: {v}")
    lines.append("")

    lines.append("Business signals (baseline period)")
    for k, v in bs0.items():
        lines.append(f"- {k}: {v}")
    lines.append("")

    lines.append("High spend but no leads")
    for item in findings["high_spend_no_leads"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | cost={item['cost']} | clicks={item['clicks']} | "
            f"conversions={item['conversions']} | ctr={item['ctr']}% | cvr={item['cvr']}% | flags={item['flags']}"
        )
    lines.append("")

    lines.append("Low CTR campaigns")
    for item in findings["low_ctr"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | impressions={item['impressions']} | "
            f"clicks={item['clicks']} | ctr={item['ctr']}% | flags={item['flags']}"
        )
    lines.append("")

    lines.append("Expensive clicks but no leads")
    for item in findings["costly_clicks_no_leads"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | cost={item['cost']} | clicks={item['clicks']} | "
            f"cpc={item['cpc']} | conversions={item['conversions']} | flags={item['flags']}"
        )
    lines.append("")

    lines.append("Likely post-click problems")
    for item in findings["post_click_problem_likely"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | ctr={item['ctr']}% | clicks={item['clicks']} | "
            f"conversions={item['conversions']} | cost={item['cost']} | flags={item['flags']}"
        )
    lines.append("")

    lines.append("Efficient lead generators")
    for item in findings["efficient_lead_generators"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | conversions={item['conversions']} | "
            f"cost={item['cost']} | cpa={item['cpa']} | cvr={item['cvr']}% | flags={item['flags']}"
        )
    lines.append("")

    lines.append("Biggest click gainers")
    for item in findings["biggest_click_gainers"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | clicks {item['baseline_clicks']} -> "
            f"{item['current_clicks']} ({item['clicks_pct']}%)"
        )
    lines.append("")

    lines.append("Biggest click decliners")
    for item in findings["biggest_click_decliners"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | clicks {item['baseline_clicks']} -> "
            f"{item['current_clicks']} ({item['clicks_pct']}%)"
        )
    lines.append("")

    lines.append("Biggest conversion decliners")
    for item in findings["biggest_conv_decliners"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | conversions {item['baseline_conversions']} -> "
            f"{item['current_conversions']} ({item['conversions_pct']}%)"
        )
    lines.append("")

    lines.append("Biggest CVR decliners")
    for item in findings["biggest_cvr_decliners"][:10]:
        lines.append(
            f"- {item['account']} | {item['campaign']} | cvr {item['baseline_cvr']}% -> "
            f"{item['current_cvr']}% ({item['cvr_pct']}%)"
        )

    return "\n".join(lines)


# -----------------------------
# LLM PROMPT
# -----------------------------
def build_llm_prompt(label_a, label_b, findings_text):
    return f"""
You are a senior paid-search performance strategist writing a detailed business report for a non-technical marketing stakeholder.

Your job is not to repeat metrics mechanically. Your job is to diagnose performance using the evidence.

Interpretation rules:
- The baseline period is normalized to daily averages. Treat it as typical daily performance.
- If current period is significantly higher or lower than baseline, interpret it as a spike or drop.
- Focus on deviation from baseline, not raw totals.
- Low CTR usually suggests weak ad relevance, weak offer clarity, poor targeting, or message mismatch.
- High clicks with zero conversions usually suggests traffic quality issues, landing-page mismatch, weak CTA, lead form friction, or tracking issues.
- High CPC usually suggests inefficient bidding, expensive auction conditions, or poor targeting efficiency.
- Low CVR means users are clicking but not becoming leads, so the issue is likely after the click.
- High spend with zero leads means money is being deployed without measurable business return in this window.
- If conversions are zero across many campaigns, explicitly mention the possibility of missing or broken tracking, but do not claim it as fact.
- If a campaign has strong CTR but still zero leads, emphasize probable post-click issues.
- If a campaign has strong conversions and low CPA, explain why it may deserve more budget.

You must write:
1. Executive summary
2. What changed from {label_b} to {label_a}
3. What went right
4. What went wrong
5. Why leads likely increased, decreased, or stayed flat
6. Which campaigns are likely wasting spend and why
7. Whether the problem looks more like traffic quality, ad engagement, or post-click conversion
8. What should be done immediately
9. What should be tested over the next 7 days
10. How to increase leads in a practical way
11. A stakeholder-friendly action plan with priorities: High / Medium / Low
12. A concrete tomorrow-morning checklist

Important rules:
- Use only the evidence provided
- Do not invent CRM data, landing-page analytics, keyword intent data, or call outcomes
- If the true reason cannot be proven from the numbers alone, say "likely reason"
- Write in plain English
- Be detailed, specific, and diagnostic
- Explain the business meaning of CTR, CPC, CVR, CPA, impressions, clicks, and conversions whenever useful
- Do not produce shallow bullet-only output

Evidence:
{findings_text}
"""


# -----------------------------
# LLM CALL
# -----------------------------
def call_llm(prompt):
    url = f"{OPENAI_BASE_URL}/chat/completions"
    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json",
    }
    payload = {
        "model": MODEL_NAME,
        "temperature": MODEL_TEMPERATURE,
        "max_tokens": MODEL_MAX_TOKENS,
        "messages": [
            {"role": "user", "content": prompt}
        ],
    }

    response = requests.post(url, headers=headers, json=payload, timeout=180)

    if response.status_code != 200:
        raise RuntimeError(f"LLM call failed: {response.status_code} | {response.text}")

    body = response.json()
    return body["choices"][0]["message"]["content"]


# -----------------------------
# FETCH + ANALYZE
# -----------------------------
def fetch_period(name):
    if name not in FETCH_FUNCTIONS:
        raise ValueError(f"Unsupported period: {name}. Use one of {list(FETCH_FUNCTIONS.keys())}")

    raw = FETCH_FUNCTIONS[name]()
    rows = normalize_google_rows(raw)
    rows = dailyize_rows(rows, name)
    rows = add_intelligence_flags(rows)
    return rows


def generate_detailed_report(period_a="today", period_b="yesterday"):
    rows_a = fetch_period(period_a)
    rows_b = fetch_period(period_b)

    findings = build_findings(rows_a, rows_b)
    evidence_text = findings_to_text(period_a, period_b, findings)
    prompt = build_llm_prompt(period_a, period_b, evidence_text)

    llm_report = call_llm(prompt)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    filename = f"detailed_insights_{period_a}_vs_{period_b}_{timestamp}.txt"

    final_text_parts = []
    final_text_parts.append("DETERMINISTIC EVIDENCE")
    final_text_parts.append("=" * 80)
    final_text_parts.append(evidence_text)
    final_text_parts.append("\n\nLLM REPORT")
    final_text_parts.append("=" * 80)
    final_text_parts.append(llm_report)

    final_text = "\n".join(final_text_parts)

    print(final_text)
    save_txt(final_text, filename)
    return final_text


# -----------------------------
# MAIN
# -----------------------------
if __name__ == "__main__":
    # Examples:
    # generate_detailed_report("today", "yesterday")
    # generate_detailed_report("today", "last7")
    # generate_detailed_report("yesterday", "last7")
    # generate_detailed_report("today", "last30")

    generate_detailed_report("yesterday", "last7")