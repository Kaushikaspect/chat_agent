import os
from pathlib import Path
from typing import Any

from strands import Agent, AgentSkills
from strands.agent.conversation_manager import SlidingWindowConversationManager
from strands.models.openai import OpenAIModel
from strands_tools import calculator, current_time

from utils.logger import chat_logger, configure_agent_logger, logger
from utils.openrouter_price import get_model_pricing
from utils.strands.config import (
    SKILLS_DIR,
    SYSTEM_PROMPT_PATH,
    get_context_window_tokens,
    get_conversation_window_size,
    get_model_id,
    get_model_max_tokens,
    get_model_temperature,
    load_environment,
    prune_session_dirs,
    resolve_sessions_dir,
    should_truncate_tool_results,
    use_per_turn_window,
)
from utils.strands.plugins import LoggerPlugin
from utils.strands.sessions import ExactNameFileSessionManager
from utils.tools.letter_counter import letter_counter
from utils.tools.session_files import build_session_file_tools

# Runtime-only usage tracking stays on the live Agent instance so it does not
# pollute persisted Strands session state on disk.
_RUNTIME_METRICS_DEFAULTS = {
    "message_count": 0,
    "model_id": "",
    "last_turn_input_tokens": 0,
    "last_turn_output_tokens": 0,
    "last_turn_total_tokens": 0,
    "last_turn_cost": 0.0,
    "session_input_tokens": 0,
    "session_output_tokens": 0,
    "session_total_tokens": 0,
    "session_cost": 0.0,
    "usage_snapshot_input_tokens": 0,
    "usage_snapshot_output_tokens": 0,
    "usage_snapshot_total_tokens": 0,
}

_TRANSIENT_STATE_KEYS = (
    "last_model",
    *tuple(_RUNTIME_METRICS_DEFAULTS.keys()),
)

SYSTEM_PROMPT = SYSTEM_PROMPT_PATH.read_text().strip()


def _build_runtime_metrics(model_id: str) -> dict[str, int | float | str]:
    """Create the initial in-memory metrics payload for a live agent."""
    metrics = dict(_RUNTIME_METRICS_DEFAULTS)
    metrics["model_id"] = model_id
    return metrics


def _get_runtime_metrics(agent: Agent) -> dict[str, int | float | str]:
    """Return the live runtime metrics store attached to the agent instance."""
    metrics = getattr(agent, "_runtime_metrics", None)
    if metrics is None:
        metrics = _build_runtime_metrics(get_model_id())
        setattr(agent, "_runtime_metrics", metrics)
    return metrics


def _prune_transient_state(agent: Agent) -> None:
    """Remove transient keys from persisted Strands state if they exist."""
    # Remove older transient keys if they were persisted by a previous version
    # of the app before we moved metrics to runtime-only memory.
    for key in _TRANSIENT_STATE_KEYS:
        agent.state.delete(key)


def _build_conversation_manager() -> SlidingWindowConversationManager:
    """Build the configured conversation manager for the agent session."""
    return SlidingWindowConversationManager(
        window_size=get_conversation_window_size(),
        should_truncate_results=should_truncate_tool_results(),
        per_turn=use_per_turn_window(),
    )


def _usage_delta(current: int, previous: int) -> int:
    """Return the non-negative delta between the current and previous counters."""
    return max(current - previous, 0)


def _format_session_summary(agent: Agent) -> str:
    """Format cumulative session usage and cost into a readable log block."""
    metrics = _get_runtime_metrics(agent)
    context_window_tokens = get_context_window_tokens()
    model_max_tokens = get_model_max_tokens()
    input_tokens = int(metrics["session_input_tokens"])
    output_tokens = int(metrics["session_output_tokens"])
    total_tokens = int(metrics["session_total_tokens"])

    input_window_usage = (
        f"{(input_tokens / context_window_tokens) * 100:.2f}%"
        if context_window_tokens
        else "n/a"
    )
    output_window_usage = (
        f"{(output_tokens / context_window_tokens) * 100:.2f}%"
        if context_window_tokens
        else "n/a"
    )
    output_max_usage = (
        f"{(output_tokens / model_max_tokens) * 100:.2f}%"
        if model_max_tokens
        else "n/a"
    )
    total_window_usage = (
        f"{(total_tokens / context_window_tokens) * 100:.2f}%"
        if context_window_tokens
        else "n/a"
    )

    context_window_label = str(context_window_tokens) if context_window_tokens else "n/a"
    model_max_tokens_label = str(model_max_tokens) if model_max_tokens else "n/a"

    return (
        "Session:\n"
        f"  messages      : {metrics['message_count']}\n"
        f"  cost          : ${metrics['session_cost']:.6f}\n"
        f"  context_window: {context_window_label}\n"
        f"  max_output    : {model_max_tokens_label}\n"
        f"  input         : {input_tokens} ({input_window_usage} of context)\n"
        f"  output        : {output_tokens} ({output_window_usage} of context | {output_max_usage} of max_output)\n"
        f"  total         : {total_tokens} ({total_window_usage} of context)"
    )


def _build_session_manager(
    session_id: str | None,
    session_storage_dir: str | None,
) -> ExactNameFileSessionManager | None:
    """Create a file-backed session manager when session persistence is enabled."""
    if not session_id:
        return None
    return ExactNameFileSessionManager(session_id=session_id, storage_dir=session_storage_dir)


