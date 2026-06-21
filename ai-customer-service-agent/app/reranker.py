"""Cross-encoder reranking for RAG results.

Uses a sentence-transformers cross-encoder to score each (query, document)
pair and re-rank the candidate set.
"""

import logging

from app.config import Settings, get_settings
from app.schemas import RetrievedDocument

logger = logging.getLogger(__name__)

_reranker = None
_reranker_model_name: str | None = None


def _get_reranker(model_name: str):
    """Lazy-load the cross-encoder — the model (~100 MB) is downloaded once."""
    global _reranker, _reranker_model_name

    if _reranker is not None and _reranker_model_name == model_name:
        return _reranker

    from sentence_transformers import CrossEncoder

    logger.info("Loading cross-encoder model: %s", model_name)
    _reranker = CrossEncoder(model_name)
    _reranker_model_name = model_name
    return _reranker


def rerank_documents(
    query: str,
    documents: list[RetrievedDocument],
    top_k: int | None = None,
    settings: Settings | None = None,
) -> list[RetrievedDocument]:
    """Re-rank *documents* using a cross-encoder.

    Each (query, document) pair is scored independently.  Documents are
    sorted by cross-encoder score descending and the top *top_k* are
    returned.

    When *reranking_enabled* is ``False``, returns *documents* unchanged.
    """
    current_settings = settings or get_settings()

    if not current_settings.reranking_enabled:
        return documents

    if not documents:
        return []

    k = top_k or current_settings.reranker_top_k

    try:
        model = _get_reranker(current_settings.reranker_model)

        pairs = [(query, doc.content) for doc in documents]
        scores = model.predict(pairs)

        # Sort by cross-encoder score descending
        scored = list(zip(documents, scores))
        scored.sort(key=lambda item: item[1], reverse=True)

        reranked = [doc for doc, _ in scored[:k]]

        # Update scores for transparency
        for i, (doc, score) in enumerate(scored[:k]):
            reranked[i] = doc.model_copy(update={"score": float(score)})

        return reranked

    except Exception:
        logger.exception("Cross-encoder reranking failed, returning original order")
        return documents[:k]
