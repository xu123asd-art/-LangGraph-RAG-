import asyncio
from typing import Any, AsyncGenerator

from app.config import Settings, get_settings
from app.schemas import LlmStatusResponse


def build_chat_model_kwargs(
    settings: Settings,
    timeout: float | None = None,
) -> dict[str, Any]:
    kwargs: dict[str, Any] = {
        "model": settings.llm_model,
        "temperature": settings.llm_temperature,
        "api_key": settings.openai_api_key,
    }

    if settings.openai_base_url.strip():
        kwargs["base_url"] = settings.openai_base_url.strip()

    if timeout is not None:
        kwargs["timeout"] = timeout

    return kwargs


def build_llm_status(settings: Settings | None = None) -> LlmStatusResponse:
    current_settings = settings or get_settings()

    return LlmStatusResponse(
        enabled=current_settings.llm_enabled,
        status="configured" if current_settings.llm_enabled else "disabled",
        model=current_settings.llm_model,
        base_url=current_settings.openai_base_url.strip(),
    )


def call_llm(prompt: str, settings: Settings | None = None, timeout: float | None = None) -> str:
    """Call the external LLM with a timeout guard.

    If *timeout* seconds elapse without a response, a ``TimeoutError`` is raised
    so that the caller can fall back to a template-based answer.
    """

    current_settings = settings or get_settings()

    if not current_settings.llm_enabled:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    if timeout is None:
        timeout = float(current_settings.api_timeout_seconds)

    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(**build_chat_model_kwargs(current_settings, timeout=timeout))
    response = llm.invoke(prompt)
    return str(response.content)


async def astream_llm(
    prompt: str,
    settings: Settings | None = None,
    timeout: float | None = None,
) -> AsyncGenerator[str, None]:
    """Stream the LLM response token by token.

    Uses ``ChatOpenAI.astream()`` for non-blocking token generation.
    Yields individual content chunks.  If *timeout* seconds elapse
    without *any* token, a ``TimeoutError`` is raised.
    """

    current_settings = settings or get_settings()

    if not current_settings.llm_enabled:
        raise RuntimeError("OPENAI_API_KEY is not configured.")

    from langchain_openai import ChatOpenAI

    llm = ChatOpenAI(
        **build_chat_model_kwargs(current_settings, timeout=timeout),
        streaming=True,
    )

    if timeout is None:
        timeout = float(current_settings.api_timeout_seconds)

    try:
        async with asyncio.timeout(timeout):
            async for chunk in _as_stream_chunks(llm, prompt):
                yield chunk
    except asyncio.TimeoutError:
        raise TimeoutError(f"LLM streaming timed out after {timeout}s")


async def _as_stream_chunks(llm, prompt: str) -> AsyncGenerator[str, None]:
    """Internal: iterate over ``llm.astream()`` and yield content pieces."""
    async for chunk in llm.astream(prompt):
        content = getattr(chunk, "content", None)
        if content:
            yield str(content)