def _build_plugins() -> list[Any]:
    """Build the plugin list used by the agent."""
    plugins: list[Any] = [LoggerPlugin()]
    if SKILLS_DIR.exists():
        # Load skills from the parent folder so each subdirectory can become an
        # activatable skill without more code changes.
        plugins.append(AgentSkills(skills=str(SKILLS_DIR)))
    return plugins


def build_agent(
    session_id: str | None = None,
    session_storage_dir: str | None = None,
    agent_id: str | None = None,
) -> Agent:
    """Construct and configure the Strands agent instance."""
    model_id = get_model_id()
    configure_agent_logger(session_storage_dir, session_id, agent_id)
    tools = [calculator, current_time, letter_counter]
    if session_storage_dir and session_id:
        # File tools are session-aware: reads can span the session, while writes
        # are constrained to the current agent temp area.
        session_root = Path(session_storage_dir).expanduser() / session_id
        tools.extend(build_session_file_tools(session_root, agent_id or "default"))

    model = OpenAIModel(
        model_id=model_id,
        params={
            "temperature": get_model_temperature(),
            "max_tokens": get_model_max_tokens() or 8192,
        },
    )

    agent = Agent(
        agent_id=agent_id,
        model=model,
        tools=tools,
        plugins=_build_plugins(),
        callback_handler=None,
        system_prompt=SYSTEM_PROMPT,
        conversation_manager=_build_conversation_manager(),
        session_manager=_build_session_manager(session_id, session_storage_dir),
    )
    setattr(agent, "_runtime_metrics", _build_runtime_metrics(model_id))
    _prune_transient_state(agent)
    return agent


def _extract_text(result: Any) -> str:
    """Extract the first text block from a Strands result payload."""
    for block in result.message.get("content", []):
        text = block.get("text")
        if text:
            return text
    return ""


def _update_session_state(agent: Agent, model_id: str, usage: dict[str, int]) -> tuple[int, int, int, float]:
    """Update runtime usage metrics and return the current turn's usage tuple."""
    metrics = _get_runtime_metrics(agent)
    prev_input_tokens = int(metrics["usage_snapshot_input_tokens"])
    prev_output_tokens = int(metrics["usage_snapshot_output_tokens"])
    prev_total_tokens = int(metrics["usage_snapshot_total_tokens"])

    session_input_tokens = usage.get("inputTokens", 0)
    session_output_tokens = usage.get("outputTokens", 0)
    session_total_tokens = usage.get("totalTokens", 0)

    # Strands returns accumulated usage for the reused agent, so we turn that
    # into per-turn usage by diffing against the previous snapshot.
    turn_input_tokens = _usage_delta(session_input_tokens, prev_input_tokens)
    turn_output_tokens = _usage_delta(session_output_tokens, prev_output_tokens)
    turn_total_tokens = _usage_delta(session_total_tokens, prev_total_tokens)

    input_price, output_price = get_model_pricing(model_id)
    turn_cost = turn_input_tokens * input_price + turn_output_tokens * output_price
    session_cost = session_input_tokens * input_price + session_output_tokens * output_price

    metrics["message_count"] = int(metrics["message_count"]) + 1
    metrics["model_id"] = model_id
    metrics["last_turn_input_tokens"] = turn_input_tokens
    metrics["last_turn_output_tokens"] = turn_output_tokens
    metrics["last_turn_total_tokens"] = turn_total_tokens
    metrics["last_turn_cost"] = turn_cost
    metrics["session_input_tokens"] = session_input_tokens
    metrics["session_output_tokens"] = session_output_tokens
    metrics["session_total_tokens"] = session_total_tokens
    metrics["session_cost"] = session_cost
    metrics["usage_snapshot_input_tokens"] = session_input_tokens
    metrics["usage_snapshot_output_tokens"] = session_output_tokens
    metrics["usage_snapshot_total_tokens"] = session_total_tokens

    return turn_input_tokens, turn_output_tokens, turn_total_tokens, turn_cost


def run(agent: Agent, message: str) -> str:
    """Run one user message through the agent and log turn/session usage."""
    model_id = str(_get_runtime_metrics(agent)["model_id"])
    result = agent(message)

    usage = result.metrics.accumulated_usage
    input_tokens, output_tokens, total_tokens, cost = _update_session_state(agent, model_id, usage)

    logger.info(
        "Usage: input_tokens=%s output_tokens=%s total_tokens=%s cost=$%.6f",
        input_tokens,
        output_tokens,
        total_tokens,
        cost,
    )
    logger.info(_format_session_summary(agent))

    return _extract_text(result)


def create_session_agent(
    session_id: str,
    agent_id: str,
) -> Agent:
    """Prepare directories, load env, and build an agent for the session."""
    load_environment()

    # Retain only the most recent session folders while preserving the one we
    # are about to open or resume.
    prune_session_dirs(current_session_id=session_id)
    sessions_dir = resolve_sessions_dir()
    session_dir = sessions_dir / session_id

    sessions_dir.mkdir(parents=True, exist_ok=True)
    session_dir.mkdir(parents=True, exist_ok=True)

    return build_agent(
        session_id=session_id,
        session_storage_dir=str(sessions_dir),
        agent_id=agent_id,
    )
