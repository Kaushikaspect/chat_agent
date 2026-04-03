import os
import shutil
from pathlib import Path

from dotenv import load_dotenv

from utils.logger import logger
from utils.openrouter_price import get_model_context_window_tokens

PROJECT_ROOT = Path(__file__).resolve().parents[3]
ENV_PATH = PROJECT_ROOT / ".env"
PROMPT_DIR = Path(__file__).with_name("prompt")
SYSTEM_PROMPT_PATH = PROMPT_DIR / "system.md"
SKILLS_DIR = PROMPT_DIR / "skills"
MAX_SESSION_DIRS = 10


def load_environment() -> None:
    load_dotenv(ENV_PATH)


def get_model_id() -> str:
    return os.getenv("MODEL_NAME", "anthropic/claude-sonnet-4-5")


def get_model_temperature() -> float:
    return float(os.getenv("MODEL_TEMPERATURE", "0.7"))


def get_model_max_tokens() -> int | None:
    raw_value = os.getenv("MODEL_MAX_TOKENS", "").strip()
    if not raw_value:
        return None

    try:
        value = int(raw_value)
    except ValueError:
        logger.warning("Invalid MODEL_MAX_TOKENS value: %s", raw_value)
        return None

    return value if value > 0 else None


def get_context_window_tokens() -> int | None:
    return get_model_context_window_tokens(get_model_id())


def resolve_sessions_dir() -> Path:
    default_sessions_dir = PROJECT_ROOT / "temp" / "runs"
    sessions_dir = Path(os.getenv("SESSIONS_DIR", str(default_sessions_dir))).expanduser()
    if sessions_dir.is_absolute():
        return sessions_dir.resolve()
    return (ENV_PATH.parent / sessions_dir).resolve()


def prune_session_dirs(current_session_id: str | None = None) -> None:
    sessions_dir = resolve_sessions_dir()
    sessions_dir.mkdir(parents=True, exist_ok=True)

    session_dirs = [path for path in sessions_dir.iterdir() if path.is_dir()]
    if len(session_dirs) <= MAX_SESSION_DIRS:
        return

    session_dirs.sort(key=lambda path: path.stat().st_mtime, reverse=True)

    keep_names: set[str] = set()
    if current_session_id:
        current_dir = sessions_dir / current_session_id
        if current_dir.exists() and current_dir.is_dir():
            keep_names.add(current_session_id)

    for session_dir in session_dirs:
        if len(keep_names) >= MAX_SESSION_DIRS:
            break
        keep_names.add(session_dir.name)

    for session_dir in session_dirs:
        if session_dir.name in keep_names:
            continue
        shutil.rmtree(session_dir, ignore_errors=False)
        logger.info("Deleted old session directory: %s", session_dir)


def get_conversation_window_size() -> int:
    return int(os.getenv("CONVERSATION_WINDOW_SIZE", "20"))


def should_truncate_tool_results() -> bool:
    return os.getenv("CONVERSATION_TRUNCATE_TOOL_RESULTS", "true").strip().lower() == "true"


def use_per_turn_window() -> bool:
    return os.getenv("CONVERSATION_PER_TURN_WINDOW", "false").strip().lower() == "true"
