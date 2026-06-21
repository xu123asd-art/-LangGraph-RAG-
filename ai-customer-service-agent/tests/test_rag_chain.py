import unittest
from unittest.mock import patch

from app.config import Settings
from app.schemas import RetrievedDocument


class RagChainTest(unittest.TestCase):
    def test_default_retriever_receives_settings_without_timeout_mismatch(self):
        from app.rag_chain import answer_question

        settings = Settings(
            openai_api_key="",
            faq_cache_enabled=False,
            hybrid_search_enabled=False,
            reranking_enabled=False,
            _env_file=None,
        )
        captured = {}

        def settings_aware_retriever(question: str, settings=None):
            captured["question"] = question
            captured["settings"] = settings
            return []

        with patch(
            "app.rag_chain.retrieve_references",
            new=settings_aware_retriever,
        ):
            response = answer_question("你好", settings=settings)

        self.assertEqual(response.category, "通用问题")
        self.assertIs(captured["settings"], settings)

    def test_llm_wrapper_forwards_timeout(self):
        from app.rag_chain import call_llm

        settings = Settings(openai_api_key="sk-test", _env_file=None)

        with patch(
            "app.rag_chain.call_external_llm",
            return_value="回答",
        ) as external_llm:
            result = call_llm("prompt", settings=settings, timeout=2.5)

        self.assertEqual(result, "回答")
        external_llm.assert_called_once_with("prompt", settings, timeout=2.5)

    def test_uses_fallback_when_llm_is_disabled(self):
        from app.rag_chain import answer_question

        references = [
            RetrievedDocument(
                content="付款后订单未显示时，建议先刷新页面并确认支付是否成功。",
                source="knowledge_base.txt",
                score=0.91,
            )
        ]

        response = answer_question(
            question="我付款后订单没有显示",
            retriever=lambda question: references,
            settings=Settings(
                openai_api_key="",
                faq_cache_enabled=False,
                _env_file=None,
            ),
        )

        self.assertEqual(response.category, "订单问题")
        self.assertFalse(response.llm_used)
        self.assertFalse(response.need_human)
        self.assertIn("刷新页面", response.answer)
        self.assertEqual(response.references, references)

    def test_uses_llm_when_api_key_exists(self):
        from app.rag_chain import answer_question

        captured = {}

        def fake_llm(prompt: str) -> str:
            captured["prompt"] = prompt
            return "这是大模型生成的客服回答。"

        response = answer_question(
            question="我想申请退款",
            retriever=lambda question: [
                RetrievedDocument(
                    content="申请退款时需要提供订单号和退款原因。",
                    source="knowledge_base.txt",
                    score=0.95,
                )
            ],
            llm_generator=fake_llm,
            settings=Settings(openai_api_key="sk-test", _env_file=None),
        )

        self.assertTrue(response.llm_used)
        self.assertEqual(response.answer, "这是大模型生成的客服回答。")
        self.assertEqual(response.category, "退款问题")
        self.assertIn("退款问题", captured["prompt"])
        self.assertIn("订单号", captured["prompt"])

    def test_falls_back_when_llm_call_fails(self):
        from app.rag_chain import answer_question

        def broken_llm(prompt: str) -> str:
            raise RuntimeError("LLM service unavailable")

        response = answer_question(
            question="账号登录不了",
            retriever=lambda question: [],
            llm_generator=broken_llm,
            settings=Settings(openai_api_key="sk-test", _env_file=None),
        )

        self.assertFalse(response.llm_used)
        self.assertEqual(response.category, "账号问题")
        self.assertIn("账号问题", response.answer)


if __name__ == "__main__":
    unittest.main()
