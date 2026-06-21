import json
import logging
from time import perf_counter

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.responses import FileResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from sqlalchemy.orm import Session

from app.chat_history import (
    create_session_id,
    list_chat_records,
    record_to_dict,
    save_chat_record,
)
from app.config import get_settings
from app.conversation_context import build_history_context
from app.database import get_db
from app.llm_client import build_llm_status
from app.middleware import RequestIdMiddleware
from app.rag_chain import answer_question
from app.request_context import get_request_id
from app.schemas import (
    ChatHistoryResponse,
    ChatRequest,
    ChatResponse,
    LlmStatusResponse,
)
from app.streaming import generate_sse_events


logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    """Create the FastAPI application."""

    settings = get_settings()

    application = FastAPI(
        title=settings.app_name,
        version="0.1.0",
        description="基于 LangChain 的 RAG 与 Agent 智能客服问答系统",
    )
    if settings.static_dir.exists():
        application.mount(
            "/static",
            StaticFiles(directory=settings.static_dir),
            name="static",
        )

    # Conditionally enable rate limiting
    if settings.rate_limit_enabled:
        from app.rate_limiter import RateLimitMiddleware

        application.add_middleware(RateLimitMiddleware)

    # Register request tracing last so it wraps every response, including 429s.
    application.add_middleware(RequestIdMiddleware)

    @application.get("/health")
    def health_check() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/llm/status", response_model=LlmStatusResponse)
    def llm_status() -> LlmStatusResponse:
        return build_llm_status(settings)

    @application.get("/")
    def index():
        index_path = settings.static_dir / "index.html"
        if index_path.exists():
            return FileResponse(index_path)

        return {
            "message": settings.app_name,
            "docs": "/docs",
            "chat_endpoint": "/chat",
        }

    @application.post("/chat", response_model=ChatResponse)
    def chat(request: ChatRequest, db: Session = Depends(get_db)) -> ChatResponse:
        settings = get_settings()
        current_session_id = request.session_id or create_session_id()
        current_request_id = get_request_id()
        request_started_at = perf_counter()

        try:
            history_text = build_history_context(
                db=db,
                session_id=current_session_id,
                settings=settings,
            )
        except Exception:
            logger.exception(
                "Failed to build history context request_id=%s session_id=%s",
                current_request_id,
                current_session_id,
                extra={
                    "request_id": current_request_id,
                    "session_id": current_session_id,
                },
            )
            history_text = ""

        try:
            response = answer_question(
                request.question,
                settings=settings,
                timeout=float(settings.api_timeout_seconds),
                history_text=history_text,
                use_graph_agent=settings.graph_agent_enabled,
            )
        except TimeoutError:
            logger.warning(
                "Chat request timed out request_id=%s session_id=%s",
                current_request_id,
                current_session_id,
                extra={
                    "request_id": current_request_id,
                    "session_id": current_session_id,
                },
            )
            raise HTTPException(
                status_code=504,
                detail="服务暂不可用，请稍后重试",
            )

        response = response.model_copy(update={"session_id": current_session_id})

        try:
            save_chat_record(
                db=db,
                session_id=current_session_id,
                question=request.question,
                response=response,
            )
        except Exception:
            logger.exception(
                "Failed to save chat record request_id=%s session_id=%s",
                current_request_id,
                current_session_id,
                extra={
                    "request_id": current_request_id,
                    "session_id": current_session_id,
                },
            )

        latency_ms = int(round((perf_counter() - request_started_at) * 1000))
        logger.info(
            "Chat request completed request_id=%s session_id=%s category=%s llm_used=%s "
            "need_human=%s latency_ms=%s",
            current_request_id,
            current_session_id,
            response.category,
            response.llm_used,
            response.need_human,
            latency_ms,
            extra={
                "request_id": current_request_id,
                "session_id": current_session_id,
                "category": response.category,
                "llm_used": response.llm_used,
                "need_human": response.need_human,
                "latency_ms": latency_ms,
            },
        )

        return response

    @application.get("/history/{session_id}", response_model=ChatHistoryResponse)
    def chat_history(
        session_id: str,
        limit: int = Query(default=20, ge=1, le=100),
        offset: int = Query(default=0, ge=0),
        db: Session = Depends(get_db),
    ) -> ChatHistoryResponse:
        records = list_chat_records(
            db=db,
            session_id=session_id,
            limit=limit,
            offset=offset,
        )

        return ChatHistoryResponse(
            session_id=session_id,
            records=[record_to_dict(record) for record in records],
        )

    async def chat_stream(
        request: ChatRequest, db: Session = Depends(get_db)
    ) -> StreamingResponse:
        """Streaming chat endpoint using Server-Sent Events."""
        settings = get_settings()
        current_session_id = request.session_id or create_session_id()
        current_request_id = get_request_id()

        # Load conversation history (graceful degradation on failure)
        try:
            history_text = build_history_context(
                db=db,
                session_id=current_session_id,
                settings=settings,
            )
        except Exception:
            logger.exception(
                "Failed to build history context for stream request_id=%s session_id=%s",
                current_request_id,
                current_session_id,
            )
            history_text = ""

        async def event_stream():
            async for sse_chunk in generate_sse_events(
                question=request.question,
                session_id=current_session_id,
                history_text=history_text,
                settings=settings,
            ):
                if sse_chunk.startswith("data: "):
                    try:
                        payload = json.loads(sse_chunk[6:].strip())
                    except json.JSONDecodeError:
                        payload = {}

                    if payload.get("type") == "done":
                        completed_response = ChatResponse(
                            session_id=current_session_id,
                            answer=payload.get("answer", ""),
                            category=payload.get("category", "通用问题"),
                            need_human=payload.get("need_human", False),
                            missing_fields=payload.get("missing_fields", []),
                            references=payload.get("references", []),
                            llm_used=payload.get("llm_used", False),
                        )
                        try:
                            save_chat_record(
                                db=db,
                                session_id=current_session_id,
                                question=request.question,
                                response=completed_response,
                            )
                        except Exception:
                            logger.exception(
                                "Failed to save streaming chat record "
                                "request_id=%s session_id=%s",
                                current_request_id,
                                current_session_id,
                            )
                yield sse_chunk

        return StreamingResponse(
            event_stream(),
            media_type="text/event-stream",
            headers={
                "Cache-Control": "no-cache",
                "Connection": "keep-alive",
                "X-Accel-Buffering": "no",
                "X-Request-ID": current_request_id,
            },
        )

    if settings.streaming_enabled:
        application.add_api_route(
            "/chat/stream",
            chat_stream,
            methods=["POST"],
        )

    return application


app = create_app()
