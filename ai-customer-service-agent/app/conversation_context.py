"""Load and format recent conversation history for multi-turn dialogue."""

import logging

from sqlalchemy.orm import Session

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


def load_recent_history(
    db: Session,
    session_id: str,
    max_turns: int | None = None,
    settings: Settings | None = None,
) -> list[dict[str, str]]:
    """Load the most recent N conversation turns from the database.

    Returns a list of ``{"role": "user" | "assistant", "content": str}``
    ordered chronologically (oldest first).

    Database errors are logged and swallowed so that history loading never
    blocks the chat flow — an empty list is returned instead.
    """
    current_settings = settings or get_settings()
    limit = max_turns if max_turns is not None else current_settings.conversation_history_turns

    if limit <= 0:
        return []

    from app.chat_history import load_recent_conversation

    try:
        records = load_recent_conversation(
            db=db,
            session_id=session_id,
            max_turns=limit,
        )
    except Exception:
        logger.exception(
            "Failed to load conversation history session_id=%s",
            session_id,
        )
        return []

    history: list[dict[str, str]] = []
    for record in records:
        history.append({"role": "user", "content": record.question})
        history.append({"role": "assistant", "content": record.answer})

    return history


def format_history_for_prompt(
    history: list[dict[str, str]],
    max_chars: int | None = None,
    settings: Settings | None = None,
) -> str:
    """Format conversation history into a text block suitable for the LLM prompt.

    If *max_chars* is exceeded, the oldest turns are truncated first.
    Returns an empty string when there is no history.
    """
    if not history:
        return ""

    current_settings = settings or get_settings()
    char_limit = max_chars if max_chars is not None else current_settings.conversation_history_max_chars

    lines: list[str] = []
    total = 0

    # Build from most recent to oldest so we can truncate the oldest
    for turn in reversed(history):
        role_label = "用户" if turn["role"] == "user" else "客服"
        line = f"{role_label}：{turn['content']}"
        if total + len(line) > char_limit:
            # Truncate oldest — stop building (they are older items)
            if lines:
                lines.append("… 更早的对话已省略 …")
            break
        lines.append(line)
        total += len(line)

    if not lines:
        return ""

    # Reverse back to chronological order
    return "【对话历史】\n" + "\n".join(reversed(lines))


def build_history_context(
    db: Session,
    session_id: str,
    max_turns: int | None = None,
    max_chars: int | None = None,
    settings: Settings | None = None,
) -> str:
    """Convenience: load history and format it in one call.

    Returns a prompt-ready string (empty when there is no history).
    Database failures are handled gracefully.
    """
    history = load_recent_history(
        db=db,
        session_id=session_id,
        max_turns=max_turns,
        settings=settings,
    )
    return format_history_for_prompt(
        history,
        max_chars=max_chars,
        settings=settings,
    )
