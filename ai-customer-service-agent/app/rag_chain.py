import inspect
from collections.abc import Callable

from app.agent import analyze_question
from app.classifier import classify_question
from app.config import Settings, get_settings
from app.fallback_generator import generate_fallback_response
from app.llm_client import call_llm as call_external_llm
from app.prompts import build_customer_service_prompt
from app.schemas import ChatResponse, RetrievedDocument
from app.vector_store import search_knowledge


Retriever = Callable[..., list[RetrievedDocument]]
LlmGenerator = Callable[[str], str]


def retrieve_references(
    question: str,
    settings: Settings | None = None,
) -> list[RetrievedDocument]:
    """Search related knowledge using the configurable RAG pipeline.

    Pipeline steps (each can be toggled via *settings*):

    1. **Query rewriting** — LLM rewrites the question for better retrieval
       (disabled by default).
    2. **Hybrid search** — BM25 + FAISS vector search with Reciprocal Rank
       Fusion (enabled by default).
    3. **Re-ranking** — Cross-encoder re-scores and re-orders candidates
       (enabled by default).

    Falls back to simple vector search when hybrid is disabled.
    """
    cfg = settings or get_settings()

    # Step 1: Query rewriting (optional)
    search_query = question
    if cfg.query_rewriting_enabled:
        from app.query_rewriter import rewrite_query

        try:
            rewritten = rewrite_query(question, settings=cfg)
            if rewritten and rewritten != question:
                search_query = rewritten
        except Exception:
            pass  # fall back to original question

    # Step 2: Retrieval (hybrid or simple vector)
    if cfg.hybrid_search_enabled:
        from app.hybrid_search import hybrid_search

        results = hybrid_search(search_query, top_k=cfg.top_k * 2, settings=cfg)
    else:
        results = search_knowledge(
            search_query,
            top_k=cfg.top_k,
            settings=cfg,
        )

    # Step 3: Re-ranking (optional)
    if cfg.reranking_enabled and len(results) > cfg.reranker_top_k:
        from app.reranker import rerank_documents

        results = rerank_documents(question, results, cfg.reranker_top_k, settings=cfg)

    return results


def call_llm(
    prompt: str,
    settings: Settings | None = None,
    timeout: float | None = None,
) -> str:
    """Keep a stable rag_chain-level API while delegating to llm_client."""

    return call_external_llm(prompt, settings, timeout=timeout)


def answer_question(
    question: str,
    retriever: Retriever | None = None,
    llm_generator: LlmGenerator | None = None,
    settings: Settings | None = None,
    timeout: float | None = None,
    history_text: str = "",
    use_graph_agent: bool = False,
) -> ChatResponse:
    """Run the customer-service RAG flow.

    When *timeout* seconds elapse during either retrieval or LLM generation, the
    call is interrupted and a template-based fallback is returned instead.

    If both steps finish within the budget the LLM result is used; otherwise
    ``llm_used=False`` and the answer falls back to ``generate_fallback_response``.

    *history_text* is optional pre-formatted conversation history that is
    injected into the LLM prompt when non-empty.

    When *use_graph_agent* is ``True`` **and** the LangGraph workflow produces
    a valid result, that result is returned.  On failure, the function
    falls back to the linear pipeline.
    """

    current_settings = settings or get_settings()

    # ── FAQ cache lookup (read path) ────────────────────────────────
    if current_settings.faq_cache_enabled:
        from app.faq_cache import cached_answer_or_none

        cached = cached_answer_or_none(question, settings=current_settings)
        if cached is not None:
            return cached

    # ── LangGraph agent path (optional) ──────────────────────────────
    if use_graph_agent and current_settings.graph_agent_enabled:
        try:
            from app.graph_agent import run_agent

            graph_result = run_agent(
                question=question,
                session_id="",
                history_text=history_text,
                settings=current_settings,
            )
            if graph_result is not None:
                return graph_result
        except Exception:
            pass  # fall through to linear pipeline

    # ── Linear pipeline (existing, backward-compatible) ──────────────

    if timeout is None:
        timeout = float(current_settings.api_timeout_seconds)

    # Reserve a fraction of the budget for retrieval so the LLM still has time
    retriever_timeout = min(timeout * 0.2, 10.0)
    llm_timeout = max(timeout - retriever_timeout, 1.0)

    category = classify_question(question)
    decision = analyze_question(question, category)

    references: list[RetrievedDocument] = []

    reference_retriever = retriever or retrieve_references
    try:
        # Pass only the optional arguments explicitly supported by the retriever.
        sig = inspect.signature(reference_retriever)
        params = sig.parameters
        accepts_kwargs = any(
            parameter.kind is inspect.Parameter.VAR_KEYWORD
            for parameter in params.values()
        )
        retriever_kwargs = {}
        if "settings" in params or accepts_kwargs:
            retriever_kwargs["settings"] = current_settings
        if "timeout" in params or accepts_kwargs:
            retriever_kwargs["timeout"] = retriever_timeout
        references = reference_retriever(question, **retriever_kwargs)
    except TimeoutError:
        # Retrieval timed out — references stay empty, LLM will still try
        pass

    llm_used = False

    if current_settings.llm_enabled:
        prompt = build_customer_service_prompt(
            question=question,
            decision=decision,
            references=references,
            history_text=history_text,
        )

        try:
            generator = llm_generator or (
                lambda prompt_text: call_llm(prompt_text, current_settings, timeout=llm_timeout)
            )
            answer = generator(prompt)
            llm_used = True
        except (TimeoutError, Exception):
            answer = generate_fallback_response(
                question=question,
                decision=decision,
                references=references,
            )
    else:
        answer = generate_fallback_response(
            question=question,
            decision=decision,
            references=references,
        )

    response = ChatResponse(
        answer=answer,
        category=decision.category,
        need_human=decision.need_human,
        missing_fields=decision.missing_fields,
        references=references,
        llm_used=llm_used,
    )

    # ── FAQ cache write ─────────────────────────────────────────────
    if current_settings.faq_cache_enabled:
        from app.faq_cache import cache_answer

        try:
            cache_answer(question, response, settings=current_settings)
        except Exception:
            pass  # cache write failure is non-critical

    return response
