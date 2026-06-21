import unittest

from app.schemas import AgentDecision, RetrievedDocument


class PromptsTest(unittest.TestCase):
    def test_build_context_text_with_references(self):
        from app.prompts import build_context_text

        references = [
            RetrievedDocument(
                content="付款后订单未显示时，建议先刷新页面。",
                source="knowledge_base.txt",
                score=0.9,
            ),
            RetrievedDocument(
                content="如果支付成功但订单仍未显示，需要联系人工客服。",
                source="knowledge_base.txt",
                score=0.8,
            ),
        ]

        context = build_context_text(references)

        self.assertIn("付款后订单未显示", context)
        self.assertIn("联系人工客服", context)
        self.assertIn("参考资料 1", context)
        self.assertIn("参考资料 2", context)

    def test_build_context_text_without_references(self):
        from app.prompts import build_context_text

        context = build_context_text([])

        self.assertIn("没有检索到明确的知识库内容", context)

    def test_build_customer_service_prompt_contains_core_fields(self):
        from app.prompts import build_customer_service_prompt

        decision = AgentDecision(
            category="退款问题",
            need_human=True,
            missing_fields=["订单号", "退款原因"],
        )
        references = [
            RetrievedDocument(
                content="申请退款时需要提供订单号和退款原因。",
                source="knowledge_base.txt",
                score=0.95,
            )
        ]

        prompt = build_customer_service_prompt(
            question="我想申请退款",
            decision=decision,
            references=references,
        )

        self.assertIn("我想申请退款", prompt)
        self.assertIn("退款问题", prompt)
        self.assertIn("订单号", prompt)
        self.assertIn("退款原因", prompt)
        self.assertIn("申请退款时需要提供订单号和退款原因", prompt)
        self.assertIn("人工客服", prompt)


    def test_prompt_for_non_human_case_blocks_direct_handoff(self):
        from app.prompts import build_customer_service_prompt

        decision = AgentDecision(
            category="订单问题",
            need_human=False,
            missing_fields=["订单号"],
        )
        references = [
            RetrievedDocument(
                content="付款后订单未显示时，建议先刷新页面，并确认支付是否成功。",
                source="knowledge_base.txt",
                score=0.95,
            )
        ]

        prompt = build_customer_service_prompt(
            question="我的订单付款后没有显示，怎么办？",
            decision=decision,
            references=references,
        )

        self.assertIn("不要建议用户转人工客服", prompt)
        self.assertIn("先引导用户自助排查并补充缺失信息", prompt)

    def test_prompt_for_human_case_allows_handoff(self):
        from app.prompts import build_customer_service_prompt

        decision = AgentDecision(
            category="订单问题",
            need_human=True,
            missing_fields=["订单号", "支付截图或扣款凭证"],
        )

        prompt = build_customer_service_prompt(
            question="我已经扣款了，但是订单还是没有显示",
            decision=decision,
            references=[],
        )

        self.assertIn("可以建议用户转人工客服", prompt)
        self.assertIn("说明转人工原因", prompt)


if __name__ == "__main__":
    unittest.main()
