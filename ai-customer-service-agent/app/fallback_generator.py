from app.schemas import AgentDecision, RetrievedDocument


def format_references(references: list[RetrievedDocument]) -> str:
    """把检索到的知识片段整理成可读文本。"""

    if not references:
        return "当前没有检索到非常明确的知识库片段。"

    lines = []
    for index, document in enumerate(references, start=1):
        lines.append(f"{index}. {document.content}")

    return "\n".join(lines)


def format_missing_fields(missing_fields: list[str]) -> str:
    """生成缺失信息提示。"""

    if not missing_fields:
        return ""

    fields = "、".join(missing_fields)
    return f"\n为了进一步处理，请您补充：{fields}。"


def format_human_service_hint(need_human: bool) -> str:
    """生成是否转人工提示。"""

    if need_human:
        return "\n该问题可能需要人工客服进一步处理，请您保留相关凭证并补充必要信息。"

    return "\n您可以先根据以上建议尝试处理，如仍未解决，可以继续补充更多信息。"


def generate_fallback_response(
    question: str,
    decision: AgentDecision,
    references: list[RetrievedDocument],
) -> str:
    """无真实大模型时，根据规则和检索结果生成客服回复。"""

    reference_text = format_references(references)
    missing_fields_text = format_missing_fields(decision.missing_fields)
    human_service_hint = format_human_service_hint(decision.need_human)

    return (
        f"您好，关于您反馈的“{question}”，系统判断属于【{decision.category}】。\n"
        f"\n参考知识：\n{reference_text}\n"
        f"\n处理建议：请您先根据上述知识库建议进行排查或处理。"
        f"{missing_fields_text}"
        f"{human_service_hint}"
    )
