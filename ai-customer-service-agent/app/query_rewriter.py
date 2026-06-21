"""Query rewriting for RAG enhancement.

When enabled, uses the LLM to rewrite ambiguous or short user queries into
more precise retrieval queries before they hit the vector store.
"""

from app.config import Settings, get_settings


REWRITE_PROMPT = """你是一个检索查询改写助手。请将以下客服查询改写为更精确的检索查询。
要求：
1. 保留原始意图
2. 扩展可能的术语变体和同义词
3. 只输出改写后的查询，不要输出任何解释

原始查询：{question}
改写查询："""


def rewrite_query(
    question: str,
    settings: Settings | None = None,
) -> str:
    """Rewrite a user question for better retrieval.

    When *query_rewriting_enabled* is ``False`` (the default), the original
    question is returned unchanged.

    When LLM is unavailable, falls back to the original question.
    """
    current_settings = settings or get_settings()

    if not current_settings.query_rewriting_enabled:
        return question

    if not current_settings.llm_enabled:
        return question

    try:
        from app.llm_client import call_llm

        prompt = REWRITE_PROMPT.format(question=question)
        rewritten = call_llm(prompt, current_settings, timeout=15.0)
        result = rewritten.strip()
        return result if result else question
    except Exception:
        return question
