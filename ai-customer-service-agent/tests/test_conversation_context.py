import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.chat_history import save_chat_record
from app.config import Settings
from app.database import Base
from app.schemas import ChatResponse


class ConversationContextTest(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine(
            "sqlite+pysqlite:///:memory:",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
            future=True,
        )
        Base.metadata.create_all(bind=self.engine)
        self.SessionLocal = sessionmaker(
            bind=self.engine,
            autoflush=False,
            autocommit=False,
            expire_on_commit=False,
        )

    def tearDown(self):
        Base.metadata.drop_all(bind=self.engine)
        self.engine.dispose()

    def _make_response(self, answer: str) -> ChatResponse:
        return ChatResponse(
            answer=answer,
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

    def test_returns_empty_list_when_no_history(self):
        from app.conversation_context import load_recent_history

        with self.SessionLocal() as db:
            history = load_recent_history(
                db=db,
                session_id="no-history",
                max_turns=5,
                settings=Settings(_env_file=None),
            )

        self.assertEqual(history, [])

    def test_loads_recent_turns_in_chronological_order(self):
        from app.conversation_context import load_recent_history

        with self.SessionLocal() as db:
            save_chat_record(
                db, "session-001", "问题1", self._make_response("回答1")
            )
            save_chat_record(
                db, "session-001", "问题2", self._make_response("回答2")
            )
            save_chat_record(
                db, "session-001", "问题3", self._make_response("回答3")
            )

            history = load_recent_history(
                db=db,
                session_id="session-001",
                max_turns=5,
                settings=Settings(_env_file=None),
            )

        self.assertEqual(len(history), 6)  # 3 turns = 6 messages
        self.assertEqual(history[0]["role"], "user")
        self.assertEqual(history[0]["content"], "问题1")
        self.assertEqual(history[5]["role"], "assistant")
        self.assertEqual(history[5]["content"], "回答3")

    def test_respects_max_turns_limit(self):
        from app.conversation_context import load_recent_history

        with self.SessionLocal() as db:
            save_chat_record(
                db, "session-001", "问题1", self._make_response("回答1")
            )
            save_chat_record(
                db, "session-001", "问题2", self._make_response("回答2")
            )
            save_chat_record(
                db, "session-001", "问题3", self._make_response("回答3")
            )

            history = load_recent_history(
                db=db,
                session_id="session-001",
                max_turns=1,
                settings=Settings(_env_file=None),
            )

        self.assertEqual(len(history), 2)  # 1 turn = 2 messages
        self.assertEqual(history[0]["content"], "问题3")
        self.assertEqual(history[1]["content"], "回答3")

    def test_format_empty_history_returns_empty_string(self):
        from app.conversation_context import format_history_for_prompt

        result = format_history_for_prompt(
            [],
            max_chars=1000,
            settings=Settings(_env_file=None),
        )

        self.assertEqual(result, "")

    def test_format_includes_role_labels(self):
        from app.conversation_context import format_history_for_prompt

        history = [
            {"role": "user", "content": "我的订单没有显示"},
            {"role": "assistant", "content": "请提供订单号。"},
        ]

        result = format_history_for_prompt(
            history,
            max_chars=1000,
            settings=Settings(_env_file=None),
        )

        self.assertIn("用户", result)
        self.assertIn("客服", result)
        self.assertIn("【对话历史】", result)
        self.assertIn("订单没有显示", result)

    def test_truncates_oldest_turns_when_exceeding_max_chars(self):
        from app.conversation_context import format_history_for_prompt

        # Make the old messages very long so they get truncated
        long_text = "很" * 200
        history = [
            {"role": "user", "content": long_text},
            {"role": "assistant", "content": "旧回答"},
            {"role": "user", "content": "新问题"},
            {"role": "assistant", "content": "新回答"},
        ]

        result = format_history_for_prompt(
            history,
            max_chars=80,
            settings=Settings(_env_file=None),
        )

        self.assertIn("新问题", result)
        self.assertIn("新回答", result)
        self.assertNotIn(long_text, result)

    def test_build_history_context_integrates_load_and_format(self):
        from app.conversation_context import build_history_context

        with self.SessionLocal() as db:
            save_chat_record(
                db, "session-001", "我的订单没显示", self._make_response("请提供订单号")
            )
            save_chat_record(
                db, "session-001", "订单号是12345678", self._make_response("已查询到您的订单")
            )

            result = build_history_context(
                db=db,
                session_id="session-001",
                settings=Settings(
                    conversation_history_turns=5,
                    conversation_history_max_chars=2000,
                    _env_file=None,
                ),
            )

        self.assertIn("【对话历史】", result)
        self.assertIn("我的订单没显示", result)
        self.assertIn("订单号是12345678", result)


if __name__ == "__main__":
    unittest.main()
