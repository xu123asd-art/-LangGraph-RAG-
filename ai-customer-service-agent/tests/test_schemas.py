import unittest
from pydantic import ValidationError


class ChatSchemasTest(unittest.TestCase):
    def test_chat_request_requires_non_empty_question(self):
        from app.schemas import ChatRequest

        request = ChatRequest(question="我的订单付款后没有显示")

        self.assertEqual(request.question, "我的订单付款后没有显示")

    def test_chat_request_rejects_empty_question(self):
        from app.schemas import ChatRequest

        with self.assertRaises(ValidationError):
            ChatRequest(question="   ")

    def test_chat_request_accepts_optional_session_id(self):
        from app.schemas import ChatRequest

        request = ChatRequest(question="hello", session_id="session-001")

        self.assertEqual(request.session_id, "session-001")

    def test_chat_request_turns_blank_session_id_into_none(self):
        from app.schemas import ChatRequest

        request = ChatRequest(question="hello", session_id="   ")

        self.assertIsNone(request.session_id)

    def test_chat_response_contains_rag_and_agent_fields(self):
        from app.schemas import ChatResponse, RetrievedDocument

        response = ChatResponse(
            answer="请先刷新页面并确认支付是否成功。",
            category="订单问题",
            need_human=True,
            missing_fields=["订单号", "支付截图"],
            references=[
                RetrievedDocument(
                    content="订单付款后未显示时，需要确认支付状态。",
                    source="knowledge_base.txt",
                    score=0.92,
                )
            ],
            llm_used=False,
        )

        self.assertEqual(response.category, "订单问题")
        self.assertTrue(response.need_human)
        self.assertEqual(response.missing_fields, ["订单号", "支付截图"])
        self.assertEqual(response.references[0].source, "knowledge_base.txt")
        self.assertFalse(response.llm_used)

    def test_chat_response_can_include_session_id(self):
        from app.schemas import ChatResponse

        response = ChatResponse(
            session_id="session-001",
            answer="hello",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        self.assertEqual(response.session_id, "session-001")

    def test_chat_history_response_contains_records(self):
        from app.schemas import ChatHistoryRecordResponse, ChatHistoryResponse

        record = ChatHistoryRecordResponse(
            id=1,
            session_id="session-001",
            question="hello",
            answer="world",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=True,
            created_at="2026-06-19T00:00:00+00:00",
        )
        response = ChatHistoryResponse(
            session_id="session-001",
            records=[record],
        )

        self.assertEqual(response.session_id, "session-001")
        self.assertEqual(response.records[0].question, "hello")


if __name__ == "__main__":
    unittest.main()
