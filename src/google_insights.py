import json
import os
import requests

# -----------------------------
# 🔐 HARDCODED LLM CONFIG
# -----------------------------
OPENAI_API_KEY = ""
OPENAI_BASE_URL = ""
MODEL_NAME = "x-ai/grok-4.1-fast"
MODEL_TEMPERATURE = 0.2
MODEL_MAX_TOKENS = 20000

DATA_FOLDER = "google_data_test"


# -----------------------------
# 📂 LOAD JSON
# -----------------------------
def load_json(file_path):
    with open(file_path, "r") as f:
        return json.load(f)


# -----------------------------
# 🧹 PREPROCESS
# -----------------------------
def preprocess_data(data):
    clean = []

    for account in data:
        for row in account["data"]:
            if row["impressions"] > 0:
                clean.append({
                    "account": account["account"],
                    "campaign": row["campaign"],
                    "impressions": row["impressions"],
                    "clicks": row["clicks"],
                    "cost": row["cost"] / 1_000_000,
                    "conversions": row["conversions"] or 0
                })

    return clean


# -----------------------------
# 📊 AGGREGATE
# -----------------------------
def aggregate(data):
    total = {
        "impressions": 0,
        "clicks": 0,
        "cost": 0,
        "conversions": 0
    }

    for row in data:
        total["impressions"] += row["impressions"]
        total["clicks"] += row["clicks"]
        total["cost"] += row["cost"]
        total["conversions"] += row["conversions"]

    total["ctr"] = total["clicks"] / total["impressions"] if total["impressions"] else 0
    total["cpc"] = total["cost"] / total["clicks"] if total["clicks"] else 0
    total["cpa"] = total["cost"] / total["conversions"] if total["conversions"] else 0

    return total


# -----------------------------
# 📈 COMPARE
# -----------------------------
def compare(today, yesterday):
    result = {}

    for key in today:
        if key in yesterday:
            if yesterday[key] == 0:
                result[key] = 0
            else:
                result[key] = round(((today[key] - yesterday[key]) / yesterday[key]) * 100, 2)

    return result


# -----------------------------
# 🚨 CAMPAIGN ISSUES
# -----------------------------
def campaign_issues(data):
    issues = []

    for row in data:
        if row["clicks"] > 0:
            ctr = row["clicks"] / row["impressions"]

            if ctr < 0.02:
                issues.append(f"Low CTR: {row['campaign']}")

            if row["cost"] > 100 and row["conversions"] == 0:
                issues.append(f"High spend, no conversions: {row['campaign']}")

    return issues


# -----------------------------
# 🧠 BUILD PROMPT
# -----------------------------
def build_prompt(today, yesterday, change, issues):
    return f"""
You are a senior Google Ads performance analyst.

DATA:

TODAY:
{today}

YESTERDAY:
{yesterday}

PERCENT CHANGE:
{change}

CAMPAIGN ISSUES:
{issues}

TASK:

1. What improved?
2. What declined?
3. Why are leads (conversions) low or zero?
4. Why did leads increase/decrease?
5. Which campaigns are wasting money?
6. What should be done immediately?
7. How to increase leads (practical strategy)?

RULES:
- Only use provided data
- No assumptions
- Be concise but actionable
"""


# -----------------------------
# 🤖 CALL LLM (OPENROUTER)
# -----------------------------
def call_llm(prompt):

    url = f"{OPENAI_BASE_URL}/chat/completions"

    headers = {
        "Authorization": f"Bearer {OPENAI_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": MODEL_NAME,
        "temperature": MODEL_TEMPERATURE,
        "max_tokens": MODEL_MAX_TOKENS,
        "messages": [
            {"role": "user", "content": prompt}
        ]
    }

    response = requests.post(url, headers=headers, json=payload)

    if response.status_code != 200:
        print("❌ LLM Error:", response.text)
        return None

    return response.json()["choices"][0]["message"]["content"]


# -----------------------------
# 💾 SAVE TXT
# -----------------------------
def save_txt(text, filename):
    path = os.path.join(DATA_FOLDER, filename)

    with open(path, "w") as f:
        f.write(text)

    print(f"✅ Saved insights to {path}")


# -----------------------------
# 🚀 MAIN FUNCTION
# -----------------------------
def generate_insights():

    # 🔁 CHANGE FILE NAMES IF NEEDED
    today_file = os.path.join(DATA_FOLDER, "get_today_data_20260403_231817.json")
    yesterday_file = os.path.join(DATA_FOLDER, "get_last_7_days_data_20260403_232420.json")

    today_raw = load_json(today_file)
    yesterday_raw = load_json(yesterday_file)

    today_clean = preprocess_data(today_raw)
    yesterday_clean = preprocess_data(yesterday_raw)

    today_summary = aggregate(today_clean)
    yesterday_summary = aggregate(yesterday_clean)

    change = compare(today_summary, yesterday_summary)
    issues = campaign_issues(today_clean)

    prompt = build_prompt(today_summary, yesterday_summary, change, issues)

    print("\n📤 Sending to LLM...\n")

    insights = call_llm(prompt)

    if insights:
        print("\n📊 INSIGHTS:\n")
        print(insights)

        save_txt(insights, "insights_report.txt")


# -----------------------------
# ▶️ RUN
# -----------------------------
if __name__ == "__main__":
    generate_insights()