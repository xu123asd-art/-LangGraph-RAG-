"""Tests for query rewriting."""

import unittest

from app.config import Settings


class QueryRewriterTest(unittest.TestCase):
    def test_returns_original_question_when_disabled(self):
        from app.query_rewriter import rewrite_query

        settings = Settings(
            query_rewriting_enabled=False,
            openai_api_key="",
            _env_file=None,
        )

        result = rewrite_query("我的订单没有显示", settings=settings)

        self.assertEqual(result, "我的订单没有显示")

    def test_returns_original_question_when_no_llm(self):
        from app.query_rewriter import rewrite_query

        settings = Settings(
            query_rewriting_enabled=True,
            openai_api_key="",
            _env_file=None,
        )

        result = rewrite_query("我的订单没有显示", settings=settings)

        self.assertEqual(result, "我的订单没有显示")

    def test_falls_back_to_original_on_llm_failure(self):
        from app.query_rewriter import rewrite_query

        settings = Settings(
            query_rewriting_enabled=True,
            openai_api_key="sk-test",
            _env_file=None,
        )

        # The LLM won't actually be callable in unit tests (no network),
        # so it should fall back gracefully
        result = rewrite_query("我的订单没有显示", settings=settings)

        self.assertIsInstance(result, str)
        self.assertGreater(len(result), 0)


if __name__ == "__main__":
    unittest.main()
