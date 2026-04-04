import json
from openai import OpenAI

from utils.tools.google_ads.tool import google_ads_tool

client = OpenAI()


AVAILABLE_ACTIONS = [
    "today",
    "yesterday",
    "last_7_days",
    "compare_today_vs_yesterday",
    "compare_yesterday_vs_last7"
]


# =========================
# DECIDE ACTION
# =========================

def decide_action(user_query: str) -> str:
    prompt = f"""
You are an AI assistant that maps user queries to actions.

Available actions:
{AVAILABLE_ACTIONS}

User query:
"{user_query}"

Return ONLY JSON:
{{"action": "..."}}
"""

    response = client.chat.completions.create(
        model="gpt-4o-mini",
        messages=[{"role": "user", "content": prompt}],
        temperature=0
    )

    try:
        content = response.choices[0].message.content
        parsed = json.loads(content)
        return parsed.get("action", "today")
    except:
        return "today"


# =========================
# RUN TOOL
# =========================

def run_agent(user_query: str):
    print(f"\n🧠 Query: {user_query}")

    action = decide_action(user_query)

    print(f"⚙️ Action: {action}")

    tool_result = google_ads_tool(action)

    return generate_response(user_query, tool_result)


# =========================
# FINAL RESPONSE
# =========================

def generate_response(user_query: str, tool_result: dict) -> str:
    prompt = f"""
You are a marketing analyst.

User question:
{user_query}

Tool output:
{json.dumps(tool_result, indent=2)}

Explain:
- what is happening
- insights
- keep it simple
"""

    response = client.chat.completions.create(
        model="gpt-4o",
        messages=[{"role": "user", "content": prompt}],
        temperature=0.7
    )

    return response.choices[0].message.content