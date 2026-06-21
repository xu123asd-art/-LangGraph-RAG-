import unittest


class AgentDecisionTest(unittest.TestCase):
    def test_order_question_without_order_id_first_asks_for_order_id(self):
        from app.agent import analyze_question

        decision = analyze_question("我付款了但是订单没有显示", "订单问题")

        self.assertEqual(decision.category, "订单问题")
        self.assertFalse(decision.need_human)
        self.assertIn("订单号", decision.missing_fields)

    def test_paid_order_not_visible_needs_human_review(self):
        from app.agent import analyze_question

        decision = analyze_question("我已经扣款了，但是订单还是没有显示", "订单问题")

        self.assertEqual(decision.category, "订单问题")
        self.assertTrue(decision.need_human)
        self.assertIn("订单号", decision.missing_fields)
        self.assertIn("支付截图或扣款凭证", decision.missing_fields)

    def test_order_question_with_order_id_does_not_miss_order_id(self):
        from app.agent import analyze_question

        decision = analyze_question("订单号 202406180001 付款后没有显示", "订单问题")

        self.assertEqual(decision.category, "订单问题")
        self.assertFalse(decision.need_human)
        self.assertNotIn("订单号", decision.missing_fields)

    def test_refund_question_needs_human_and_order_id(self):
        from app.agent import analyze_question

        decision = analyze_question("我想申请退款", "退款问题")

        self.assertEqual(decision.category, "退款问题")
        self.assertTrue(decision.need_human)
        self.assertIn("订单号", decision.missing_fields)
        self.assertIn("退款原因", decision.missing_fields)

    def test_account_question_without_account_info_requires_account_identifier(self):
        from app.agent import analyze_question

        decision = analyze_question("我登录不了", "账号问题")

        self.assertFalse(decision.need_human)
        self.assertIn("注册手机号或邮箱", decision.missing_fields)

    def test_urgent_question_needs_human(self):
        from app.agent import analyze_question

        decision = analyze_question("我已经投诉很多次了，一直解决不了", "通用问题")

        self.assertTrue(decision.need_human)

    def test_technical_question_requires_screenshot_when_error_is_reported(self):
        from app.agent import analyze_question

        decision = analyze_question("页面一直报错打不开", "技术问题")

        self.assertFalse(decision.need_human)
        self.assertIn("报错截图", decision.missing_fields)
        self.assertIn("设备和浏览器信息", decision.missing_fields)


if __name__ == "__main__":
    unittest.main()