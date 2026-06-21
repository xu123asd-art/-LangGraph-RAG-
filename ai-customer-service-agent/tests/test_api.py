import unittest
from unittest.mock import patch

from fastapi.testclient import TestClient

from app.config import Settings
from app.database import get_db
from app.main import app
from app.schemas import ChatResponse, RetrievedDocument


class ApiTest(unittest.TestCase):
    def setUp(self):
        self.client = TestClient(app)
        self.history_patcher = patch(
            "app.main.build_history_context",
            return_value="",
        )
        self.history_patcher.start()

    def tearDown(self):
        self.history_patcher.stop()
        app.dependency_overrides.clear()

    def override_db(self):
        class FakeDb:
            pass

        yield FakeDb()

    def test_health_check(self):
        response = self.client.get("/health")

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json()["status"], "ok")

    def test_chat_returns_ai_response(self):
        fake_response = ChatResponse(
            answer="请先刷新页面并确认支付是否成功。",
            category="订单问题",
            need_human=True,
            missing_fields=["订单号"],
            references=[
                RetrievedDocument(
                    content="付款后订单未显示时，建议先刷新页面。",
                    source="knowledge_base.txt",
                    score=0.9,
                )
            ],
            llm_used=False,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.save_chat_record"
        ):
            response = self.client.post(
                "/chat",
                json={"question": "我付款后订单没有显示"},
            )

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["category"], "订单问题")
        self.assertTrue(data["need_human"])
        self.assertEqual(data["missing_fields"], ["订单号"])
        self.assertFalse(data["llm_used"])
        self.assertIn("刷新页面", data["answer"])

    def test_chat_generates_session_id_and_saves_record(self):
        fake_response = ChatResponse(
            answer="请先刷新页面。",
            category="订单问题",
            need_human=False,
            missing_fields=["订单号"],
            references=[],
            llm_used=True,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.create_session_id", return_value="generated-session"
        ), patch("app.main.save_chat_record") as save_mock:
            response = self.client.post(
                "/chat",
                json={"question": "我的订单付款后没有显示"},
            )

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["session_id"], "generated-session")
        save_mock.assert_called_once()
        self.assertEqual(save_mock.call_args.kwargs["session_id"], "generated-session")

    def test_chat_uses_existing_session_id_when_provided(self):
        fake_response = ChatResponse(
            answer="请补充订单号。",
            category="订单问题",
            need_human=False,
            missing_fields=["订单号"],
            references=[],
            llm_used=True,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.save_chat_record"
        ) as save_mock:
            response = self.client.post(
                "/chat",
                json={
                    "session_id": "existing-session",
                    "question": "我的订单付款后没有显示",
                },
            )

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["session_id"], "existing-session")
        save_mock.assert_called_once()
        self.assertEqual(save_mock.call_args.kwargs["session_id"], "existing-session")

    def test_chat_enables_graph_agent_from_settings(self):
        settings = Settings(
            openai_api_key="",
            graph_agent_enabled=True,
            database_url="sqlite+pysqlite:///:memory:",
            _env_file=None,
        )
        fake_response = ChatResponse(
            answer="图工作流回答",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )
        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.get_settings", return_value=settings), patch(
            "app.main.answer_question",
            return_value=fake_response,
        ) as answer_mock, patch(
            "app.main.build_history_context",
            return_value="",
        ), patch("app.main.save_chat_record"):
            response = self.client.post("/chat", json={"question": "你好"})

        self.assertEqual(response.status_code, 200)
        self.assertTrue(answer_mock.call_args.kwargs["use_graph_agent"])

    def test_chat_returns_response_when_history_save_fails(self):
        fake_response = ChatResponse(
            answer="请先刷新页面。",
            category="订单问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=True,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.create_session_id", return_value="generated-session"
        ), patch(
            "app.main.save_chat_record",
            side_effect=RuntimeError("database offline"),
        ), self.assertLogs("app.main", level="ERROR") as logs:
            response = self.client.post(
                "/chat",
                json={"question": "我的订单付款后没有显示"},
            )

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["session_id"], "generated-session")
        self.assertEqual(data["answer"], "请先刷新页面。")
        self.assertTrue(
            any("Failed to save chat record" in message for message in logs.output)
        )

    def test_chat_logs_latency_when_request_succeeds(self):
        fake_response = ChatResponse(
            answer="请先刷新页面。",
            category="订单问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=True,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.create_session_id", return_value="generated-session"
        ), patch("app.main.save_chat_record"), patch(
            "app.main.perf_counter",
            side_effect=[10.0, 10.256],
        ), self.assertLogs("app.main", level="INFO") as logs:
            response = self.client.post(
                "/chat",
                json={"question": "我的订单付款后没有显示"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertTrue(
            any(
                "Chat request completed" in message
                and "session_id=generated-session" in message
                and "latency_ms=256" in message
                for message in logs.output
            )
        )

    def test_chat_logs_request_id_when_header_is_provided(self):
        fake_response = ChatResponse(
            answer="请先刷新页面。",
            category="订单问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=True,
        )

        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.answer_question", return_value=fake_response), patch(
            "app.main.create_session_id", return_value="generated-session"
        ), patch("app.main.save_chat_record"), patch(
            "app.main.perf_counter",
            side_effect=[10.0, 10.1],
        ), self.assertLogs("app.main", level="INFO") as logs:
            response = self.client.post(
                "/chat",
                json={"question": "我的订单付款后没有显示"},
                headers={"X-Request-ID": "test-request-id"},
            )

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.headers["X-Request-ID"], "test-request-id")
        self.assertTrue(
            any(
                "Chat request completed" in message
                and "request_id=test-request-id" in message
                for message in logs.output
            )
        )

    def test_chat_rejects_blank_question(self):
        response = self.client.post(
            "/chat",
            json={"question": "   "},
        )

        self.assertEqual(response.status_code, 422)

    def test_history_returns_records_for_session(self):
        app.dependency_overrides[get_db] = self.override_db

        record_data = {
            "id": 1,
            "session_id": "session-001",
            "question": "hello",
            "answer": "world",
            "category": "通用问题",
            "need_human": False,
            "missing_fields": [],
            "references": [],
            "llm_used": True,
            "created_at": "2026-06-19T00:00:00+00:00",
        }

        with patch("app.main.list_chat_records", return_value=["record-object"]), patch(
            "app.main.record_to_dict", return_value=record_data
        ):
            response = self.client.get("/history/session-001")

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertEqual(data["session_id"], "session-001")
        self.assertEqual(len(data["records"]), 1)
        self.assertEqual(data["records"][0]["question"], "hello")

    def test_history_passes_limit_and_offset_to_query(self):
        app.dependency_overrides[get_db] = self.override_db

        with patch("app.main.list_chat_records", return_value=[]) as list_mock:
            response = self.client.get("/history/session-001?limit=5&offset=10")

        self.assertEqual(response.status_code, 200)
        list_mock.assert_called_once()
        self.assertEqual(list_mock.call_args.kwargs["session_id"], "session-001")
        self.assertEqual(list_mock.call_args.kwargs["limit"], 5)
        self.assertEqual(list_mock.call_args.kwargs["offset"], 10)

    def test_streaming_chat_persists_done_response(self):
        async def fake_sse_events(**kwargs):
            yield 'data: {"type": "status", "category": "通用问题", "need_human": false}\n\n'
            yield (
                'data: {"type": "done", "answer": "您好", '
                '"category": "通用问题", "need_human": false, '
                '"missing_fields": [], "references": [], '
                '"llm_used": false, "session_id": "stream-session"}\n\n'
            )

        app.dependency_overrides[get_db] = self.override_db

        with patch(
            "app.main.generate_sse_events",
            new=fake_sse_events,
        ), patch(
            "app.main.create_session_id",
            return_value="stream-session",
        ), patch(
            "app.main.build_history_context",
            return_value="",
        ), patch("app.main.save_chat_record") as save_mock:
            response = self.client.post(
                "/chat/stream",
                json={"question": "你好"},
            )

        self.assertEqual(response.status_code, 200)
        save_mock.assert_called_once()
        saved_response = save_mock.call_args.kwargs["response"]
        self.assertEqual(saved_response.answer, "您好")
        self.assertEqual(saved_response.session_id, "stream-session")

    def test_streaming_route_is_not_registered_when_disabled(self):
        from app.main import create_app

        settings = Settings(
            streaming_enabled=False,
            database_url="sqlite+pysqlite:///:memory:",
            _env_file=None,
        )

        with patch("app.main.get_settings", return_value=settings):
            disabled_app = create_app()

        paths = {route.path for route in disabled_app.routes}
        self.assertNotIn("/chat/stream", paths)

    def test_root_endpoint_is_available(self):
        response = self.client.get("/")

        self.assertEqual(response.status_code, 200)

    def test_llm_status_endpoint_reports_configuration(self):
        from app.main import create_app

        settings = Settings(
            openai_api_key="sk-test",
            openai_base_url="https://api.deepseek.com",
            llm_model="deepseek-v4-pro",
            _env_file=None,
        )

        with patch("app.main.get_settings", return_value=settings):
            client = TestClient(create_app())
            response = client.get("/llm/status")

        data = response.json()

        self.assertEqual(response.status_code, 200)
        self.assertTrue(data["enabled"])
        self.assertEqual(data["status"], "configured")
        self.assertEqual(data["model"], "deepseek-v4-pro")
        self.assertEqual(data["base_url"], "https://api.deepseek.com")


if __name__ == "__main__":
    unittest.main()
