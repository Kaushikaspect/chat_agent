import json
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from google.ads.googleads.client import GoogleAdsClient


# =========================================================
# CONFIG
# =========================================================
CONFIG = {
    "developer_token": os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
    "client_id": os.getenv("GOOGLE_ADS_CLIENT_ID"),
    "client_secret": os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
    "refresh_token": os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
    "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"),
    "use_proto_plus": True,
}

CUSTOMER_ID = os.getenv("GOOGLE_ADS_CUSTOMER_ID")


# =========================================================
# CLIENT
# =========================================================
def get_client() -> GoogleAdsClient:
    return GoogleAdsClient.load_from_dict(CONFIG)


# =========================================================
# HELPERS
# =========================================================
def micros_to_currency(value: Optional[int]) -> float:
    if not value:
        return 0.0
    return round(value / 1_000_000, 2)


def safe_float(value: Any) -> float:
    if value is None:
        return 0.0
    return float(value)


def safe_int(value: Any) -> int:
    if value is None:
        return 0
    return int(value)


def get_date(days_ago: int = 0) -> str:
    return (datetime.today() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def get_range(days: int):
    end = datetime.today().date()
    start = end - timedelta(days=days)
    return str(start), str(end)


def save_to_json(data: Any, function_name: str) -> None:
    folder = "google_data_test"
    os.makedirs(folder, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(folder, f"{function_name}_{timestamp}.json")

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"✅ Saved to {file_path}")


def validate_config() -> None:
    missing = []
    for key, value in CONFIG.items():
        if key != "use_proto_plus" and not value:
            missing.append(key)

    if not CUSTOMER_ID:
        missing.append("GOOGLE_ADS_CUSTOMER_ID")

    if missing:
        raise ValueError(f"Missing required environment variables/config values: {missing}")


# =========================================================
# GOOGLE ADS CORE
# =========================================================
def run_query(customer_id: str, query: str):
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")
    return ga_service.search(customer_id=customer_id, query=query)


def get_child_accounts() -> List[Dict[str, str]]:
    """
    Get level-1 child accounts under manager account.
    If no child accounts are found, we fall back to the root customer itself.
    """
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")

    query = """
        SELECT
            customer_client.client_customer,
            customer_client.descriptive_name,
            customer_client.manager,
            customer_client.level
        FROM customer_client
        WHERE customer_client.level = 1
    """

    response = ga_service.search(customer_id=CUSTOMER_ID, query=query)

    accounts = []
    for row in response:
        customer_id = str(row.customer_client.client_customer).replace("customers/", "")
        accounts.append({
            "customer_id": customer_id,
            "name": row.customer_client.descriptive_name or f"Account {customer_id}"
        })

    if not accounts:
        accounts.append({
            "customer_id": CUSTOMER_ID,
            "name": f"Account {CUSTOMER_ID}"
        })

    return accounts


# =========================================================
# BREAKDOWN QUERIES
# =========================================================
def get_campaign_day_breakdown(customer_id: str, breakdown_date: str) -> List[Dict[str, Any]]:
    query = f"""
        SELECT
            segments.date,
            campaign.id,
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.ctr,
            metrics.average_cpc,
            metrics.average_cpm,
            metrics.cost_per_conversion
        FROM campaign
        WHERE segments.date = '{breakdown_date}'
        ORDER BY metrics.cost_micros DESC
    """

    response = run_query(customer_id, query)

    rows = []
    for row in response:
        rows.append({
            "date": str(row.segments.date),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "impressions": safe_int(row.metrics.impressions),
            "clicks": safe_int(row.metrics.clicks),
            "cost_micros": safe_int(row.metrics.cost_micros),
            "spend": micros_to_currency(row.metrics.cost_micros),
            "conversions": safe_float(row.metrics.conversions),
            "conversion_value": safe_float(row.metrics.conversions_value),
            "ctr": round(safe_float(row.metrics.ctr), 4),
            "average_cpc": micros_to_currency(row.metrics.average_cpc),
            "average_cpm": micros_to_currency(row.metrics.average_cpm),
            "cost_per_conversion": micros_to_currency(row.metrics.cost_per_conversion),
        })

    return rows


def get_device_day_breakdown(customer_id: str, breakdown_date: str) -> List[Dict[str, Any]]:
    query = f"""
        SELECT
            segments.date,
            segments.device,
            campaign.id,
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions
        FROM campaign
        WHERE segments.date = '{breakdown_date}'
        ORDER BY metrics.cost_micros DESC
    """

    response = run_query(customer_id, query)

    rows = []
    for row in response:
        rows.append({
            "date": str(row.segments.date),
            "device": str(row.segments.device),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "impressions": safe_int(row.metrics.impressions),
            "clicks": safe_int(row.metrics.clicks),
            "spend": micros_to_currency(row.metrics.cost_micros),
            "conversions": safe_float(row.metrics.conversions),
        })

    return rows


def get_hourly_day_breakdown(customer_id: str, breakdown_date: str) -> List[Dict[str, Any]]:
    query = f"""
        SELECT
            segments.date,
            segments.hour,
            campaign.id,
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions
        FROM campaign
        WHERE segments.date = '{breakdown_date}'
        ORDER BY segments.hour ASC
    """

    response = run_query(customer_id, query)

    rows = []
    for row in response:
        rows.append({
            "date": str(row.segments.date),
            "hour": safe_int(row.segments.hour),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "impressions": safe_int(row.metrics.impressions),
            "clicks": safe_int(row.metrics.clicks),
            "spend": micros_to_currency(row.metrics.cost_micros),
            "conversions": safe_float(row.metrics.conversions),
        })

    return rows


def get_keyword_day_breakdown(customer_id: str, breakdown_date: str) -> List[Dict[str, Any]]:
    query = f"""
        SELECT
            segments.date,
            campaign.id,
            campaign.name,
            ad_group.id,
            ad_group.name,
            ad_group_criterion.criterion_id,
            ad_group_criterion.keyword.text,
            ad_group_criterion.keyword.match_type,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions,
            metrics.ctr,
            metrics.average_cpc
        FROM keyword_view
        WHERE segments.date = '{breakdown_date}'
        ORDER BY metrics.clicks DESC
    """

    response = run_query(customer_id, query)

    rows = []
    for row in response:
        keyword_text = None
        match_type = None

        try:
            keyword_text = row.ad_group_criterion.keyword.text
        except Exception:
            keyword_text = None

        try:
            match_type = str(row.ad_group_criterion.keyword.match_type)
        except Exception:
            match_type = None

        rows.append({
            "date": str(row.segments.date),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "ad_group_id": str(row.ad_group.id),
            "ad_group_name": row.ad_group.name,
            "criterion_id": str(row.ad_group_criterion.criterion_id),
            "keyword": keyword_text,
            "match_type": match_type,
            "impressions": safe_int(row.metrics.impressions),
            "clicks": safe_int(row.metrics.clicks),
            "spend": micros_to_currency(row.metrics.cost_micros),
            "conversions": safe_float(row.metrics.conversions),
            "ctr": round(safe_float(row.metrics.ctr), 4),
            "average_cpc": micros_to_currency(row.metrics.average_cpc),
        })

    return rows


def get_campaign_range_data(customer_id: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    query = f"""
        SELECT
            segments.date,
            campaign.id,
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value
        FROM campaign
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY segments.date ASC, metrics.cost_micros DESC
    """

    response = run_query(customer_id, query)

    rows = []
    for row in response:
        rows.append({
            "date": str(row.segments.date),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "impressions": safe_int(row.metrics.impressions),
            "clicks": safe_int(row.metrics.clicks),
            "spend": micros_to_currency(row.metrics.cost_micros),
            "conversions": safe_float(row.metrics.conversions),
            "conversion_value": safe_float(row.metrics.conversions_value),
        })

    return rows


# =========================================================
# AGGREGATION
# =========================================================
def aggregate_summary(campaign_rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total_impressions = sum(row["impressions"] for row in campaign_rows)
    total_clicks = sum(row["clicks"] for row in campaign_rows)
    total_spend = round(sum(row["spend"] for row in campaign_rows), 2)
    total_conversions = round(sum(row["conversions"] for row in campaign_rows), 2)
    total_conversion_value = round(sum(row["conversion_value"] for row in campaign_rows), 2)

    ctr_percent = round((total_clicks / total_impressions) * 100, 2) if total_impressions else 0.0
    avg_cpc = round(total_spend / total_clicks, 2) if total_clicks else 0.0
    cpa = round(total_spend / total_conversions, 2) if total_conversions else 0.0
    conversion_rate_percent = round((total_conversions / total_clicks) * 100, 2) if total_clicks else 0.0
    roas = round(total_conversion_value / total_spend, 2) if total_spend else 0.0

    return {
        "impressions": total_impressions,
        "clicks": total_clicks,
        "spend": total_spend,
        "conversions": total_conversions,
        "conversion_value": total_conversion_value,
        "ctr_percent": ctr_percent,
        "avg_cpc": avg_cpc,
        "cpa": cpa,
        "conversion_rate_percent": conversion_rate_percent,
        "roas": roas,
    }


def aggregate_device_summary(device_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    device_map: Dict[str, Dict[str, Any]] = {}

    for row in device_rows:
        device = row["device"]
        if device not in device_map:
            device_map[device] = {
                "device": device,
                "impressions": 0,
                "clicks": 0,
                "spend": 0.0,
                "conversions": 0.0,
            }

        device_map[device]["impressions"] += row["impressions"]
        device_map[device]["clicks"] += row["clicks"]
        device_map[device]["spend"] += row["spend"]
        device_map[device]["conversions"] += row["conversions"]

    result = []
    for device, vals in device_map.items():
        impressions = vals["impressions"]
        clicks = vals["clicks"]
        spend = round(vals["spend"], 2)
        conversions = round(vals["conversions"], 2)

        result.append({
            "device": device,
            "impressions": impressions,
            "clicks": clicks,
            "spend": spend,
            "conversions": conversions,
            "ctr_percent": round((clicks / impressions) * 100, 2) if impressions else 0.0,
            "avg_cpc": round(spend / clicks, 2) if clicks else 0.0,
            "cpa": round(spend / conversions, 2) if conversions else 0.0,
        })

    result.sort(key=lambda x: x["spend"], reverse=True)
    return result


def aggregate_hourly_summary(hourly_rows: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    hour_map: Dict[int, Dict[str, Any]] = {}

    for row in hourly_rows:
        hour = row["hour"]
        if hour not in hour_map:
            hour_map[hour] = {
                "hour": hour,
                "impressions": 0,
                "clicks": 0,
                "spend": 0.0,
                "conversions": 0.0,
            }

        hour_map[hour]["impressions"] += row["impressions"]
        hour_map[hour]["clicks"] += row["clicks"]
        hour_map[hour]["spend"] += row["spend"]
        hour_map[hour]["conversions"] += row["conversions"]

    result = []
    for hour, vals in sorted(hour_map.items()):
        impressions = vals["impressions"]
        clicks = vals["clicks"]
        spend = round(vals["spend"], 2)
        conversions = round(vals["conversions"], 2)

        result.append({
            "hour": hour,
            "impressions": impressions,
            "clicks": clicks,
            "spend": spend,
            "conversions": conversions,
            "ctr_percent": round((clicks / impressions) * 100, 2) if impressions else 0.0,
            "avg_cpc": round(spend / clicks, 2) if clicks else 0.0,
            "cpa": round(spend / conversions, 2) if conversions else 0.0,
        })

    return result


def get_top_campaigns(campaign_rows: List[Dict[str, Any]], top_n: int = 10) -> List[Dict[str, Any]]:
    rows = sorted(campaign_rows, key=lambda x: x["spend"], reverse=True)
    return rows[:top_n]


def get_top_keywords(keyword_rows: List[Dict[str, Any]], top_n: int = 10) -> List[Dict[str, Any]]:
    rows = sorted(keyword_rows, key=lambda x: x["clicks"], reverse=True)
    return rows[:top_n]


# =========================================================
# FULL DASHBOARD PAYLOAD
# =========================================================
def build_dashboard_graph_breakdown_data(
    customer_id: str,
    account_name: str,
    breakdown_date: str,
) -> Dict[str, Any]:
    campaign_rows = get_campaign_day_breakdown(customer_id, breakdown_date)
    device_rows = get_device_day_breakdown(customer_id, breakdown_date)
    hourly_rows = get_hourly_day_breakdown(customer_id, breakdown_date)
    keyword_rows = get_keyword_day_breakdown(customer_id, breakdown_date)

    summary = aggregate_summary(campaign_rows)
    device_summary = aggregate_device_summary(device_rows)
    hourly_summary = aggregate_hourly_summary(hourly_rows)
    top_campaigns = get_top_campaigns(campaign_rows, top_n=10)
    top_keywords = get_top_keywords(keyword_rows, top_n=10)

    payload = {
        "account": account_name,
        "customer_id": customer_id,
        "date": breakdown_date,
        "summary": summary,
        "top_campaigns": top_campaigns,
        "top_keywords": top_keywords,
        "device_breakdown": device_summary,
        "hourly_breakdown": hourly_summary,
        "raw_campaign_rows": campaign_rows,
        "raw_device_rows": device_rows,
        "raw_hourly_rows": hourly_rows,
        "raw_keyword_rows": keyword_rows,
        "bookings": 0,
        "leads": 0,
        "api_available": True,
    }

    return payload


def get_dashboard_graph_breakdown_for_all_accounts(breakdown_date: str) -> List[Dict[str, Any]]:
    accounts = get_child_accounts()
    all_results = []

    for acc in accounts:
        print(f"📊 Fetching dashboard breakdown: {acc['name']} ({acc['customer_id']})")
        try:
            payload = build_dashboard_graph_breakdown_data(
                customer_id=acc["customer_id"],
                account_name=acc["name"],
                breakdown_date=breakdown_date,
            )
            all_results.append(payload)
        except Exception as e:
            all_results.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "date": breakdown_date,
                "api_available": False,
                "error": str(e),
            })
            print(f"❌ Error for {acc['customer_id']}: {e}")

    return all_results


# =========================================================
# SIMPLE RANGE MODES
# =========================================================
def fetch_range_for_all_accounts(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    accounts = get_child_accounts()
    all_data = []

    for acc in accounts:
        print(f"📊 Fetching range data: {acc['name']} ({acc['customer_id']})")
        try:
            data = get_campaign_range_data(acc["customer_id"], start_date, end_date)

            all_data.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "start_date": start_date,
                "end_date": end_date,
                "summary": aggregate_summary(data),
                "data": data,
            })

        except Exception as e:
            print(f"❌ Error for {acc['customer_id']}: {e}")
            all_data.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "start_date": start_date,
                "end_date": end_date,
                "error": str(e),
                "api_available": False,
            })

    return all_data


