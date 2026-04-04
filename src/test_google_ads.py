from utils.strands.router import run_agent

while True:
    q = input("\nAsk: ")

    if q.lower() in ["exit", "quit"]:
        break

    res = run_agent(q)

    print("\n🤖 Response:\n")
    print(res)