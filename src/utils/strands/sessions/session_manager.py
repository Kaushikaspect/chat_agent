import os

import strands._identifier as _identifier
from strands.types.session import Session
from strands.types.exceptions import SessionException
from strands.session.file_session_manager import FileSessionManager


class ExactNameFileSessionManager(FileSessionManager):
    """File session manager that uses exact session and agent IDs as folder names."""

    def _get_session_path(self, session_id: str) -> str:
        session_id = _identifier.validate(session_id, _identifier.Identifier.SESSION)
        return os.path.join(self.storage_dir, session_id)

    def _get_agent_path(self, session_id: str, agent_id: str) -> str:
        session_path = self._get_session_path(session_id)
        agent_id = _identifier.validate(agent_id, _identifier.Identifier.AGENT)
        return os.path.join(session_path, "agents", agent_id)

    def _get_multi_agent_path(self, session_id: str, multi_agent_id: str) -> str:
        session_path = self._get_session_path(session_id)
        multi_agent_id = _identifier.validate(multi_agent_id, _identifier.Identifier.AGENT)
        return os.path.join(session_path, "multi_agents", multi_agent_id)

    def create_session(self, session: Session, **kwargs) -> Session:
        """Create a new session while allowing pre-created directories such as log folders."""
        session_dir = self._get_session_path(session.session_id)
        session_file = os.path.join(session_dir, "session.json")
        if os.path.exists(session_file):
            raise SessionException(f"Session {session.session_id} already exists")

        os.makedirs(session_dir, exist_ok=True)
        os.makedirs(os.path.join(session_dir, "agents"), exist_ok=True)
        os.makedirs(os.path.join(session_dir, "multi_agents"), exist_ok=True)

        self._write_file(session_file, session.to_dict())
        return session
