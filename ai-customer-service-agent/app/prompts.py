from app.schemas import AgentDecision, RetrievedDocument


SYSTEM_PROMPT = """你是一个专业、礼貌、谨慎的智能客服助手。
你需要基于提供的知识库内容回答用户问题。
如果知识库没有相关信息，不要编造事实，应引导用户补充信息。
回答要简洁、清楚、可执行。
"""


def build_context_text(references: list[RetrievedDocument]) -> str:
    """把 RAG 检索结果拼成 Prompt 中的参考知识。"""

    if not references:
        return "没有检索到明确的知识库内容。"

    blocks = []
    for index, document in enumerate(references, start=1):
        score_text = ""
        if document.score is not None:
            score_text = f"，相似度：{document.score:.2f}"

        blocks.append(
            f"参考资料 {index}（来源：{document.source}{score_text}）：\n"
            f"{document.content}"
        )

    return "\n\n".join(blocks)


def build_missing_fields_text(missing_fields: list[str]) -> str:
    """把缺失字段转换成 Prompt 文本。"""

    if not missing_fields:
        return "无"

    return "、".join(missing_fields)


def build_human_service_text(need_human: bool) -> str:
    """把是否转人工转换成 Prompt 文本。"""

    if need_human:
        return "是，可以建议用户转人工客服，并说明转人工原因。"

    return "否，不要建议用户转人工客服；先引导用户自助排查并补充缺失信息。"


def build_customer_service_prompt(
    question: str,
    decision: AgentDecision,
    references: list[RetrievedDocument],
    history_text: str = "",
) -> str:
    """构造发送给大模型的完整客服 Prompt。

    *history_text* (optional) is pre-formatted conversation history from
    earlier turns in the same session.  When non-empty it is inserted
    between the system prompt and the current user question.
    """

    context_text = build_context_text(references)
    missing_fields_text = build_missing_fields_text(decision.missing_fields)
    human_service_text = build_human_service_text(decision.need_human)

    history_block = f"\n{history_text}\n" if history_text.strip() else ""

    return f"""{SYSTEM_PROMPT}
{history_block}
【用户问题】
{question}

【问题分类】
{decision.category}

【是否建议转人工】
{human_service_text}

【需要用户补充的信息】
{missing_fields_text}

【知识库参考内容】
{context_text}

【回答要求】
1. 先直接回应用户的问题。
2. 必须优先依据知识库参考内容回答。
3. 如果需要补充信息，请明确告诉用户需要补充哪些信息。
4. 当【是否建议转人工】为"否"时，不要建议用户转人工客服，不要写"建议转人工""提交人工客服""联系人工客服处理"等表达。
5. 当【是否建议转人工】为"是"时，可以建议用户转人工客服，并说明转人工原因和需要准备的凭证。
6. 不要编造知识库中没有出现的政策、金额、时间或承诺。
7. 使用中文回答，语气礼貌、自然、简洁。
"""
