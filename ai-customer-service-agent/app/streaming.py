"""Server-Sent Events streaming for the customer service chat flow.

Exposes an async generator that orchestrates the full RAG pipeline and emits
SSE-formatted events so the frontend can render the answer token by token.
"""

import asyncio
import json
import logging
from typing import Any, AsyncGenerator

from app.agent import analyze_question
from app.classifier import classify_question
from app.config import Settings, get_settings
from app.fallback_generator import generate_fallback_response
from app.rag_chain import retrieve_references
from app.schemas import ChatResponse, RetrievedDocument

logger = logging.getLogger(__name__)


def _sse_event(data: dict[str, Any]) -> str:
    """Format a dict as a single SSE ``data:`` line."""
    return f"data: {json.dumps(data, ensure_ascii=False)}\n\n"


async def _stream_llm_tokens(prompt: str, settings: Settings) -> AsyncGenerator[str, None]:
    """Yield tokens from the OpenAI-compatible LLM one at a time.

    Falls back to ``RuntimeError`` if the API key is missing so the caller
    can switch to the template fallback.
    """
    if not settings.llm_enabled:
        raise RuntimeError("LLM is not enabled – no API key configured")

    from app.llm_client import astream_llm

    async for token in astream_llm(prompt, settings):
        yield token


async def _stream_fallback_words(text: str, delay_ms: int = 30) -> AsyncGenerator[str, None]:
    """Yield words from *text* one at a time with a small delay.

    Simulates streaming for the offline / fallback path.
    """
    words = text.split(" ")
    for i, word in enumerate(words):
        yield word if i == 0 else f" {word}"
        await asyncio.sleep(delay_ms / 1000.0)


async def generate_sse_events(
    question: str,
    session_id: str = "",
    history_text: str = "",
    settings: Settings | None = None,
) -> AsyncGenerator[str, None]:
    """Orchestrate the full streaming RAG + Agent flow and yield SSE events.

    Event types
    -----------
    ``status``
        Emitted once after classification and agent decision, carrying
        ``category`` and ``need_human``.
    ``token``
        Emitted repeatedly as the LLM (or fallback) produces answer text.
    ``done``
        Emitted after the full answer is available.  Carries the complete
        ``answer``, ``category``, ``need_human``, ``missing_fields``,
        ``references``, ``llm_used`` and ``session_id``.
    ``error``
        Emitted when a fatal error occurs before any answer is produced.
    """
    current_settings = settings or get_settings()

    # ── Step 1: classify & decide (synchronous, fast) ──────────────────
    try:
        category = classify_question(question)
        decision = analyze_question(question, category)
    except Exception:
        logger.exception("Classification failed for question=%s", question[:80])
        yield _sse_event({"type": "error", "message": "问题分析失败，请稍后重试。"})
        return

    # ── Step 2: retrieve references ────────────────────────────────────
    references: list[RetrievedDocument] = []
    try:
        references = await asyncio.to_thread(
            retrieve_references,
            question,
            settings=current_settings,
        )
    except Exception:
        logger.exception("Retrieval failed for question=%s", question[:80])
        # Continue without references — LLM / fallback can still answer

    yield _sse_event(
        {
            "type": "status",
            "category": category,
            "need_human": decision.need_human,
        }
    )

    # ── Step 3: stream answer ─────────────────────────────────────────
    accumulated: list[str] = []
    llm_used = False

    if current_settings.llm_enabled:
        from app.prompts import build_customer_service_prompt

        prompt = build_customer_service_prompt(
            question=question,
            decision=decision,
            references=references,
            history_text=history_text,
        )

        try:
            async for token in _stream_llm_tokens(prompt, current_settings):
                accumulated.append(token)
                yield _sse_event({"type": "token", "content": token})
            llm_used = True
        except Exception:
            logger.exception("LLM streaming failed, falling back to template")
            # Fall through to fallback
            accumulated.clear()

    if not llm_used:
        answer_text = generate_fallback_response(
            question=question,
            decision=decision,
            references=references,
        )
        async for word in _stream_fallback_words(
            answer_text,
            delay_ms=current_settings.streaming_delay_ms,
        ):
            accumulated.append(word)
            yield _sse_event({"type": "token", "content": word})

    answer = "".join(accumulated).strip()

    # ── Step 4: final "done" event ─────────────────────────────────────
    yield _sse_event(
        {
            "type": "done",
            "answer": answer,
            "category": decision.category,
            "need_human": decision.need_human,
            "missing_fields": decision.missing_fields,
            "references": [ref.model_dump() for ref in references],
            "llm_used": llm_used,
            "session_id": session_id,
        }
    )
