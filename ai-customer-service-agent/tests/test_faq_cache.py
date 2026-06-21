"""Tests for FAQ cache."""

import unittest

from app.config import Settings
from app.faq_cache import FAQCache, cached_answer_or_none, cache_answer
from app.schemas import ChatResponse


class FAQCacheTest(unittest.TestCase):
    def test_get_returns_none_on_miss(self):
        cache = FAQCache(max_size=10)

        result = cache.get("从未问过的问题")

        self.assertIsNone(result)

    def test_put_and_get_returns_cached_data(self):
        cache = FAQCache(max_size=10)
        response = ChatResponse(
            answer="这是缓存答案",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        cache.put("测试问题", response)
        data = cache.get("测试问题")

        self.assertIsNotNone(data)
        self.assertEqual(data["answer"], "这是缓存答案")

    def test_normalization_matches_whitespace_and_case_variations(self):
        cache = FAQCache(max_size=10)
        response = ChatResponse(
            answer="答案",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        cache.put("  我的问题  ", response)
        data = cache.get("我的问题")

        self.assertIsNotNone(data)

    def test_evicts_oldest_when_full(self):
        cache = FAQCache(max_size=2)
        response = ChatResponse(
            answer="答案",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        cache.put("问题1", response)
        cache.put("问题2", response)
        cache.put("问题3", response)  # should evict "问题1"

        self.assertEqual(len(cache), 2)
        self.assertIsNone(cache.get("问题1"))
        self.assertIsNotNone(cache.get("问题2"))
        self.assertIsNotNone(cache.get("问题3"))

    def test_module_level_integration(self):
        settings = Settings(
            faq_cache_enabled=True,
            faq_cache_max_size=100,
            _env_file=None,
        )
        response = ChatResponse(
            answer="缓存答案",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        cache_answer("测试问题", response, settings=settings)
        cached = cached_answer_or_none("测试问题", settings=settings)

        self.assertIsNotNone(cached)
        self.assertEqual(cached.answer, "缓存答案")

    def test_cache_disabled_returns_none_and_no_op(self):
        settings = Settings(
            faq_cache_enabled=False,
            _env_file=None,
        )

        result = cached_answer_or_none("任意问题", settings=settings)

        self.assertIsNone(result)

        # Should not raise
        response = ChatResponse(
            answer="答案",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )
        cache_answer("问题", response, settings=settings)

    def test_cache_has_lock_for_concurrent_access(self):
        cache = FAQCache(max_size=10)

        self.assertTrue(hasattr(cache, "_lock"))

    def test_module_cache_rebuilds_when_capacity_changes(self):
        import app.faq_cache as cache_module

        cache_module._faq_cache = None
        small = cache_module.get_faq_cache(
            Settings(faq_cache_max_size=1, _env_file=None)
        )
        large = cache_module.get_faq_cache(
            Settings(faq_cache_max_size=5, _env_file=None)
        )

        self.assertIsNot(small, large)


if __name__ == "__main__":
    unittest.main()
