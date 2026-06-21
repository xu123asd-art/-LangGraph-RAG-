import tempfile
import time
import unittest
from pathlib import Path

from langchain_core.embeddings import Embeddings


class FakeEmbeddings(Embeddings):
    """测试用 embedding，避免下载真实模型。"""

    def _embed(self, text: str) -> list[float]:
        return [
            1.0 if "订单" in text or "付款" in text else 0.0,
            1.0 if "退款" in text or "退钱" in text else 0.0,
            1.0 if "账号" in text or "登录" in text else 0.0,
            1.0 if "播放" in text or "黑屏" in text or "技术" in text else 0.0,
        ]

    def embed_documents(self, texts: list[str]) -> list[list[float]]:
        return [self._embed(text) for text in texts]

    def embed_query(self, text: str) -> list[float]:
        return self._embed(text)


class VectorStoreTest(unittest.TestCase):
    def test_search_timeout_returns_without_waiting_for_worker(self):
        from app.vector_store import search_knowledge

        class SlowStore:
            def similarity_search_with_score(self, query: str, k: int):
                time.sleep(0.5)
                return []

        started_at = time.perf_counter()
        with self.assertRaises(TimeoutError):
            search_knowledge(
                "测试",
                vector_store=SlowStore(),
                top_k=1,
                timeout=0.05,
            )
        elapsed = time.perf_counter() - started_at

        self.assertLess(elapsed, 0.25)

    def test_split_knowledge_base_creates_documents(self):
        from app.vector_store import split_knowledge_base

        text = "\n付款后订单没有显示。\n\n\n申请退款需要订单号。"

        documents = split_knowledge_base(
            text=text,
            source="knowledge_base.txt",
            chunk_size=80,
            chunk_overlap=0,
        )

        self.assertGreaterEqual(len(documents), 1)
        self.assertEqual(documents[0].metadata["source"], "knowledge_base.txt")
        self.assertIn("chunk_index", documents[0].metadata)

    def test_build_and_search_vector_store(self):
        from app.vector_store import build_vector_store, search_knowledge

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            knowledge_path = temp_path / "knowledge_base.txt"
            vector_path = temp_path / "faiss_index"

            knowledge_path.write_text(
                "\n\n".join(
                    [
                        "付款后订单没有显示，建议先刷新页面并确认支付是否成功。",
                        "申请退款需要提供订单号和退款原因。",
                        "无法登录账号时，可以尝试找回密码。",
                    ]
                ),
                encoding="utf-8",
            )

            vector_store = build_vector_store(
                knowledge_base_path=knowledge_path,
                vector_store_path=vector_path,
                embeddings=FakeEmbeddings(),
            )

            results = search_knowledge(
                query="我付款后订单看不到",
                vector_store=vector_store,
                top_k=1,
            )

            self.assertEqual(len(results), 1)
            self.assertIn("订单", results[0].content)
            self.assertTrue((vector_path / "index.faiss").exists())

    def test_load_vector_store_from_disk(self):
        from app.vector_store import build_vector_store, load_vector_store, search_knowledge

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            knowledge_path = temp_path / "knowledge_base.txt"
            vector_path = temp_path / "faiss_index"

            knowledge_path.write_text(
                "视频播放不了或黑屏时，建议刷新页面、检查网络并清理缓存。",
                encoding="utf-8",
            )

            build_vector_store(
                knowledge_base_path=knowledge_path,
                vector_store_path=vector_path,
                embeddings=FakeEmbeddings(),
            )
            loaded_store = load_vector_store(
                vector_store_path=vector_path,
                embeddings=FakeEmbeddings(),
            )

            results = search_knowledge(
                query="视频一直黑屏",
                vector_store=loaded_store,
                top_k=1,
            )

            self.assertEqual(len(results), 1)
            self.assertIn("黑屏", results[0].content)

    def test_build_index_command_creates_vector_store(self):
        from app.vector_store import build_index_command

        with tempfile.TemporaryDirectory() as temp_dir:
            temp_path = Path(temp_dir)
            knowledge_path = temp_path / "knowledge_base.txt"
            vector_path = temp_path / "faiss_index"

            knowledge_path.write_text(
                "付款后订单没有显示，建议先刷新页面并确认支付是否成功。",
                encoding="utf-8",
            )

            result = build_index_command(
                knowledge_base_path=knowledge_path,
                vector_store_path=vector_path,
                embeddings=FakeEmbeddings(),
            )

            self.assertIn("FAISS 索引构建完成", result)
            self.assertTrue((vector_path / "index.faiss").exists())


if __name__ == "__main__":
    unittest.main()