def get_today_data():
    today = get_date(0)
    return fetch_range_for_all_accounts(today, today)


def get_yesterday_data():
    yesterday = get_date(1)
    return fetch_range_for_all_accounts(yesterday, yesterday)


def get_last_7_days_data():
    start, end = get_range(7)
    return fetch_range_for_all_accounts(start, end)


def get_last_30_days_data():
    start, end = get_range(30)
    return fetch_range_for_all_accounts(start, end)


# =========================================================
# MAIN
# =========================================================
if __name__ == "__main__":
    validate_config()

    # -----------------------------------------
    # CHANGE MODE HERE
    # -----------------------------------------

    # 1) Detailed one-day dashboard breakdown
    function_name = "dashboard_graph_breakdown"
    breakdown_date = get_date(1)  # yesterday
    data = get_dashboard_graph_breakdown_for_all_accounts(breakdown_date)

    # 2) Or use one of these instead:
    # function_name = "get_today_data"
    # data = get_today_data()

    # function_name = "get_yesterday_data"
    # data = get_yesterday_data()

    # function_name = "get_last_7_days_data"
    # data = get_last_7_days_data()

    # function_name = "get_last_30_days_data"
    # data = get_last_30_days_data()

    print(json.dumps(data, indent=2, ensure_ascii=False))
    save_to_json(data, function_name)

