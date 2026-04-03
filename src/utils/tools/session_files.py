from glob import has_magic
from pathlib import Path
from typing import Any

from strands import tool
from strands_tools.file_read import file_read as strands_file_read
from strands_tools.file_write import file_write as strands_file_write


def _ensure_within_root(path: Path, root: Path) -> Path:
    resolved_path = path.resolve(strict=False)
    resolved_root = root.resolve(strict=False)

    try:
        resolved_path.relative_to(resolved_root)
    except ValueError as exc:
        raise ValueError(f"Path '{path}' is outside the allowed directory") from exc

    return resolved_path


def _resolve_pattern_path(raw_path: str, root: Path) -> str:
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate

    parts: list[str] = []
    for part in candidate.parts:
        if has_magic(part):
            break
        parts.append(part)

    prefix = Path(*parts) if parts else candidate.anchor or "."
    _ensure_within_root(Path(prefix), root)
    return str(candidate)


def _resolve_path(raw_path: str, root: Path) -> str:
    candidate = Path(raw_path).expanduser()
    if not candidate.is_absolute():
        candidate = root / candidate

    if has_magic(str(candidate)):
        return _resolve_pattern_path(raw_path, root)

    return str(_ensure_within_root(candidate, root))


def _resolve_paths(raw_paths: str, root: Path) -> str:
    resolved_paths = []
    for raw_path in [part.strip() for part in raw_paths.split(",") if part.strip()]:
        resolved_paths.append(_resolve_path(raw_path, root))

    if not resolved_paths:
        raise ValueError("At least one path is required")

    return ",".join(resolved_paths)


def build_session_file_tools(session_root: Path, agent_id: str) -> list[Any]:
    write_root = session_root / "agents" / agent_id / "temp"

    @tool
    def session_file_read(
        path: str,
        mode: str,
        format: str | None = None,
        neutral_name: str | None = None,
        comparison_path: str | None = None,
        diff_type: str = "unified",
        git_history: bool = True,
        num_revisions: int = 5,
        start_line: int | None = None,
        end_line: int | None = None,
        chunk_size: int | None = None,
        chunk_offset: int = 0,
        search_pattern: str | None = None,
        context_lines: int = 2,
        recursive: bool = True,
    ) -> dict[str, Any]:
        """
        Read files only inside the current session directory.

        Relative paths are resolved from the session root. Access outside the
        current session is rejected.
        """
        tool_input: dict[str, Any] = {
            "path": _resolve_paths(path, session_root),
            "mode": mode,
            "diff_type": diff_type,
            "git_history": git_history,
            "num_revisions": num_revisions,
            "chunk_offset": chunk_offset,
            "context_lines": context_lines,
            "recursive": recursive,
        }

        optional_values = {
            "format": format,
            "neutral_name": neutral_name,
            "comparison_path": (_resolve_path(comparison_path, session_root) if comparison_path else None),
            "start_line": start_line,
            "end_line": end_line,
            "chunk_size": chunk_size,
            "search_pattern": search_pattern,
        }

        for key, value in optional_values.items():
            if value is not None:
                tool_input[key] = value

        return strands_file_read({"toolUseId": "session_file_read", "input": tool_input})

    @tool
    def session_file_write(path: str, content: str) -> dict[str, Any]:
        """
        Write files only inside the current agent temp directory.

        Relative paths are resolved from `agents/<agent_id>/temp`. Access
        outside that directory is rejected.
        """
        tool_input = {
            "path": _resolve_path(path, write_root),
            "content": content,
        }
        return strands_file_write({"toolUseId": "session_file_write", "input": tool_input})

    return [session_file_read, session_file_write]
