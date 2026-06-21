import re

from app.schemas import AgentDecision


URGENT_KEYWORDS = (
    "投诉",
    "生气",
    "严重",
    "多次",
    "解决不了",
    "人工",
    "客服",
)

ERROR_KEYWORDS = (
    "报错",
    "打不开",
    "黑屏",
    "闪退",
    "无法点击",
    "加载失败",
)

PAYMENT_CONFIRMED_KEYWORDS = (
    "已扣款",
    "已经扣款",
    "扣款了",
    "支付成功",
    "付款成功",
    "钱扣了",
)

PAYMENT_PROOF_KEYWORDS = (
    "支付截图",
    "扣款凭证",
    "付款截图",
    "支付凭证",
)


def has_order_id(question: str) -> bool:
    """判断用户问题里是否包含疑似订单号。"""

    return bool(re.search(r"\d{8,}", question))


def has_account_identifier(question: str) -> bool:
    """判断用户是否提供了手机号或邮箱。"""

    has_phone = bool(re.search(r"1[3-9]\d{9}", question))
    has_email = bool(re.search(r"[\w\.-]+@[\w\.-]+\.\w+", question))
    return has_phone or has_email


def contains_any(text: str, keywords: tuple[str, ...]) -> bool:
    """判断文本是否命中任意关键词。"""

    return any(keyword in text for keyword in keywords)


def analyze_question(question: str, category: str) -> AgentDecision:
    """根据问题内容和分类结果做客服业务决策。"""

    normalized_question = question.strip()
    missing_fields: list[str] = []
    need_human = contains_any(normalized_question, URGENT_KEYWORDS)

    if category == "订单问题":
        if not has_order_id(normalized_question):
            missing_fields.append("订单号")

        payment_confirmed = contains_any(
            normalized_question,
            PAYMENT_CONFIRMED_KEYWORDS,
        )

        if payment_confirmed:
            need_human = True
            if not contains_any(normalized_question, PAYMENT_PROOF_KEYWORDS):
                missing_fields.append("支付截图或扣款凭证")

    elif category == "退款问题":
        need_human = True
        if not has_order_id(normalized_question):
            missing_fields.append("订单号")
        if "原因" not in normalized_question:
            missing_fields.append("退款原因")

    elif category == "账号问题":
        if not has_account_identifier(normalized_question):
            missing_fields.append("注册手机号或邮箱")

    elif category == "技术问题":
        if contains_any(normalized_question, ERROR_KEYWORDS):
            missing_fields.append("报错截图")
            missing_fields.append("设备和浏览器信息")

    return AgentDecision(
        category=category,
        need_human=need_human,
        missing_fields=missing_fields,
    )