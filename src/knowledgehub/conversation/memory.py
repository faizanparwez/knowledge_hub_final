from collections import defaultdict
from threading import RLock


# In-memory conversation storage
_sessions = defaultdict(list)

_lock = RLock()


def _session_key(user_id: str, session_id: str):
    """
    Create a session key tied to a specific user.
    """

    if not user_id or not session_id:
        raise ValueError(
            "user_id and session_id are required"
        )

    return (user_id, session_id)


def get_history(user_id: str, session_id: str):
    """
    Retrieve conversation history for one user/session.
    """

    key = _session_key(user_id, session_id)

    with _lock:
        return [
            message.copy()
            for message in _sessions.get(key, [])
        ]


def add_message(
    user_id: str,
    session_id: str,
    role: str,
    content: str,
):
    """
    Store one conversation message.
    """

    if role not in {"user", "assistant"}:
        raise ValueError("Invalid message role")

    if not isinstance(content, str):
        raise ValueError("Message content must be a string")

    key = _session_key(user_id, session_id)

    with _lock:
        _sessions[key].append({
            "role": role,
            "content": content,
        })


def clear_history(user_id: str, session_id: str):
    """
    Clear a specific user's session.
    """

    key = _session_key(user_id, session_id)

    with _lock:
        _sessions.pop(key, None)