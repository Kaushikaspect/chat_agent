# import json
# from datetime import datetime, timedelta
# from google.ads.googleads.client import GoogleAdsClient
# import os

# # -----------------------------
# # 🔐 HARDCODED CONFIG (TEST ONLY)
# # -----------------------------
# CONFIG = {
#     "developer_token": """,
#     "client_id": "",
#     "client_secret": "",
#     "refresh_token": "",
#     "login_customer_id": "",
#     "use_proto_plus": True,
# }

# CUSTOMER_ID = ""  # replace with actual if different
# # -----------------------------
# # 🔧 CLIENT INIT
# # -----------------------------
# def get_client():
#     return GoogleAdsClient.load_from_dict(CONFIG)


# # -----------------------------
# # 📊 GET CHILD ACCOUNTS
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

#     return accounts


# # -----------------------------
# # 📊 RUN QUERY FOR EACH ACCOUNT
# # -----------------------------
# def run_query_for_customer(customer_id, query):
#     client = get_client()
#     ga_service = client.get_service("GoogleAdsService")

#     response = ga_service.search(customer_id=customer_id, query=query)

#     results = []
#     for row in response:
#         results.append({
#             "campaign": row.campaign.name if row.campaign.name else None,
#             "impressions": row.metrics.impressions,
#             "clicks": row.metrics.clicks,
#             "cost": row.metrics.cost_micros,
#             "conversions": getattr(row.metrics, "conversions", None),
#             "device": getattr(row.segments, "device", None)
#         })

#     return results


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
# # 📁 SAVE JSON
# # -----------------------------
# def save_to_json(data, function_name):
#     folder = "google_data_test"
#     os.makedirs(folder, exist_ok=True)

#     timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
#     file_path = os.path.join(folder, f"{function_name}_{timestamp}.json")

#     with open(file_path, "w") as f:
#         json.dump(data, f, indent=2)

#     print(f"✅ Saved to {file_path}")


# # -----------------------------
# # 🔁 FETCH WRAPPER
# # -----------------------------
# def fetch_for_all_accounts(query):
#     accounts = get_child_accounts()
#     all_data = []

#     for acc in accounts:
#         print(f"Fetching: {acc['name']} ({acc['customer_id']})")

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
# # 📊 FUNCTIONS
# # -----------------------------

# # ✅ TODAY
# def get_today_data():
#     today = get_date(0)

#     query = f"""
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros
#         FROM campaign
#         WHERE segments.date = '{today}'
#     """

#     return fetch_for_all_accounts(query)


# # ✅ YESTERDAY
# def get_yesterday_data():
#     yesterday = get_date(1)

#     query = f"""
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros
#         FROM campaign
#         WHERE segments.date = '{yesterday}'
#     """

#     return fetch_for_all_accounts(query)


# # ✅ LAST 7 DAYS
# def get_last_7_days_data():
#     start, end = get_range(7)

#     query = f"""
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros
#         FROM campaign
#         WHERE segments.date BETWEEN '{start}' AND '{end}'
#     """

#     return fetch_for_all_accounts(query)


# # ✅ LAST 30 DAYS
# def get_last_30_days_data():
#     start, end = get_range(30)

#     query = f"""
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros
#         FROM campaign
#         WHERE segments.date BETWEEN '{start}' AND '{end}'
#     """

#     return fetch_for_all_accounts(query)


# # ✅ CAMPAIGN PERFORMANCE
# def get_campaign_performance():
#     query = """
#         SELECT
#             campaign.name,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.conversions,
#             metrics.cost_micros
#         FROM campaign
#     """

#     return fetch_for_all_accounts(query)


# # ✅ DEVICE BREAKDOWN
# def get_device_breakdown():
#     query = """
#         SELECT
#             segments.device,
#             metrics.impressions,
#             metrics.clicks,
#             metrics.cost_micros
#         FROM campaign
#     """

#     return fetch_for_all_accounts(query)


# # -----------------------------
# # 🧪 MAIN
# # -----------------------------
# if __name__ == "__main__":

#     # 🔁 CHANGE THIS TO TEST

#     # function_name = "get_today_data"
#     # data = get_today_data()

#     # function_name = "get_yesterday_data"
#     # data = get_yesterday_data()

#     function_name = "get_last_7_days_data"
#     data = get_last_7_days_data()

#     # function_name = "get_last_30_days_data"
#     # data = get_last_30_days_data()

#     # function_name = "get_campaign_performance"
#     # data = get_campaign_performance()

#     # function_name = "get_device_breakdown"
#     # data = get_device_breakdown()

#     # print output
#     print(json.dumps(data, indent=2))

#     # save output
#     save_to_json(data, function_name)

