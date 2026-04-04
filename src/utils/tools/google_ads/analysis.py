# utils/tools/google_ads/analysis.py

from typing import List, Dict
from collections import defaultdict


# =========================
# HELPERS
# =========================

def safe_div(a, b):
    return a / b if b != 0 else 0


def pct_change(new, old):
    if old == 0:
        return 0
    return ((new - old) / old) * 100


# =========================
# NORMALIZATION
# =========================

def normalize_rows(rows: List[Dict]) -> List[Dict]:
    normalized = []

    for r in rows:
        normalized.append({
            "campaign": r.get("campaign", "Unknown"),
            "impressions": int(r.get("impressions", 0)),
            "clicks": int(r.get("clicks", 0)),
            "conversions": float(r.get("conversions", 0)),
            "cost": float(r.get("cost", 0)),
            "date": r.get("date"),
        })

    return normalized


# =========================
# AGGREGATION
# =========================

def summarize_data(rows: List[Dict]) -> Dict:
    rows = normalize_rows(rows)

    total = {
        "impressions": 0,
        "clicks": 0,
        "conversions": 0,
        "cost": 0,
    }

    for r in rows:
        total["impressions"] += r["impressions"]
        total["clicks"] += r["clicks"]
        total["conversions"] += r["conversions"]
        total["cost"] += r["cost"]

    # derived metrics
    total["ctr"] = safe_div(total["clicks"], total["impressions"])
    total["cpc"] = safe_div(total["cost"], total["clicks"])
    total["cpa"] = safe_div(total["cost"], total["conversions"])

    return total


# =========================
# CAMPAIGN LEVEL
# =========================

def group_by_campaign(rows: List[Dict]) -> Dict:
    rows = normalize_rows(rows)

    campaigns = defaultdict(lambda: {
        "impressions": 0,
        "clicks": 0,
        "conversions": 0,
        "cost": 0,
    })

    for r in rows:
        c = campaigns[r["campaign"]]

        c["impressions"] += r["impressions"]
        c["clicks"] += r["clicks"]
        c["conversions"] += r["conversions"]
        c["cost"] += r["cost"]

    # add derived metrics
    for c in campaigns.values():
        c["ctr"] = safe_div(c["clicks"], c["impressions"])
        c["cpc"] = safe_div(c["cost"], c["clicks"])
        c["cpa"] = safe_div(c["cost"], c["conversions"])

    return dict(campaigns)


# =========================
# COMPARISON
# =========================

def compare_periods(rows_a: List[Dict], rows_b: List[Dict]) -> Dict:
    """
    A = current period
    B = previous period
    """

    summary_a = summarize_data(rows_a)
    summary_b = summarize_data(rows_b)

    comparison = {}

    for key in ["impressions", "clicks", "conversions", "cost", "ctr", "cpc", "cpa"]:
        comparison[key] = {
            "current": summary_a.get(key, 0),
            "previous": summary_b.get(key, 0),
            "change_pct": pct_change(summary_a.get(key, 0), summary_b.get(key, 0))
        }

    return {
        "summary": comparison,
        "campaigns": compare_campaigns(rows_a, rows_b)
    }


# =========================
# CAMPAIGN COMPARISON
# =========================

def compare_campaigns(rows_a: List[Dict], rows_b: List[Dict]) -> Dict:
    camp_a = group_by_campaign(rows_a)
    camp_b = group_by_campaign(rows_b)

    all_campaigns = set(camp_a.keys()).union(set(camp_b.keys()))

    result = {}

    for campaign in all_campaigns:
        a = camp_a.get(campaign, {})
        b = camp_b.get(campaign, {})

        result[campaign] = {
            "clicks_change_pct": pct_change(a.get("clicks", 0), b.get("clicks", 0)),
            "conversions_change_pct": pct_change(a.get("conversions", 0), b.get("conversions", 0)),
            "cost_change_pct": pct_change(a.get("cost", 0), b.get("cost", 0)),
        }

    return result


# =========================
# FINDINGS (IMPORTANT 🔥)
# =========================

def build_findings(comparison: Dict) -> List[str]:
    findings = []

    summary = comparison["summary"]

    # Example insights
    if summary["clicks"]["change_pct"] > 20:
        findings.append("Clicks increased significantly.")

    if summary["conversions"]["change_pct"] < -20:
        findings.append("Conversions dropped sharply.")

    if summary["cost"]["change_pct"] > 30:
        findings.append("Spend increased heavily.")

    if summary["cpa"]["change_pct"] > 25:
        findings.append("Cost per acquisition worsened.")

    return findings