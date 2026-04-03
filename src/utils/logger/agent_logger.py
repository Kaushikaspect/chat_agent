import logging
import os
from pathlib import Path

LOG_FORMAT = "%(asctime)s - %(levelname)s - %(message)s"
CHAT_FORMAT = "%(message)s"
DEFAULT_LOGS_DIR = Path(__file__).resolve().parents[2] / "temp" / "logs"
logger = logging.getLogger(__name__)
chat_logger = logging.getLogger("test_agent.chat")


class HTTPFilter(logging.Filter):
    def filter(self, record: logging.LogRecord) -> bool:
        return not (record.msg and str(record.msg).startswith("HTTP Request:"))


def _configure_logging() -> None:
    default_logs_dir = Path(os.getenv("AGENT_LOG_DIR", str(DEFAULT_LOGS_DIR))).expanduser()
    default_logs_dir.mkdir(parents=True, exist_ok=True)
    log_file = default_logs_dir / "agent.log"

    root_logger = logging.getLogger()
    current_log_file = getattr(root_logger, "_test_agent_log_file", None)
    if current_log_file == str(log_file):
        return

    for handler in list(chat_logger.handlers):
        chat_logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass

    for handler in list(root_logger.handlers):
        root_logger.removeHandler(handler)
        try:
            handler.close()
        except Exception:
            pass

    formatter = logging.Formatter(LOG_FORMAT)
    chat_formatter = logging.Formatter(CHAT_FORMAT)
    stream_handler = logging.StreamHandler()
    stream_handler.setFormatter(formatter)
    file_handler = logging.FileHandler(log_file, encoding="utf-8")
    file_handler.setFormatter(formatter)
    chat_stream_handler = logging.StreamHandler()
    chat_stream_handler.setFormatter(chat_formatter)
    chat_file_handler = logging.FileHandler(log_file, encoding="utf-8")
    chat_file_handler.setFormatter(formatter)

    root_logger.addHandler(stream_handler)
    root_logger.addHandler(file_handler)

    root_logger.setLevel(logging.INFO)
    for handler in root_logger.handlers:
        handler.addFilter(HTTPFilter())

    logging.getLogger("requests").addFilter(HTTPFilter())
    logging.getLogger("httpx").addFilter(HTTPFilter())
    chat_logger.handlers = []
    chat_logger.addHandler(chat_stream_handler)
    chat_logger.addHandler(chat_file_handler)
    chat_logger.setLevel(logging.INFO)
    chat_logger.propagate = False
    root_logger._test_agent_logging_configured = True
    root_logger._test_agent_log_file = str(log_file)
    logger.info("Log file: %s", log_file)


def configure_agent_logger(
    session_storage_dir: str | None,
    session_id: str | None,
    agent_id: str | None,
) -> None:
    if session_storage_dir and session_id and agent_id:
        os.environ["AGENT_LOG_DIR"] = str(
            Path(session_storage_dir).expanduser() / session_id / "agents" / agent_id / "logs"
        )
    _configure_logging()
