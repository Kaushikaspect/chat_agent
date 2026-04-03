from strands.hooks import (
    AfterModelCallEvent,
    AfterToolCallEvent,
    BeforeModelCallEvent,
    BeforeToolCallEvent,
)
from strands.plugins import Plugin, hook

from utils.logger import logger


class LoggerPlugin(Plugin):
    name = "logger-plugin"

    def init_agent(self, agent) -> None:
        logger.info("Logger plugin attached | agent_id=%s", agent.agent_id)

    @hook
    def before_model(self, event: BeforeModelCallEvent) -> None:
        logger.info("Model call starting | agent_id=%s", event.agent.agent_id)

    @hook
    def after_model(self, event: AfterModelCallEvent) -> None:
        if event.exception is not None:
            logger.exception(
                "Model call failed | agent_id=%s | error=%s",
                event.agent.agent_id,
                event.exception,
            )
            return

        logger.info("Model call completed | agent_id=%s", event.agent.agent_id)

    @hook
    def before_tool(self, event: BeforeToolCallEvent) -> None:
        logger.info(
            "Tool call starting | agent_id=%s | tool=%s | input=%s",
            event.agent.agent_id,
            event.tool_use["name"],
            event.tool_use["input"],
        )

    @hook
    def after_tool(self, event: AfterToolCallEvent) -> None:
        if isinstance(event.result, Exception):
            logger.exception(
                "Tool call failed | agent_id=%s | tool=%s | error=%s",
                event.agent.agent_id,
                event.tool_use["name"],
                event.result,
            )
            return

        logger.info(
            "Tool call completed | agent_id=%s | tool=%s",
            event.agent.agent_id,
            event.tool_use["name"],
        )
