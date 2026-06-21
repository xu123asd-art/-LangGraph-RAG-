"""Hybrid search: BM25 keyword retrieval + FAISS vector similarity.

Combines two retrieval strategies using Reciprocal Rank Fusion (RRF)
to produce a merged, re-ranked result list.
"""

from app.config import Settings, get_settings
from app.schemas import RetrievedDocument
from app.vector_store import load_knowledge_base, split_knowledge_base

# Lazily-built in-memory BM25 index
_bm25_corpus: list[str] | None = None
_bm25: object | None = None
_bm25_source_path = None


def _build_bm25(settings: Settings | None = None) -> object:
    """Build (or return cached) BM25 index from the knowledge base."""
    global _bm25_corpus, _bm25, _bm25_source_path

    current_settings = settings or get_settings()

    if _bm25 is not None and _bm25_source_path == current_settings.knowledge_base_path:
        return _bm25

    from rank_bm25 import BM25Okapi

    raw = load_knowledge_base(current_settings.knowledge_base_path)
    docs = split_knowledge_base(raw)
    _bm25_corpus = [doc.page_content for doc in docs]

    # Simple character-level tokenization for Chinese
    tokenized = [list(text) for text in _bm25_corpus]
    _bm25 = BM25Okapi(tokenized)
    _bm25_source_path = current_settings.knowledge_base_path
    return _bm25


def _bm25_search(
    query: str,
    top_k: int,
    settings: Settings | None = None,
) -> list[tuple[str, float]]:
    """Run BM25 search and return (text, score) pairs."""
    bm25 = _build_bm25(settings)
    tokenized_query = list(query)
    scores = bm25.get_scores(tokenized_query)

    # Sort indices by score descending
    indices = sorted(range(len(scores)), key=lambda i: scores[i], reverse=True)[:top_k]

    results: list[tuple[str, float]] = []
    for idx in indices:
        if _bm25_corpus and idx < len(_bm25_corpus):
            results.append((_bm25_corpus[idx], float(scores[idx])))
    return results


def reciprocal_rank_fusion(
    vector_results: list[RetrievedDocument],
    bm25_results: list[tuple[str, float]],
    k: int = 60,
    vector_weight: float = 1.0,
    bm25_weight: float = 1.0,
) -> list[RetrievedDocument]:
    """Fuse vector and BM25 results using Reciprocal Rank Fusion.

    Each document gets a score of ``1 / (k + rank)`` in each result list.
    The two RRF scores are summed, and documents are sorted by total score
    descending.
    """
    from collections import OrderedDict

    # Map: content hash -> (document, rrf_score)
    fused: OrderedDict[str, tuple[RetrievedDocument, float]] = OrderedDict()

    # Add vector results with their ranks
    for rank, doc in enumerate(vector_results, start=1):
        key = doc.content[:80]  # approximate dedup key
        rrf = vector_weight / (k + rank)
        if key in fused:
            existing_doc, existing_score = fused[key]
            fused[key] = (existing_doc, existing_score + rrf)
        else:
            fused[key] = (doc, rrf)

    # Add BM25 results with their ranks
    for rank, (text, bm25_score) in enumerate(bm25_results, start=1):
        key = text[:80]
        rrf = bm25_weight / (k + rank)
        if key in fused:
            existing_doc, existing_score = fused[key]
            fused[key] = (existing_doc, existing_score + rrf)
        else:
            doc = RetrievedDocument(
                content=text,
                source="knowledge_base.txt",
                score=bm25_score,
            )
            fused[key] = (doc, rrf)

    # Sort by RRF score descending
    sorted_items = sorted(fused.values(), key=lambda item: item[1], reverse=True)
    return [item[0] for item in sorted_items]


def hybrid_search(
    query: str,
    top_k: int | None = None,
    settings: Settings | None = None,
) -> list[RetrievedDocument]:
    """Run hybrid BM25 + vector search and return merged results.

    Fetches ``top_k * 2`` candidates from each strategy so the RRF fusion
    has a rich pool to re-rank from.
    """
    current_settings = settings or get_settings()
    k = top_k or current_settings.top_k

    # Vector search
    from app.vector_store import search_knowledge

    vector_results = search_knowledge(
        query,
        top_k=k * 2,
        settings=current_settings,
    )

    # BM25 search
    bm25_results = _bm25_search(
        query,
        top_k=k * 2,
        settings=current_settings,
    )

    bm25_weight = current_settings.hybrid_search_bm25_weight
    merged = reciprocal_rank_fusion(
        vector_results,
        bm25_results,
        vector_weight=1.0 - bm25_weight,
        bm25_weight=bm25_weight,
    )

    return merged[:k]
