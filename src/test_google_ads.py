# from utils.strands.router import run_agent

# while True:
#     q = input("\nAsk: ")

#     if q.lower() in ["exit", "quit"]:
#         break

#     res = run_agent(q)

#     print("\n🤖 Response:\n")
#     print(res)


import json
import threading
import webbrowser

from flask import Flask, jsonify, request
from openai import OpenAI

from utils.tools.google_ads.tool import google_ads_tool

client = OpenAI()
app = Flask(__name__)

AVAILABLE_ACTIONS = [
    "today",
    "yesterday",
    "last_7_days",
    "compare_today_vs_yesterday",
    "compare_yesterday_vs_last7",
]

HTML = """<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>Google Ads Agent</title>
<style>
  *, *::before, *::after { box-sizing: border-box; margin: 0; padding: 0; }

  body {
    font-family: -apple-system, BlinkMacSystemFont, "Segoe UI", sans-serif;
    background: #f5f5f3;
    color: #1a1a1a;
    height: 100vh;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }

  #app {
    width: 100%;
    max-width: 720px;
    height: 90vh;
    background: #fff;
    border-radius: 16px;
    border: 0.5px solid rgba(0,0,0,0.1);
    display: flex;
    flex-direction: column;
    overflow: hidden;
  }

  #header {
    padding: 16px 20px;
    border-bottom: 0.5px solid rgba(0,0,0,0.08);
    background: #fafaf8;
    display: flex;
    align-items: center;
    gap: 10px;
  }

  #header-dot {
    width: 8px; height: 8px;
    border-radius: 50%;
    background: #639922;
  }

  #header-title {
    font-size: 14px;
    font-weight: 500;
    color: #1a1a1a;
  }

  #header-sub {
    font-size: 12px;
    color: #888;
    margin-left: auto;
  }

  #messages {
    flex: 1;
    overflow-y: auto;
    padding: 24px 20px;
    display: flex;
    flex-direction: column;
    gap: 16px;
  }

  #empty {
    margin: auto;
    text-align: center;
    color: #aaa;
    font-size: 13px;
    line-height: 1.8;
  }

  #empty-icon {
    width: 40px; height: 40px;
    border-radius: 50%;
    background: #f5f5f3;
    border: 0.5px solid rgba(0,0,0,0.08);
    display: flex; align-items: center; justify-content: center;
    font-size: 18px;
    margin: 0 auto 12px;
  }

  .msg {
    display: flex;
    flex-direction: column;
    gap: 3px;
    max-width: 78%;
    animation: fadeIn 0.18s ease;
  }

  @keyframes fadeIn {
    from { opacity: 0; transform: translateY(4px); }
    to   { opacity: 1; transform: none; }
  }

  .msg.user  { align-self: flex-end;  align-items: flex-end; }
  .msg.agent { align-self: flex-start; align-items: flex-start; }

  .label {
    font-size: 11px;
    color: #aaa;
    padding: 0 4px;
  }

  .bubble {
    padding: 10px 14px;
    border-radius: 14px;
    font-size: 14px;
    line-height: 1.6;
    border: 0.5px solid rgba(0,0,0,0.08);
    white-space: pre-wrap;
    word-break: break-word;
  }

  .msg.user  .bubble {
    background: #E6F1FB;
    color: #0C447C;
    border-color: transparent;
    border-bottom-right-radius: 4px;
  }

  .msg.agent .bubble {
    background: #fafaf8;
    color: #1a1a1a;
    border-bottom-left-radius: 4px;
  }

  .thinking {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 10px 14px;
    background: #fafaf8;
    border: 0.5px solid rgba(0,0,0,0.08);
    border-radius: 14px;
    border-bottom-left-radius: 4px;
    font-size: 13px;
    color: #888;
  }

  .dots { display: flex; gap: 4px; align-items: center; }

  .dot {
    width: 6px; height: 6px;
    border-radius: 50%;
    background: #bbb;
    animation: bounce 1.2s infinite ease-in-out;
  }
  .dot:nth-child(2) { animation-delay: 0.2s; }
  .dot:nth-child(3) { animation-delay: 0.4s; }

  @keyframes bounce {
    0%, 80%, 100% { transform: translateY(0); opacity: 0.4; }
    40%           { transform: translateY(-4px); opacity: 1; }
  }

  #footer {
    padding: 14px 16px;
    border-top: 0.5px solid rgba(0,0,0,0.08);
    background: #fafaf8;
    display: flex;
    gap: 10px;
    align-items: flex-end;
  }

  #input {
    flex: 1;
    padding: 10px 14px;
    font-size: 14px;
    font-family: inherit;
    border-radius: 10px;
    border: 0.5px solid rgba(0,0,0,0.15);
    background: #fff;
    color: #1a1a1a;
    resize: none;
    height: 42px;
    line-height: 1.5;
    outline: none;
    transition: border-color 0.15s;
  }
  #input:focus { border-color: rgba(0,0,0,0.3); }

  #send-btn {
    padding: 0 20px;
    height: 42px;
    border-radius: 10px;
    border: 0.5px solid rgba(0,0,0,0.15);
    background: #fff;
    color: #1a1a1a;
    font-size: 14px;
    font-family: inherit;
    cursor: pointer;
    white-space: nowrap;
    transition: background 0.12s;
  }
  #send-btn:hover   { background: #f5f5f3; }
  #send-btn:active  { transform: scale(0.98); }
  #send-btn:disabled { opacity: 0.4; cursor: default; transform: none; }
</style>
</head>
<body>
<div id="app">
  <div id="header">
    <div id="header-dot"></div>
    <span id="header-title">Google Ads Agent</span>
    <span id="header-sub">GPT-4o · Ads API</span>
  </div>

  <div id="messages">
    <div id="empty">
      <div id="empty-icon">📊</div>
      Ask about your Google Ads performance
    </div>
  </div>

  <div id="footer">
    <textarea id="input" placeholder="e.g. How did my ads do yesterday?" rows="1"></textarea>
    <button id="send-btn">Send</button>
  </div>
</div>

<script>
const msgs   = document.getElementById('messages');
const input  = document.getElementById('input');
const btn    = document.getElementById('send-btn');
const empty  = document.getElementById('empty');

const PHRASES = [
  'Deciding action…',
  'Fetching Ads data…',
  'Calculating…',
  'Generating insights…',
  'Almost there…',
];

let phraseTimer = null;

function removeEmpty() {
  if (empty && empty.parentNode) empty.remove();
}

function addMsg(role, text) {
  removeEmpty();
  const wrap   = document.createElement('div');
  wrap.className = `msg ${role}`;
  const label  = document.createElement('div');
  label.className = 'label';
  label.textContent = role === 'user' ? 'You' : 'Agent';
  const bubble = document.createElement('div');
  bubble.className = 'bubble';
  bubble.textContent = text;
  wrap.appendChild(label);
  wrap.appendChild(bubble);
  msgs.appendChild(wrap);
  msgs.scrollTop = msgs.scrollHeight;
}

function showThinking() {
  removeEmpty();
  const wrap = document.createElement('div');
  wrap.className = 'msg agent';
  wrap.id = 'thinking-wrap';

  const label = document.createElement('div');
  label.className = 'label';
  label.textContent = 'Agent';

  const bubble = document.createElement('div');
  bubble.className = 'thinking';

  const dotRow = document.createElement('div');
  dotRow.className = 'dots';
  for (let i = 0; i < 3; i++) {
    const d = document.createElement('div');
    d.className = 'dot';
    dotRow.appendChild(d);
  }

  const span = document.createElement('span');
  span.id = 'phrase';
  span.textContent = PHRASES[0];

  bubble.appendChild(dotRow);
  bubble.appendChild(span);
  wrap.appendChild(label);
  wrap.appendChild(bubble);
  msgs.appendChild(wrap);
  msgs.scrollTop = msgs.scrollHeight;

  let idx = 0;
  phraseTimer = setInterval(() => {
    idx = (idx + 1) % PHRASES.length;
    const s = document.getElementById('phrase');
    if (s) s.textContent = PHRASES[idx];
  }, 1400);
}

function hideThinking() {
  clearInterval(phraseTimer);
  const w = document.getElementById('thinking-wrap');
  if (w) w.remove();
}

async function send() {
  const q = input.value.trim();
  if (!q) return;

  input.value = '';
  input.style.height = '42px';
  btn.disabled = true;
  addMsg('user', q);
  showThinking();

  try {
    const res  = await fetch('/ask', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ message: q }),
    });
    const data = await res.json();
    hideThinking();
    addMsg('agent', data.response || data.error || 'No response.');
  } catch (err) {
    hideThinking();
    addMsg('agent', 'Could not reach the server. Is Flask running?');
  } finally {
    btn.disabled = false;
    input.focus();
  }
}

btn.addEventListener('click', send);
input.addEventListener('keydown', e => {
  if (e.key === 'Enter' && !e.shiftKey) { e.preventDefault(); send(); }
});
input.addEventListener('input', () => {
  input.style.height = '42px';
  input.style.height = Math.min(input.scrollHeight, 120) + 'px';
});
</script>
</body>
</html>"""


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
        temperature=0,
    )
    try:
        content = response.choices[0].message.content
        parsed = json.loads(content)
        return parsed.get("action", "today")
    except Exception:
        return "today"


# =========================
# RUN AGENT LOGIC
# =========================

def run_agent(user_query: str) -> str:
    print(f"\n🧠 Query: {user_query}")
    action = decide_action(user_query)
    print(f"⚙️  Action: {action}")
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
        temperature=0.7,
    )
    return response.choices[0].message.content


# =========================
# FLASK ROUTES
# =========================

@app.route("/")
def index():
    return HTML


@app.route("/ask", methods=["POST"])
def ask():
    data = request.get_json(force=True)
    user_query = data.get("message", "").strip()
    if not user_query:
        return jsonify({"error": "Empty message"}), 400
    try:
        response = run_agent(user_query)
        return jsonify({"response": response})
    except Exception as e:
        return jsonify({"error": str(e)}), 500


# =========================
# MAIN
# =========================

if __name__ == "__main__":
    port = 5050
    url = f"http://localhost:{port}"
    print(f"\n🚀 Google Ads Agent running at {url}\n")
    threading.Timer(1.0, lambda: webbrowser.open(url)).start()
    app.run(port=port, debug=False)