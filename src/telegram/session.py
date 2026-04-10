from dataclasses import dataclass, field

from pydantic_ai import DeferredToolRequests
from pydantic_ai.messages import ModelMessage

# Per-user session state
_sessions: dict[int, "UserSession"] = {}


@dataclass
class DeferredRun:
    """State needed to resume an agent run after user approves/rejects."""
    requests: DeferredToolRequests
    messages: list[ModelMessage]


class UserSession:
    def __init__(self):
        self.chat_history: list[ModelMessage] = []
        self.pending_deferred: dict[str, DeferredRun] = {}
        # Maps short_id (used in Telegram callback_data) -> (run_id, tool_call_id)
        self.callback_to_tool: dict[str, tuple[str, str]] = {}
        self.trace_enabled: bool = True


def get_session(user_id: int) -> UserSession:
    if user_id not in _sessions:
        _sessions[user_id] = UserSession()
    return _sessions[user_id]


def clear_session(user_id: int):
    _sessions.pop(user_id, None)
