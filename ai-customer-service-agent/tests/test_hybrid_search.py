"""Tests for hybrid search (BM25 + FAISS + RRF)."""

import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from langchain_core.embeddings import Embeddings


class FakeEmbeddings(Embeddings):
    def _embed(self, text: str) -> list[float]:
        return [
            1.0 if "订单" in text or "付款" in text else 0.0,
            1.0 if "退款" in text else 0.0,
            1.0 if "账号" in text or "登录" in text else 0.0,
            1.0 if "播放" in text or "黑屏" in text or "技术" in text else 0.0,
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class HybridSearchTest(unittest.TestCase):
    def setUp(self):
        # Create a temporary knowledge base for building FAISS + BM25 indices
        self._temp_dir = tempfile.TemporaryDirectory()
        self._temp_path = Path(self._temp_dir.name)

        from app.config import get_settings
        import app.vector_store as vs

        # Override paths for testing
        self._orig_kb_path = get_settings().knowledge_base_path
        self._orig_vs_path = get_settings().vector_store_path

    def tearDown(self):
        self._temp_dir.cleanup()

    def test_reciprocal_rank_fusion_merges_results(self):
        from app.hybrid_search import reciprocal_rank_fusion
        from app.schemas import RetrievedDocument

        vector = [
            RetrievedDocument(
                content="付款后订单未显示，建议先刷新页面。",
                source="kb.txt",
                score=0.9,
            ),
            RetrievedDocument(
                content="申请退款需要订单号。",
                source="kb.txt",
                score=0.7,
            ),
        ]

        bm25 = [
            ("申请退款需要订单号和退款原因。", 2.5),
            ("付款后订单没有显示怎么办", 1.8),
        ]

        merged = reciprocal_rank_fusion(vector, bm25)

        self.assertGreater(len(merged), 0)
        # The refund result should rank high (appears in both lists)
        self.assertTrue(
            any("退款" in doc.content for doc in merged)
        )

    def test_reciprocal_rank_fusion_handles_empty_inputs(self):
        from app.hybrid_search import reciprocal_rank_fusion
        from app.schemas import RetrievedDocument

        # Both empty
        result = reciprocal_rank_fusion([], [])
        self.assertEqual(result, [])

        # Only vector
        doc = RetrievedDocument(content="测试内容", source="kb.txt", score=0.5)
        result = reciprocal_rank_fusion([doc], [])
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].content, "测试内容")

    def test_reciprocal_rank_fusion_honors_configured_weights(self):
        from app.hybrid_search import reciprocal_rank_fusion
        from app.schemas import RetrievedDocument

        vector = [
            RetrievedDocument(content="向量优先", source="kb.txt", score=0.9),
            RetrievedDocument(content="关键词优先", source="kb.txt", score=0.8),
        ]
        bm25 = [("关键词优先", 2.0), ("向量优先", 1.0)]

        vector_only = reciprocal_rank_fusion(
            vector,
            bm25,
            vector_weight=1.0,
            bm25_weight=0.0,
        )
        bm25_only = reciprocal_rank_fusion(
            vector,
            bm25,
            vector_weight=0.0,
            bm25_weight=1.0,
        )

        self.assertEqual(vector_only[0].content, "向量优先")
        self.assertEqual(bm25_only[0].content, "关键词优先")

    def test_hybrid_search_passes_settings_to_vector_search(self):
        from app.config import Settings
        from app.hybrid_search import hybrid_search

        settings = Settings(hybrid_search_bm25_weight=0.4, _env_file=None)

        with patch(
            "app.vector_store.search_knowledge",
            return_value=[],
        ) as vector_search, patch(
            "app.hybrid_search._bm25_search",
            return_value=[],
        ):
            hybrid_search("测试", top_k=2, settings=settings)

        self.assertIs(vector_search.call_args.kwargs["settings"], settings)


if __name__ == "__main__":
    unittest.main()
