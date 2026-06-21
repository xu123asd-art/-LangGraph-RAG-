import json
import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import ChatRecord
from app.schemas import ChatResponse


def create_session_id() -> str:
    return uuid.uuid4().hex


def save_chat_record(
    db: Session,
    session_id: str,
    question: str,
    response: ChatResponse,
) -> ChatRecord:
    record = ChatRecord(
        session_id=session_id,
        question=question,
        answer=response.answer,
        category=response.category,
        need_human=response.need_human,
        missing_fields_json=json.dumps(response.missing_fields, ensure_ascii=False),
        references_json=json.dumps(
            [document.model_dump() for document in response.references],
            ensure_ascii=False,
        ),
        llm_used=response.llm_used,
    )

    db.add(record)
    db.commit()
    db.refresh(record)

    return record


def list_chat_records(
    db: Session,
    session_id: str,
    limit: int = 20,
    offset: int = 0,
) -> list[ChatRecord]:
    statement = (
        select(ChatRecord)
        .where(ChatRecord.session_id == session_id)
        .order_by(ChatRecord.created_at.asc())
        .offset(offset)
        .limit(limit)
    )

    return list(db.scalars(statement).all())


def parse_json_list(value: str) -> list[Any]:
    try:
        parsed = json.loads(value)
    except json.JSONDecodeError:
        return []

    if isinstance(parsed, list):
        return parsed

    return []


def record_to_dict(record: ChatRecord) -> dict[str, Any]:
    return {
        "id": record.id,
        "session_id": record.session_id,
        "question": record.question,
        "answer": record.answer,
        "category": record.category,
        "need_human": record.need_human,
        "missing_fields": parse_json_list(record.missing_fields_json),
        "references": parse_json_list(record.references_json),
        "llm_used": record.llm_used,
        "created_at": record.created_at.isoformat(),
    }


def load_recent_conversation(
    db: Session,
    session_id: str,
    max_turns: int = 5,
) -> list[ChatRecord]:
    """Return the most recent *max_turns* chat records for a session.

    Records are ordered oldest-first so they can be consumed as
    chronological conversation history.
    """
    statement = (
        select(ChatRecord)
        .where(ChatRecord.session_id == session_id)
        .order_by(ChatRecord.created_at.desc())
        .limit(max_turns)
    )

    # Fetch newest N, then reverse to chronological order
    records = list(db.scalars(statement).all())
    records.reverse()
    return records
