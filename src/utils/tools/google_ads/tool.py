# utils/tools/google_ads/tool.py
from typing import Dict, Any
from .analysis import summarize_data

from .service import (
    get_today_data,
    get_yesterday_data,
    get_last_7_days_data,
    compare_data
)


def google_ads_tool(action: str) -> Dict[str, Any]:
    """
    Main tool entry point for Google Ads
    """


    if action == "today":
        data = get_today_data()
        summary = summarize_data(data)

        return {
            "type": "data",
            "summary": summary,
            "raw": data
        }

    elif action == "yesterday":
        data = get_yesterday_data()
        return {"type": "data", "data": data}

    elif action == "last_7_days":
        data = get_last_7_days_data()
        return {"type": "data", "data": data}

    elif action == "compare_today_vs_yesterday":
        current = get_today_data()
        previous = get_yesterday_data()
        comparison = compare_data(current, previous)

        return {
            "type": "comparison",
            "data": comparison
        }

    elif action == "compare_yesterday_vs_last7":
        current = get_yesterday_data()
        previous = get_last_7_days_data()
        comparison = compare_data(current, previous)

        return {
            "type": "comparison",
            "data": comparison
        }

    else:
        return {"error": f"Unknown action: {action}"}