import json
import os
from datetime import datetime, timedelta
from typing import Any, Dict, List, Optional

from google.ads.googleads.client import GoogleAdsClient

# =========================================================
# CONFIG
# =========================================================
# CONFIG = {
#     "developer_token": os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
#     "client_id": os.getenv("GOOGLE_ADS_CLIENT_ID"),
#     "client_secret": os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
#     "refresh_token": os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
#     "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"),
#     "use_proto_plus": True,
# }

CUSTOMER_ID = ""


CONFIG = {
    "developer_token": "", #add 
    "client_id": "",
    "client_secret": "",
    "refresh_token": "",
    "login_customer_id": "",
    "use_proto_plus": True,
}


# =========================================================
# HELPERS
# =========================================================
def validate_config() -> None:
    missing = []

    for key, value in CONFIG.items():
        if key != "use_proto_plus" and not value:
            missing.append(key)

    if not CUSTOMER_ID:
        missing.append("GOOGLE_ADS_CUSTOMER_ID")

    if missing:
        raise ValueError(f"Missing environment variables: {missing}")


def get_client() -> GoogleAdsClient:
    return GoogleAdsClient.load_from_dict(CONFIG)


def micros_to_currency(value: Optional[int]) -> float:
    if not value:
        return 0.0
    return round(value / 1_000_000, 2)


def safe_int(value: Any) -> int:
    if value is None:
        return 0
    return int(value)


def safe_float(value: Any) -> float:
    if value is None:
        return 0.0
    return float(value)