# import os
# import json
# from datetime import datetime, timedelta
# from dotenv import load_dotenv
# from google.ads.googleads.client import GoogleAdsClient

# # -----------------------------
# # 🔐 LOAD ENV
# # -----------------------------
# load_dotenv()

# CONFIG = {
#     "developer_token": os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
#     "client_id": os.getenv("GOOGLE_ADS_CLIENT_ID"),
#     "client_secret": os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
#     "refresh_token": os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
#     "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"),
#     "use_proto_plus": True,
# }

# CUSTOMER_ID = os.getenv("GOOGLE_ADS_CUSTOMER_ID")


# # -----------------------------
# # 🔧 CLIENT INIT
# # -----------------------------
# def get_client():
#     return GoogleAdsClient.load_from_dict(CONFIG)


# # -----------------------------
# # 📅 DATE HELPERS
# # -----------------------------
# def get_date(days_ago=0):
#     return (datetime.today() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


# def get_range(days):
#     end = datetime.today().date()
#     start = end - timedelta(days=days)
#     return start, end


# # -----------------------------
# # 📊 GET CHILD ACCOUNTS (MCC)
# # -----------------------------
# def get_child_accounts():
#     client = get_client()
#     ga_service = client.get_service("GoogleAdsService")

#     query = """
#         SELECT
#             customer_client.client_customer,
#             customer_client.descriptive_name
#         FROM customer_client
#         WHERE customer_client.level = 1
#     """

