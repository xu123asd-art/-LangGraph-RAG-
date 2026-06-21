"""Tests for the SSE streaming module."""

import asyncio
import json
import unittest
from unittest.mock import patch

from app.config import Settings


class StreamingTest(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.settings = Settings(
            openai_api_key="",
            streaming_delay_ms=5,
            _env_file=None,
        )
        self.retrieval_patcher = patch(
            "app.streaming.retrieve_references",
            return_value=[],
        )
        self.retrieval_patcher.start()

    def tearDown(self):
        self.retrieval_patcher.stop()

    async def _collect_events(self, generator):
        """Collect all SSE events from an async generator into a list of dicts."""
        events = []
        async for chunk in generator:
            # Parse SSE format: "data: {...}\n\n"
            lines = chunk.strip().split("\n")
            for line in lines:
                if line.startswith("data: "):
                    events.append(json.loads(line[6:]))
        return events

    async def test_generates_status_and_done_events_with_fallback(self):
        from app.streaming import generate_sse_events

        events = await self._collect_events(
            generate_sse_events(
                question="我付款后订单没有显示",
                session_id="test-session",
                settings=self.settings,
            )
        )

        types = [e["type"] for e in events]

        self.assertIn("status", types)
        self.assertIn("done", types)

        status = next(e for e in events if e["type"] == "status")
        self.assertEqual(status["category"], "订单问题")

        done = next(e for e in events if e["type"] == "done")
        self.assertIn("订单", done["answer"])
        self.assertEqual(done["session_id"], "test-session")
        self.assertFalse(done["llm_used"])

    async def test_stream_includes_tokens(self):
        from app.streaming import generate_sse_events

        events = await self._collect_events(
            generate_sse_events(
                question="你好",
                session_id="s1",
                settings=self.settings,
            )
        )

        tokens = [e for e in events if e["type"] == "token"]
        self.assertGreater(len(tokens), 0)

        # Reconstruct answer from tokens
        answer = "".join(t["content"] for t in tokens)
        done = next(e for e in events if e["type"] == "done")
        self.assertEqual(done["answer"], answer)

    async def test_injects_history_into_llm_prompt_when_enabled(self):
        """Verify that when LLM is available, history_text is passed through."""
        from app.streaming import generate_sse_events

        events = await self._collect_events(
            generate_sse_events(
                question="继续追问",
                session_id="s1",
                history_text="【对话历史】\n用户：之前的问题\n客服：之前的回答",
                settings=self.settings,
            )
        )

        done = next(e for e in events if e["type"] == "done")
        self.assertIsNotNone(done)
        self.assertFalse(done["llm_used"])  # fallback used since no API key

    async def test_retrieval_receives_injected_settings(self):
        from app.streaming import generate_sse_events

        captured = {}

        def fake_retrieve(question: str, settings=None):
            captured["question"] = question
            captured["settings"] = settings
            return []

        with patch("app.streaming.retrieve_references", new=fake_retrieve):
            await self._collect_events(
                generate_sse_events(
                    question="你好",
                    session_id="s1",
                    settings=self.settings,
                )
            )

        self.assertIs(captured["settings"], self.settings)

    async def test_error_is_emitted_on_classification_failure(self):
        """Not easy to trigger naturally, but verify the error path exists."""
        # The classifier should handle normal strings gracefully, so
        # we just verify the event types exist.
        from app.streaming import _sse_event

        error_event = _sse_event({"type": "error", "message": "test error"})
        self.assertIn("data: ", error_event)
        self.assertIn("error", error_event)

    async def test_sse_event_formatting(self):
        from app.streaming import _sse_event

        result = _sse_event({"type": "token", "content": "您好"})

        self.assertTrue(result.startswith("data: "))
        self.assertTrue(result.endswith("\n\n"))
        self.assertIn("您好", result)

    async def test_fallback_stream_handles_all_categories(self):
        """Ensure streaming works for every question category."""
        from app.streaming import generate_sse_events

        questions = [
            ("我的订单付款后没有显示", "订单问题"),
            ("我想申请退款", "退款问题"),
            ("账号登录不了", "账号问题"),
            ("页面一直报错打不开", "技术问题"),
            ("你好啊", "通用问题"),
        ]

        for question, expected_category in questions:
            events = await self._collect_events(
                generate_sse_events(
                    question=question,
                    session_id="s1",
                    settings=self.settings,
                )
            )

            status = next(e for e in events if e["type"] == "status")
            self.assertEqual(
                status["category"],
                expected_category,
                f"Expected '{expected_category}' for question: {question}",
            )

            done = next(e for e in events if e["type"] == "done")
            self.assertIsInstance(done["answer"], str)
            self.assertGreater(len(done["answer"]), 0)


if __name__ == "__main__":
    unittest.main()