import os
import json
from datetime import datetime, timedelta
from dotenv import load_dotenv
from google.ads.googleads.client import GoogleAdsClient

# -----------------------------
# 🔐 LOAD ENV
# -----------------------------
load_dotenv()

CONFIG = {
    "developer_token": os.getenv("GOOGLE_ADS_DEVELOPER_TOKEN"),
    "client_id": os.getenv("GOOGLE_ADS_CLIENT_ID"),
    "client_secret": os.getenv("GOOGLE_ADS_CLIENT_SECRET"),
    "refresh_token": os.getenv("GOOGLE_ADS_REFRESH_TOKEN"),
    "login_customer_id": os.getenv("GOOGLE_ADS_LOGIN_CUSTOMER_ID"),
    "use_proto_plus": True,
}

CUSTOMER_ID = os.getenv("GOOGLE_ADS_CUSTOMER_ID")


# -----------------------------
# 🔧 CLIENT INIT
# -----------------------------
def get_client():
    return GoogleAdsClient.load_from_dict(CONFIG)


# -----------------------------
# 📅 DATE HELPERS
# -----------------------------
def get_date(days_ago=0):
    return (datetime.today() - timedelta(days=days_ago)).strftime("%Y-%m-%d")


def get_range(days):
    end = datetime.today().date()
    start = end - timedelta(days=days)
    return start, end


# -----------------------------
# 📊 GET CHILD ACCOUNTS (MCC)
# -----------------------------
def get_child_accounts():
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")

    query = """
        SELECT
            customer_client.client_customer,
            customer_client.descriptive_name
        FROM customer_client
        WHERE customer_client.level = 1
    """

    response = ga_service.search(customer_id=CUSTOMER_ID, query=query)

    accounts = []
    for row in response:
        customer_id = str(row.customer_client.client_customer).replace("customers/", "")
        accounts.append({
            "customer_id": customer_id,
            "name": row.customer_client.descriptive_name
        })

    print(f"🔎 Found {len(accounts)} child accounts")
    return accounts


# -----------------------------
# 📊 RUN QUERY FOR ONE ACCOUNT
# -----------------------------
def run_query_for_customer(customer_id, query):
    client = get_client()
    ga_service = client.get_service("GoogleAdsService")

    response = ga_service.search(customer_id=customer_id, query=query)

    results = []

    for row in response:
        results.append({
            "campaign": getattr(row.campaign, "name", None),
            "impressions": getattr(row.metrics, "impressions", 0),
            "clicks": getattr(row.metrics, "clicks", 0),
            "cost": getattr(row.metrics, "cost_micros", 0),
            "conversions": getattr(row.metrics, "conversions", 0),
            "device": getattr(row.segments, "device", None),
        })

    return results


# -----------------------------
# 🔁 FETCH WRAPPER
# -----------------------------
def fetch_for_all_accounts(query):
    accounts = get_child_accounts()
    all_data = []

    for acc in accounts:
        print(f"📊 Fetching: {acc['name']} ({acc['customer_id']})")

        try:
            data = run_query_for_customer(acc["customer_id"], query)

            all_data.append({
                "account": acc["name"],
                "customer_id": acc["customer_id"],
                "data": data
            })

        except Exception as e:
            print(f"❌ Error for {acc['customer_id']}: {e}")

    return all_data


# -----------------------------
# 📊 CORE QUERY BUILDER
# -----------------------------
def build_query(date_filter):
    return f"""
        SELECT
            campaign.name,
            metrics.impressions,
            metrics.clicks,
            metrics.cost_micros,
            metrics.conversions,
            segments.device
        FROM campaign
        WHERE {date_filter}
    """


# -----------------------------
# 📊 DATA FUNCTIONS
# -----------------------------

# ✅ TODAY
def get_today_data():
    query = build_query(f"segments.date = '{get_date(0)}'")
    return fetch_for_all_accounts(query)


# ✅ YESTERDAY
def get_yesterday_data():
    query = build_query(f"segments.date = '{get_date(1)}'")
    return fetch_for_all_accounts(query)


# ✅ LAST 7 DAYS
def get_last_7_days_data():
    start, end = get_range(7)
    query = build_query(f"segments.date BETWEEN '{start}' AND '{end}'")
    return fetch_for_all_accounts(query)


# ✅ LAST 30 DAYS
def get_last_30_days_data():
    start, end = get_range(30)
    query = build_query(f"segments.date BETWEEN '{start}' AND '{end}'")
    return fetch_for_all_accounts(query)


# -----------------------------
# 🧪 TEST
# -----------------------------
if __name__ == "__main__":
    print("\n🚀 Running test fetch...\n")

    data = get_today_data()

    print("\n📦 SAMPLE OUTPUT:\n")
    print(json.dumps(data[:1], indent=2))