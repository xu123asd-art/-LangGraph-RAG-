import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.chat_history import list_chat_records, record_to_dict, save_chat_record
from app.database import Base
from app.models import ChatRecord
from app.schemas import ChatResponse, RetrievedDocument


class ChatHistoryTest(unittest.TestCase):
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

    def test_save_chat_record_persists_response_fields(self):
        response = ChatResponse(
            answer="请先刷新页面，并确认支付是否成功。",
            category="订单问题",
            need_human=False,
            missing_fields=["订单号"],
            references=[
                RetrievedDocument(
                    content="付款后订单未显示时，建议先刷新页面。",
                    source="knowledge_base.txt",
                    score=0.91,
                )
            ],
            llm_used=True,
        )

        with self.SessionLocal() as db:
            record = save_chat_record(
                db=db,
                session_id="session-001",
                question="我的订单付款后没有显示",
                response=response,
            )

            self.assertIsInstance(record, ChatRecord)
            self.assertIsNotNone(record.id)
            self.assertEqual(record.session_id, "session-001")
            self.assertEqual(record.category, "订单问题")
            self.assertFalse(record.need_human)
            self.assertTrue(record.llm_used)

    def test_list_chat_records_filters_by_session_id(self):
        response = ChatResponse(
            answer="测试回答",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        with self.SessionLocal() as db:
            save_chat_record(db, "session-a", "问题 A", response)
            save_chat_record(db, "session-b", "问题 B", response)

            records = list_chat_records(db, "session-a")

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].question, "问题 A")

    def test_list_chat_records_supports_offset(self):
        response = ChatResponse(
            answer="测试回答",
            category="通用问题",
            need_human=False,
            missing_fields=[],
            references=[],
            llm_used=False,
        )

        with self.SessionLocal() as db:
            save_chat_record(db, "session-a", "问题 1", response)
            save_chat_record(db, "session-a", "问题 2", response)
            save_chat_record(db, "session-a", "问题 3", response)

            records = list_chat_records(
                db,
                "session-a",
                limit=1,
                offset=1,
            )

            self.assertEqual(len(records), 1)
            self.assertEqual(records[0].question, "问题 2")

    def test_record_to_dict_restores_json_fields(self):
        response = ChatResponse(
            answer="请补充订单号。",
            category="订单问题",
            need_human=False,
            missing_fields=["订单号"],
            references=[
                RetrievedDocument(
                    content="订单问题需要订单号。",
                    source="knowledge_base.txt",
                    score=0.8,
                )
            ],
            llm_used=True,
        )

        with self.SessionLocal() as db:
            record = save_chat_record(db, "session-001", "订单没显示", response)
            data = record_to_dict(record)

            self.assertEqual(data["missing_fields"], ["订单号"])
            self.assertEqual(data["references"][0]["source"], "knowledge_base.txt")
            self.assertEqual(data["references"][0]["score"], 0.8)


if __name__ == "__main__":
    unittest.main()