#     response = ga_service.search(customer_id=CUSTOMER_ID, query=query)

#     accounts = []
#     for row in response:
#         customer_id = str(row.customer_client.client_customer).replace("customers/", "")
#         accounts.append({
#             "customer_id": customer_id,
#             "name": row.customer_client.descriptive_name
#         })

#     print(f"🔎 Found {len(accounts)} child accounts")
#     return accounts


# # -----------------------------
# # 📊 RUN QUERY FOR ONE ACCOUNT
# # -----------------------------
# def run_query_for_customer(customer_id, query):
#     client = get_client()
#     ga_service = client.get_service("GoogleAdsService")

#     response = ga_service.search(customer_id=customer_id, query=query)

#     results = []

#     for row in response:
#         results.append({
#             "campaign": getattr(row.campaign, "name", None),
#             "impressions": getattr(row.metrics, "impressions", 0),
#             "clicks": getattr(row.metrics, "clicks", 0),
#             "cost": getattr(row.metrics, "cost_micros", 0),
#             "conversions": getattr(row.metrics, "conversions", 0),
#             "device": getattr(row.segments, "device", None),
#         })

#     return results


# # -----------------------------
# # 🔁 FETCH WRAPPER
# # -----------------------------
# def fetch_for_all_accounts(query):
#     accounts = get_child_accounts()
#     all_data = []