def get_date(days_ago: int = 0) -> str:
    return (datetime.today() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def get_range_last_n_days(days: int) -> tuple[str, str]:
    end_date = datetime.today().date()
    start_date = end_date - timedelta(days=days)
    return str(start_date), str(end_date)


def get_month_range(year: int, month: int) -> tuple[str, str]:
    start_date = datetime(year, month, 1).date()

    if month == 12:
        end_date = datetime(year + 1, 1, 1).date() - timedelta(days=1)
    else:
        end_date = datetime(year, month + 1, 1).date() - timedelta(days=1)

    return str(start_date), str(end_date)


def get_year_range(year: int) -> tuple[str, str]:
    return f"{year}-01-01", f"{year}-12-31"


def save_to_json(data: Any, filename_prefix: str) -> str:
    folder = "google_data_test"
    os.makedirs(folder, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    file_path = os.path.join(folder, f"{filename_prefix}_{timestamp}.json")

    with open(file_path, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)

    print(f"✅ Saved to {file_path}")
    return file_path


# =========================================================
# GOOGLE ADS CORE
# =========================================================
def run_query(customer_id: str, query: str):
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")
    return ga_service.search(customer_id=customer_id, query=query)


def get_child_accounts() -> List[Dict[str, str]]:
    """
    If CUSTOMER_ID is a manager account, fetch level-1 child accounts.
    If no child accounts are found, fall back to using CUSTOMER_ID itself.
    """
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")

    query = """
        SELECT
            customer_client.client_customer,
            customer_client.descriptive_name
        FROM customer_client
        WHERE customer_client.level = 1
    """

    accounts: List[Dict[str, str]] = []

    try:
        response = ga_service.search(customer_id=CUSTOMER_ID, query=query)

        for row in response:
            child_id = str(row.customer_client.client_customer).replace("customers/", "")
            accounts.append({
                "customer_id": child_id,
                "name": row.customer_client.descriptive_name or f"Account {child_id}",
            })

    except Exception as e:
        print(f"⚠️ Could not fetch child accounts, using root account only: {e}")

    if not accounts:
        accounts.append({
            "customer_id": CUSTOMER_ID,
            "name": f"Account {CUSTOMER_ID}",
        })

    return accounts


# =========================================================
# DETAILED QUERY
# =========================================================
def build_detailed_query(start_date: str, end_date: str) -> str:
    return f"""
        SELECT
            segments.date,
            segments.day_of_week,
            segments.device,
            segments.hour,
            campaign.id,
            campaign.name,
            campaign.status,
            ad_group.id,
            ad_group.name,
            ad_group.status,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions,
            metrics.conversions_value,
            metrics.ctr,
            metrics.average_cpc,
            metrics.average_cpm,
            metrics.cost_per_conversion
        FROM ad_group
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
        ORDER BY segments.date ASC, campaign.name ASC, ad_group.name ASC
    """


def fetch_detailed_data_for_customer(customer_id: str, start_date: str, end_date: str) -> List[Dict[str, Any]]:
    query = build_detailed_query(start_date, end_date)
    response = run_query(customer_id, query)

    rows: List[Dict[str, Any]] = []

    for row in response:
        impressions = safe_int(row.metrics.impressions)
        clicks = safe_int(row.metrics.clicks)
        spend = micros_to_currency(row.metrics.cost_micros)
        conversions = safe_float(row.metrics.conversions)

        calculated_ctr_percent = round((clicks / impressions) * 100, 2) if impressions else 0.0
        calculated_avg_cpc = round(spend / clicks, 2) if clicks else 0.0
        calculated_cpa = round(spend / conversions, 2) if conversions else 0.0
        conversion_rate_percent = round((conversions / clicks) * 100, 2) if clicks else 0.0

        rows.append({
            "date": str(row.segments.date),
            "day_of_week": str(row.segments.day_of_week),
            "device": str(row.segments.device),
            "hour": safe_int(row.segments.hour),
            "campaign_id": str(row.campaign.id),
            "campaign_name": row.campaign.name,
            "campaign_status": str(row.campaign.status),
            "ad_group_id": str(row.ad_group.id),
            "ad_group_name": row.ad_group.name,
            "ad_group_status": str(row.ad_group.status),
            "metrics": {
                "impressions": impressions,
                "clicks": clicks,
                "cost_micros": safe_int(row.metrics.cost_micros),
                "spend": spend,
                "conversions": conversions,
                "conversion_value": safe_float(row.metrics.conversions_value),
                "ctr_api": round(safe_float(row.metrics.ctr), 4),
                "average_cpc_api": micros_to_currency(row.metrics.average_cpc),
                "average_cpm_api": micros_to_currency(row.metrics.average_cpm),
                "cost_per_conversion_api": micros_to_currency(row.metrics.cost_per_conversion),
                "ctr_percent_calculated": calculated_ctr_percent,
                "average_cpc_calculated": calculated_avg_cpc,
                "cpa_calculated": calculated_cpa,
                "conversion_rate_percent": conversion_rate_percent,
            }
        })

    return rows


def aggregate_summary(rows: List[Dict[str, Any]]) -> Dict[str, Any]:
    total_impressions = sum(r["metrics"]["impressions"] for r in rows)
    total_clicks = sum(r["metrics"]["clicks"] for r in rows)
    total_spend = round(sum(r["metrics"]["spend"] for r in rows), 2)
    total_conversions = round(sum(r["metrics"]["conversions"] for r in rows), 2)
    total_conversion_value = round(sum(r["metrics"]["conversion_value"] for r in rows), 2)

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


def fetch_all_accounts_detailed(start_date: str, end_date: str) -> List[Dict[str, Any]]:
    accounts = get_child_accounts()
    all_data: List[Dict[str, Any]] = []

    for acc in accounts:
        print(f"📊 Fetching: {acc['name']} ({acc['customer_id']})")

        try:
            rows = fetch_detailed_data_for_customer(acc["customer_id"], start_date, end_date)

            all_data.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "start_date": start_date,
                "end_date": end_date,
                "summary": aggregate_summary(rows),
                "row_count": len(rows),
                "data": rows,
            })

        except Exception as e:
            print(f"❌ Error for {acc['customer_id']}: {e}")
            all_data.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "start_date": start_date,
                "end_date": end_date,
                "error": str(e),
                "data": [],
            })

    return all_data


# =========================================================
# PRESET FETCH FUNCTIONS
# =========================================================
def get_today_data():
    today = get_date(0)
    return fetch_all_accounts_detailed(today, today)


def get_yesterday_data():
    yesterday = get_date(1)
    return fetch_all_accounts_detailed(yesterday, yesterday)


