"""Tests for the graph-based agent workflow."""

import unittest
from unittest.mock import patch

from app.config import Settings


class GraphAgentTest(unittest.TestCase):
    def setUp(self):
        self.settings = Settings(
            openai_api_key="",
            graph_agent_enabled=True,
            llm_agent_enabled=False,
            agent_max_iterations=3,
            _env_file=None,
        )
        self.retrieval_patcher = patch(
            "app.rag_chain.retrieve_references",
            return_value=[],
        )
        self.retrieval_patcher.start()

    def tearDown(self):
        self.retrieval_patcher.stop()

    def test_run_agent_uses_injected_settings_only(self):
        from app.graph_agent import run_agent

        with patch(
            "app.graph_agent.get_settings",
            side_effect=AssertionError("global settings must not be read"),
        ):
            result = run_agent("你好", settings=self.settings)

        self.assertIsNotNone(result)
        self.assertFalse(result.llm_used)

    def test_should_loop_only_for_empty_answer_with_budget(self):
        from app.graph_agent import _should_loop

        state = {
            "answer": "",
            "iteration_count": 1,
            "max_iterations": 2,
            "error": "",
        }

        self.assertEqual(_should_loop(state), "retrieve")
        self.assertEqual(
            _should_loop({**state, "answer": "已生成回答"}),
            "end",
        )
        self.assertEqual(
            _should_loop({**state, "iteration_count": 2}),
            "end",
        )

    def test_llm_decision_receives_injected_settings(self):
        from app.graph_agent import _llm_decide

        settings = Settings(
            openai_api_key="sk-test",
            llm_agent_enabled=True,
            _env_file=None,
        )
        state = {
            "question": "我要退款",
            "category": "退款问题",
            "settings": settings,
        }

        with patch(
            "app.llm_client.call_llm",
            return_value='{"need_human": true, "missing_fields": ["订单号"]}',
        ) as llm:
            decision = _llm_decide(state)

        self.assertTrue(decision["need_human"])
        self.assertIs(llm.call_args.kwargs["settings"], settings)

    def test_run_agent_returns_chat_response_fallback_mode(self):
        """Graph agent should work even without LLM (rule-based agent path)."""
        from app.graph_agent import run_agent

        result = run_agent(
            question="我付款后订单没有显示",
            session_id="test-session",
            history_text="",
            settings=self.settings,
        )

        self.assertIsNotNone(result)
        self.assertEqual(result.category, "订单问题")
        self.assertIn("订单号", result.missing_fields)
        self.assertFalse(result.llm_used)
        self.assertIsInstance(result.answer, str)
        self.assertGreater(len(result.answer), 0)

    def test_run_agent_handles_all_categories(self):
        from app.graph_agent import run_agent

        cases = [
            ("我的订单付款后没有显示", "订单问题"),
            ("我想申请退款", "退款问题"),
            ("账号登录不了", "账号问题"),
            ("你好啊", "通用问题"),
        ]

        for question, expected_category in cases:
            result = run_agent(
                question=question,
                session_id="s1",
                settings=self.settings,
            )

            self.assertIsNotNone(result, f"Failed for: {question}")
            self.assertEqual(
                result.category,
                expected_category,
                f"Expected '{expected_category}' for: {question}",
            )

    def test_build_agent_graph_returns_compiled_graph(self):
        from app.graph_agent import build_agent_graph

        graph = build_agent_graph()

        self.assertIsNotNone(graph)

        # Compile and verify
        app = graph.compile()
        self.assertIsNotNone(app)

    def test_graph_disabled_uses_linear_pipeline(self):
        """When graph_agent_enabled=False, answer_question uses linear path."""
        from app.rag_chain import answer_question

        settings = Settings(
            openai_api_key="",
            graph_agent_enabled=False,
            _env_file=None,
        )

        response = answer_question(
            question="我付款后订单没有显示",
            settings=settings,
            use_graph_agent=False,
        )

        self.assertFalse(response.llm_used)
        self.assertEqual(response.category, "订单问题")


if __name__ == "__main__":
    unittest.main()
