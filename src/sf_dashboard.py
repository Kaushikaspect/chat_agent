from flask import Flask, render_template_string
from simple_salesforce import Salesforce
from datetime import datetime, timedelta, timezone
from dotenv import load_dotenv
import os
import json
import threading

# --- LOAD ENV ---
load_dotenv()

SF_USERNAME = os.getenv("SF_USERNAME")
SF_PASSWORD = os.getenv("SF_PASSWORD")
SF_SECURITY_TOKEN = os.getenv("SF_SECURITY_TOKEN")
SF_DOMAIN = os.getenv("SF_DOMAIN", "login")

# --- CONNECT ---
sf = Salesforce(
    username=SF_USERNAME,
    password=SF_PASSWORD,
    security_token=SF_SECURITY_TOKEN,
    domain=SF_DOMAIN
)

app = Flask(__name__)
CACHE_FILE = "sf_cache.json"

# --- LOAD CACHE ---
def load_cache():
    if os.path.exists(CACHE_FILE):
        with open(CACHE_FILE, "r") as f:
            return json.load(f)
    return []

# --- SAVE CACHE ---
def save_cache(data):
    with open(CACHE_FILE, "w") as f:
        json.dump(data, f, indent=2)

# --- ACTIVITY ---
def classify_object_activity(object_name):
    try:
        query = f"""
        SELECT Id, LastModifiedDate 
        FROM {object_name} 
        ORDER BY LastModifiedDate DESC 
        LIMIT 1
        """

        result = sf.query(query)['records']

        if not result:
            return "No Data"

        latest_date = datetime.strptime(
            result[0]['LastModifiedDate'],
            "%Y-%m-%dT%H:%M:%S.%f+0000"
        ).replace(tzinfo=timezone.utc)

        now = datetime.now(timezone.utc)

        if latest_date > now - timedelta(days=7):
            return "🔥 Active"
        elif latest_date > now - timedelta(days=30):
            return "⚠️ Moderate"
        else:
            return "❄️ Stagnant"

    except Exception:
        return "❌ Not Accessible"

# --- INTELLIGENT CLASSIFICATION ---
def classify_object_intelligence(name, activity):
    name_lower = name.lower()

    score = 0
    category = "Other"
    reason = []

    # --- Revenue ---
    if "opportunity" in name_lower:
        category = "💰 Revenue"
        score += 60
        reason.append("Direct revenue tracking")

    # --- Marketing ---
    elif "lead" in name_lower or "campaign" in name_lower:
        category = "📣 Marketing"
        score += 50
        reason.append("Lead generation or campaigns")

    # --- Customer ---
    elif "account" in name_lower or "contact" in name_lower:
        category = "👥 Customer"
        score += 55
        reason.append("Customer relationship data")

    # --- Support ---
    elif "case" in name_lower:
        category = "🛠 Support"
        score += 40
        reason.append("Customer support tracking")

    # --- System ---
    elif any(k in name for k in ["Apex", "Auth", "Permission", "Setup"]):
        category = "🔧 System"
        score += 10
        reason.append("System/internal object")

    # --- Config ---
    elif name.endswith("__mdt") or name.endswith("__c"):
        category = "⚙️ Config"
        score += 20
        reason.append("Custom/config data")

    # --- Activity boost ---
    if "Active" in activity:
        score += 30
        reason.append("Currently active data")
    elif "Moderate" in activity:
        score += 15
        reason.append("Moderately used")

    # --- Priority ---
    if score >= 70:
        priority = "🔥 HIGH"
    elif score >= 40:
        priority = "⚠️ MEDIUM"
    else:
        priority = "❄️ LOW"

    explanation = " + ".join(reason)

    return category, score, priority, explanation

# --- BACKGROUND FETCH ---
def background_fetch():
    print("🚀 Intelligent scan started...")

    overview = []
    global_desc = sf.describe()

    count = 0

    for obj in global_desc['sobjects']:
        name = obj['name']

        if count >= 50:
            break

        try:
            desc = getattr(sf, name).describe()
            field_count = len(desc['fields'])

            activity = classify_object_activity(name)

            category, score, priority, explanation = classify_object_intelligence(name, activity)

            overview.append({
                "name": name,
                "fields": field_count,
                "activity": activity,
                "category": category,
                "score": score,
                "priority": priority,
                "explanation": explanation
            })

            print(f"✔ {name} → {priority}")

            count += 1

        except Exception as e:
            print(f"Skipping {name}: {e}")
            continue

    save_cache(overview)
    print("✅ Intelligent scan completed")

# --- SUMMARY ---
def compute_summary(data):
    return {
        "total": len(data),
        "high": sum(1 for d in data if "HIGH" in d["priority"]),
        "medium": sum(1 for d in data if "MEDIUM" in d["priority"]),
        "low": sum(1 for d in data if "LOW" in d["priority"]),
    }

# --- DASHBOARD ---
@app.route("/")
def dashboard():
    data = load_cache()
    summary = compute_summary(data)

    html = """
    <html>
    <head>
        <title>Salesforce AI Explorer</title>
        <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    </head>
    <body>

        <h1>🤖 Salesforce Intelligent Explorer</h1>

        <h3>📊 Priority Overview</h3>
        <ul>
            <li>Total: {{ summary.total }}</li>
            <li>🔥 High: {{ summary.high }}</li>
            <li>⚠️ Medium: {{ summary.medium }}</li>
            <li>❄️ Low: {{ summary.low }}</li>
        </ul>

        <canvas id="chart" width="400" height="200"></canvas>

        <script>
        new Chart(document.getElementById('chart'), {
            type: 'bar',
            data: {
                labels: ['High', 'Medium', 'Low'],
                datasets: [{
                    label: 'Object Priority',
                    data: [
                        {{ summary.high }},
                        {{ summary.medium }},
                        {{ summary.low }}
                    ]
                }]
            }
        });
        </script>

        <br>
        <a href="/refresh">🔄 Run Intelligent Scan</a>

        <h3>🧠 Insights Table</h3>

        <table border="1" cellpadding="5">
            <tr>
                <th>Object</th>
                <th>Category</th>
                <th>Score</th>
                <th>Priority</th>
                <th>Activity</th>
                <th>Why it matters</th>
            </tr>

            {% for obj in data %}
            <tr>
                <td>{{ obj.name }}</td>
                <td>{{ obj.category }}</td>
                <td>{{ obj.score }}</td>
                <td>{{ obj.priority }}</td>
                <td>{{ obj.activity }}</td>
                <td>{{ obj.explanation }}</td>
            </tr>
            {% endfor %}
        </table>

    </body>
    </html>
    """

    return render_template_string(html, data=data, summary=summary)

# --- REFRESH ---
@app.route("/refresh")
def refresh():
    threading.Thread(target=background_fetch).start()
    return "🚀 Intelligent scan running... refresh in 10s"

# --- RUN ---
if __name__ == "__main__":
    app.run(debug=True, port=5001)