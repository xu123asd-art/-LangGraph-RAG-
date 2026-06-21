"""Tests for cross-encoder re-ranking."""

import unittest
from unittest.mock import patch

from app.config import Settings
from app.schemas import RetrievedDocument


class RerankerTest(unittest.TestCase):
    def test_reranking_disabled_returns_documents_unchanged(self):
        from app.reranker import rerank_documents

        settings = Settings(
            reranking_enabled=False,
            _env_file=None,
        )

        docs = [
            RetrievedDocument(content="知识片段 A", source="kb.txt", score=0.9),
            RetrievedDocument(content="知识片段 B", source="kb.txt", score=0.7),
        ]

        result = rerank_documents("测试查询", docs, settings=settings)

        self.assertEqual(len(result), 2)
        self.assertEqual(result[0].content, "知识片段 A")

    def test_returns_empty_list_for_empty_input(self):
        from app.reranker import rerank_documents

        settings = Settings(
            reranking_enabled=True,
            _env_file=None,
        )

        result = rerank_documents("查询", [], settings=settings)

        self.assertEqual(result, [])

    def test_handles_fewer_docs_than_top_k(self):
        """When we have fewer documents than top_k, all should be returned."""
        from app.reranker import rerank_documents

        settings = Settings(
            reranking_enabled=True,
            reranker_top_k=5,
            _env_file=None,
        )

        docs = [
            RetrievedDocument(content="片段 1", source="kb.txt", score=0.9),
        ]

        class FakeReranker:
            def predict(self, pairs):
                return [0.75 for _ in pairs]

        with patch(
            "app.reranker._get_reranker",
            return_value=FakeReranker(),
        ):
            result = rerank_documents("查询", docs, top_k=5, settings=settings)

        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].score, 0.75)


if __name__ == "__main__":
    unittest.main()