def get_last_7_days_data():
    start_date, end_date = get_range_last_n_days(7)
    return fetch_all_accounts_detailed(start_date, end_date)


def get_last_30_days_data():
    start_date, end_date = get_range_last_n_days(30)
    return fetch_all_accounts_detailed(start_date, end_date)


def get_specific_day_data(target_date: str):
    return fetch_all_accounts_detailed(target_date, target_date)


def get_custom_range_data(start_date: str, end_date: str):
    return fetch_all_accounts_detailed(start_date, end_date)


def get_month_data(year: int, month: int):
    start_date, end_date = get_month_range(year, month)
    return fetch_all_accounts_detailed(start_date, end_date)


def get_year_data(year: int):
    start_date, end_date = get_year_range(year)
    return fetch_all_accounts_detailed(start_date, end_date)
def get_active_campaign_adgroup_detailed(customer_id: str):
    query = """
        SELECT
            campaign.id,
            campaign.name,
            campaign.status,
            ad_group.id,
            ad_group.name,
            ad_group.status,
            metrics.impressions
        FROM ad_group
        WHERE segments.date DURING LAST_7_DAYS
    """

    response = run_query(customer_id, query)

    if not response:
        print("⚠️ No data returned from API")
        return {}

    result = {}

    for row in response:
        # filter active
        if row.campaign.status != 2:
            continue
        if row.ad_group.status != 2:
            continue

        campaign = row.campaign.name
        ad_group = row.ad_group.name

        if campaign not in result:
            result[campaign] = set()

        result[campaign].add(ad_group)

    return {k: list(v) for k, v in result.items()}

def get_child_accounts(customer_id: str):
    query = """
        SELECT
            customer_client.client_customer,
            customer_client.descriptive_name
        FROM customer_client
        WHERE customer_client.level = 1
    """

    response = run_query(customer_id, query)

    accounts = []

    for row in response:
        acc_id = str(row.customer_client.client_customer).split("/")[-1]
        name = row.customer_client.descriptive_name

        accounts.append({
            "id": acc_id,
            "name": name
        })

    return accounts


def get_all_accounts_structure(manager_id: str):
    accounts = get_child_accounts(manager_id)

    final_result = {}

    for acc in accounts:
        print(f"📊 Fetching: {acc['name']} ({acc['id']})")

        structure = get_active_campaign_adgroup_detailed(acc["id"])

        final_result[acc["id"]] = {
            "account_name": acc["name"],
            "data": structure
        }

    return final_result
# =========================================================
# MAIN
# =========================================================
if __name__ == "__main__":
    validate_config()

    # -----------------------------------------------------
    # CHOOSE ONE MODE
    # -----------------------------------------------------

    # 1. Today
    # function_name = "today_detailed"
    # data = get_today_data()

    # 2. Yesterday
    # function_name = "yesterday_detailed"
    # data = get_yesterday_data()

    # 3. Last 7 days
    # function_name = "last_7_days_detailed"
    # data = get_last_7_days_data()

    # 4. Last 30 days
    # function_name = "last_30_days_detailed"
    # data = get_last_30_days_data()

    # 5. One specific day
    # function_name = "specific_day_detailed"
    # data = get_specific_day_data("2026-04-06")

    # 6. Custom range
    # function_name = "custom_range_detailed"
    # data = get_custom_range_data("2026-03-01", "2026-03-31")

    # 7. One month
    # function_name = "month_detailed"
    # data = get_month_data(2026, 3)

    # 8. One year
    # function_name = "year_detailed"
    # data = get_year_data(2025)

    # print(json.dumps(data, indent=2, ensure_ascii=False))
    # save_to_json(data, function_name)
    # structure = get_active_campaign_adgroup_detailed(CUSTOMER_ID)

    # if not structure:
    #     print("❌ No active campaigns/ad groups found")
    # else:
    #     print(json.dumps(structure, indent=2, ensure_ascii=False))
    result = get_all_accounts_structure(CUSTOMER_ID)

    print(json.dumps(result, indent=2, ensure_ascii=False))
