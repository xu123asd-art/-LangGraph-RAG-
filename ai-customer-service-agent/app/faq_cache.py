"""In-memory LRU FAQ cache.

Stores exact/near-exact question→answer mappings to avoid redundant
LLM calls and vector searches for repeated questions.
"""

import logging
import threading
from collections import OrderedDict
from typing import Any

from app.config import Settings, get_settings
from app.schemas import ChatResponse

logger = logging.getLogger(__name__)


class FAQCache:
    """Thread-safe LRU cache keyed by normalized question string."""

    def __init__(self, max_size: int = 1000):
        self._max_size = max(max_size, 1)
        self._store: OrderedDict[str, dict[str, Any]] = OrderedDict()
        self._lock = threading.RLock()

    def _normalize(self, question: str) -> str:
        """Normalize a question for cache lookup.

        Strips whitespace, lowercases, truncates to 200 chars.
        """
        return question.strip().lower()[:200]

    def get(self, question: str) -> dict[str, Any] | None:
        """Return the cached response dict, or ``None`` on miss.

        Moves the entry to the end (most recently used) on hit.
        """
        key = self._normalize(question)
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
                logger.debug("FAQ cache hit for: %s", question[:60])
                return self._store[key]
            return None

    def put(self, question: str, response: ChatResponse) -> None:
        """Store a response in the cache.

        If the cache is full, evicts the least recently used entry.
        """
        key = self._normalize(question)
        with self._lock:
            if key in self._store:
                self._store.move_to_end(key)
            else:
                if len(self._store) >= self._max_size:
                    evicted = self._store.popitem(last=False)
                    logger.debug("FAQ cache evicted key: %s", evicted[0][:40])
            self._store[key] = response.model_dump()
        logger.debug("FAQ cache stored: %s", question[:60])

    def clear(self) -> None:
        """Remove all cached entries."""
        with self._lock:
            self._store.clear()

    def __len__(self) -> int:
        with self._lock:
            return len(self._store)


# Module-level singleton — rebuilt when settings change.
_faq_cache: FAQCache | None = None
_faq_cache_max_size: int | None = None


def get_faq_cache(settings: Settings | None = None) -> FAQCache:
    """Return the module-level FAQ cache singleton."""
    global _faq_cache, _faq_cache_max_size

    cfg = settings or get_settings()
    if _faq_cache is None or _faq_cache_max_size != cfg.faq_cache_max_size:
        _faq_cache = FAQCache(max_size=cfg.faq_cache_max_size)
        _faq_cache_max_size = cfg.faq_cache_max_size

    return _faq_cache


def cached_answer_or_none(
    question: str,
    settings: Settings | None = None,
) -> ChatResponse | None:
    """Check the FAQ cache for a matching answer.

    Returns a ``ChatResponse`` on hit, ``None`` on miss or when caching
    is disabled.
    """
    cfg = settings or get_settings()

    if not cfg.faq_cache_enabled:
        return None

    cache = get_faq_cache(cfg)
    data = cache.get(question)
    if data is None:
        return None

    try:
        return ChatResponse(**data)
    except Exception:
        # Cached data shape changed – evict and return miss
        return None


def cache_answer(
    question: str,
    response: ChatResponse,
    settings: Settings | None = None,
) -> None:
    """Store a response in the FAQ cache.

    No-op when caching is disabled.
    """
    cfg = settings or get_settings()

    if not cfg.faq_cache_enabled:
        return

    cache = get_faq_cache(cfg)
    cache.put(question, response)
