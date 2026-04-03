from utils.strands import create_session_agent, run
from utils.logger import chat_logger, logger

SESSION_ID = "123456789"
AGENT_ID = "test_agent"


def _log_agent_response(response: str) -> None:
    if not response:
        chat_logger.info("Agent:")
        return

    lines = response.splitlines()
    chat_logger.info("")
    chat_logger.info("Agent: %s", lines[0])
    for line in lines[1:]:
        chat_logger.info("       %s", line)


def run_agent(session_id: str, agent_id: str) -> None:
    agent = create_session_agent(session_id=session_id, agent_id=agent_id)

    while True:
        try:
            message = input("\nYou: ").strip()
        except (EOFError, KeyboardInterrupt):
            break
        if not message:
            continue
        try:
            response = run(agent, message)
            _log_agent_response(response)
        except Exception as exc:
            logger.exception("Agent run failed | error=%s", exc)


if __name__ == "__main__":
    run_agent(session_id=SESSION_ID, agent_id=AGENT_ID)
