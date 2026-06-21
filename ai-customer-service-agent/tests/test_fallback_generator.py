import unittest

from app.schemas import AgentDecision, RetrievedDocument


class FallbackGeneratorTest(unittest.TestCase):
    def test_generates_answer_with_reference_content(self):
        from app.fallback_generator import generate_fallback_response

        decision = AgentDecision(
            category="订单问题",
            need_human=True,
            missing_fields=["订单号"],
        )
        references = [
            RetrievedDocument(
                content="付款后订单未显示时，建议先刷新页面并确认支付是否成功。",
                source="knowledge_base.txt",
                score=0.91,
            )
        ]

        answer = generate_fallback_response(
            question="我付款后订单没有显示",
            decision=decision,
            references=references,
        )

        self.assertIn("订单问题", answer)
        self.assertIn("刷新页面", answer)
        self.assertIn("订单号", answer)
        self.assertIn("人工客服", answer)

    def test_generates_answer_without_references(self):
        from app.fallback_generator import generate_fallback_response

        decision = AgentDecision(
            category="通用问题",
            need_human=False,
            missing_fields=[],
        )

        answer = generate_fallback_response(
            question="你好",
            decision=decision,
            references=[],
        )

        self.assertIn("通用问题", answer)
        self.assertIn("补充更多信息", answer)
        self.assertNotIn("人工客服进一步处理", answer)

    def test_generates_missing_fields_guidance(self):
        from app.fallback_generator import generate_fallback_response

        decision = AgentDecision(
            category="技术问题",
            need_human=False,
            missing_fields=["报错截图", "设备和浏览器信息"],
        )

        answer = generate_fallback_response(
            question="页面一直报错",
            decision=decision,
            references=[],
        )

        self.assertIn("报错截图", answer)
        self.assertIn("设备和浏览器信息", answer)


if __name__ == "__main__":
    unittest.main()