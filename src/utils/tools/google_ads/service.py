# utils/tools/google_ads/service.py

import os
from datetime import datetime, timedelta
from typing import List, Dict, Any

from google.ads.googleads.client import GoogleAdsClient
from dotenv import load_dotenv

# 🔥 IMPORTANT
load_dotenv()


# =========================
# CLIENT SETUP
# =========================

def get_client() -> GoogleAdsClient:
    config = {
        "developer_token": os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
        "client_id": os.getenv("GOOGLE_ADS_CLIENT_ID"),
        "client_secret": os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
        "refresh_token": os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
        "token_uri": "https://oauth2.googleapis.com/token",  # 🔥 REQUIRED
        "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"),
        "use_proto_plus": True,
    }

    return GoogleAdsClient.load_from_dict(config)


def get_child_accounts(client):
    ga_service = client.get_service("GoogleAdsService")

    login_customer_id = os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID")

    query = """
        SELECT customer_client.client_customer
        FROM customer_client
        WHERE customer_client.level = 1
    """

    response = ga_service.search(
        customer_id=login_customer_id,
        query=query
    )

    child_ids = []

    for row in response:
        cid = str(row.customer_client.client_customer).split("/")[-1]
        child_ids.append(cid)

    print("📂 Found child accounts:", child_ids)

    return child_ids


# =========================
# DATE HELPERS
# =========================

def get_today():
    return datetime.utcnow().date()


def get_yesterday():
    return get_today() - timedelta(days=1)


def get_last_n_days(n: int):
    end = get_yesterday()
    start = end - timedelta(days=n - 1)
    return start, end


# =========================
# QUERY BUILDER
# =========================

def build_query(start_date: str, end_date: str) -> str:
    return f"""
        SELECT
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.conversions,
            metrics.cost_micros,
            segments.date
        FROM campaign
        WHERE segments.date BETWEEN '{start_date}' AND '{end_date}'
    """


# =========================
# FETCH DATA
# =========================

def run_query_for_customer(client, customer_id: str, query: str) -> List[Dict]:
    service = client.get_service("GoogleAdsService")

    response = list(service.search(customer_id=customer_id, query=query))

    print(f"✅ Rows returned for {customer_id}: {len(response)}")

    results = []

    for row in response:
        results.append({
            "campaign": row.campaign.name,
            "impressions": row.metrics.impressions,
            "clicks": row.metrics.clicks,
            "conversions": row.metrics.conversions,
            "cost": row.metrics.cost_micros / 1_000_000,
            "date": str(row.segments.date),
            "customer_id": customer_id,
        })

    return results


def fetch_for_all_accounts(query: str) -> List[Dict]:
    client = get_client()

    customer_ids = get_child_accounts(client)

    if not customer_ids:
        raise ValueError("No child accounts found under MCC")

    all_results = []

    for customer_id in customer_ids:
        print(f"👉 Querying child account: {customer_id}")

        try:
            data = run_query_for_customer(client, customer_id, query)
            all_results.extend(data)

        except Exception as e:
            print(f"❌ Error for {customer_id}: {e}")

    return all_results


# =========================
# PUBLIC FUNCTIONS
# =========================

def get_today_data():
    today = get_today()
    query = build_query(str(today), str(today))
    return fetch_for_all_accounts(query)


def get_yesterday_data():
    y = get_yesterday()
    query = build_query(str(y), str(y))
    return fetch_for_all_accounts(query)


def get_last_7_days_data():
    start, end = get_last_n_days(7)
    query = build_query(str(start), str(end))
    return fetch_for_all_accounts(query)


def get_last_30_days_data():
    start, end = get_last_n_days(30)
    query = build_query(str(start), str(end))
    return fetch_for_all_accounts(query)


# =========================
# DATA COMPARISON
# =========================

def compare_data(current: List[Dict], previous: List[Dict]) -> Dict[str, Any]:

    def aggregate(data):
        return {
            "impressions": sum(d["impressions"] for d in data),
            "clicks": sum(d["clicks"] for d in data),
            "conversions": sum(d["conversions"] for d in data),
            "cost": sum(d["cost"] for d in data),
        }

    curr = aggregate(current)
    prev = aggregate(previous)

    def pct_change(c, p):
        if p == 0:
            return 0
        return ((c - p) / p) * 100

    result = {}

    for key in curr:
        result[key] = {
            "current": curr[key],
            "previous": prev[key],
            "change_pct": round(pct_change(curr[key], prev[key]), 2),
        }

    return result