#     for acc in accounts:
#         print(f"📊 Fetching: {acc['name']} ({acc['customer_id']})")

#         try:
#             data = run_query_for_customer(acc["customer_id"], query)

#             all_data.append({
#                 "account": acc["name"],
#                 "customer_id": acc["customer_id"],
#                 "data": data
#             })

#         except Exception as e:
#             print(f"❌ Error for {acc['customer_id']}: {e}")

#     return all_data


# # -----------------------------
# # 📊 CORE QUERY BUILDER
# # -----------------------------
# def build_query(date_filter):
#     return f"""
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros,
#             metrics.conversions,
#             segments.device
#         FROM campaign
#         WHERE {date_filter}
#     """


# # -----------------------------
# # 📊 DATA FUNCTIONS
# # -----------------------------

# # ✅ TODAY
# def get_today_data():
#     query = build_query(f"segments.date = '{get_date(0)}'")
#     return fetch_for_all_accounts(query)


# # ✅ YESTERDAY
# def get_yesterday_data():
#     query = build_query(f"segments.date = '{get_date(1)}'")
#     return fetch_for_all_accounts(query)


# # ✅ LAST 7 DAYS
# def get_last_7_days_data():
#     start, end = get_range(7)
#     query = build_query(f"segments.date BETWEEN '{start}' AND '{end}'")
#     return fetch_for_all_accounts(query)


# # ✅ LAST 30 DAYS
# def get_last_30_days_data():
#     start, end = get_range(30)
#     query = build_query(f"segments.date BETWEEN '{start}' AND '{end}'")
#     return fetch_for_all_accounts(query)


# # -----------------------------
# # 🧪 TEST
# # -----------------------------
# if __name__ == "__main__":
#     print("\n🚀 Running test fetch...\n")

#     data = get_today_data()

#     print("\n📦 SAMPLE OUTPUT:\n")
#     print(json.dumps(data[:1], indent=2))