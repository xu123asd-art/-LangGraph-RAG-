"""LangGraph-based agent workflow for customer service.

Replaces the linear pipeline in ``rag_chain.py`` with a state graph that
can loop back for multi-step reasoning when needed.

When ``graph_agent_enabled=False`` (the default) the original ``answer_question``
pipeline is used unchanged.
"""

from typing import Literal, TypedDict

from app.config import Settings, get_settings
from app.schemas import ChatResponse, RetrievedDocument


class AgentState(TypedDict):
    """State carried through the LangGraph agent workflow."""

    question: str
    session_id: str
    history_text: str
    category: str
    need_human: bool
    missing_fields: list[str]
    references: list[dict]
    answer: str
    llm_used: bool
    iteration_count: int
    max_iterations: int
    settings: Settings
    # Error flag for graceful early exit
    error: str


def _classify_node(state: AgentState) -> dict:
    """Classify the user's question into a service category."""
    from app.classifier import classify_question

    category = classify_question(state["question"])
    return {"category": category}


def _retrieve_node(state: AgentState) -> dict:
    """Retrieve relevant knowledge documents."""
    from app.rag_chain import retrieve_references

    references = retrieve_references(
        state["question"],
        settings=state["settings"],
    )
    return {
        "references": [ref.model_dump() for ref in references],
    }


def _decide_node(state: AgentState) -> dict:
    """Run agent decision logic (rule-based or LLM-based)."""
    from app.agent import analyze_question
    from app.schemas import AgentDecision

    settings = state["settings"]

    if settings.llm_agent_enabled and settings.llm_enabled:
        return _llm_decide(state)

    decision: AgentDecision = analyze_question(state["question"], state["category"])
    return {
        "need_human": decision.need_human,
        "missing_fields": decision.missing_fields,
    }


def _llm_decide(state: AgentState) -> dict:
    """Use LLM to make the agent decision (structured output approach).

    Falls back to rule-based ``analyze_question`` on failure.
    """
    from app.agent import analyze_question

    decision_prompt = f"""分析以下客服查询并给出决策。

用户问题：{state["question"]}
问题分类：{state["category"]}

请判断：
1. 是否需要转人工客服？（true/false）
2. 需要用户补充哪些信息？

请用JSON格式输出：{{"need_human": boolean, "missing_fields": ["字段1", "字段2"]}}
"""

    try:
        from app.llm_client import call_llm

        raw = call_llm(
            decision_prompt,
            settings=state["settings"],
            timeout=15.0,
        )
        import json

        # Try to extract JSON from the response
        json_start = raw.find("{")
        json_end = raw.rfind("}") + 1
        if json_start >= 0 and json_end > json_start:
            data = json.loads(raw[json_start:json_end])
            return {
                "need_human": data.get("need_human", False),
                "missing_fields": data.get("missing_fields", []),
            }
    except Exception:
        pass

    # Fallback to rule-based
    decision = analyze_question(state["question"], state["category"])
    return {
        "need_human": decision.need_human,
        "missing_fields": decision.missing_fields,
    }


def _generate_node(state: AgentState) -> dict:
    """Build the prompt and call the LLM (or fallback generator)."""
    from app.fallback_generator import generate_fallback_response
    from app.prompts import build_customer_service_prompt
    from app.schemas import AgentDecision, RetrievedDocument

    settings = state["settings"]
    iteration_count = state.get("iteration_count", 0) + 1

    # Reconstruct references
    references = [
        RetrievedDocument(**ref) for ref in state.get("references", [])
    ]

    decision = AgentDecision(
        category=state["category"],
        need_human=state.get("need_human", False),
        missing_fields=state.get("missing_fields", []),
    )

    if settings.llm_enabled:
        prompt = build_customer_service_prompt(
            question=state["question"],
            decision=decision,
            references=references,
            history_text=state.get("history_text", ""),
        )

        try:
            from app.llm_client import call_llm

            answer = call_llm(prompt, settings)
            return {
                "answer": answer,
                "llm_used": True,
                "iteration_count": iteration_count,
            }
        except Exception:
            pass

    answer = generate_fallback_response(
        question=state["question"],
        decision=decision,
        references=references,
    )
    return {
        "answer": answer,
        "llm_used": False,
        "iteration_count": iteration_count,
    }


def _should_loop(state: AgentState) -> Literal["retrieve", "end"]:
    """Decide whether to loop back for more information.

    Loops back when:
    - The answer still has missing fields
    - We haven't exceeded max_iterations
    """
    if state.get("error"):
        return "end"

    iteration = state.get("iteration_count", 0)
    max_iter = state.get("max_iterations", 3)

    if iteration >= max_iter:
        return "end"

    if not state.get("answer", "").strip():
        return "retrieve"

    return "end"


def build_agent_graph():
    """Build and return the LangGraph StateGraph for the customer service agent."""
    from langgraph.graph import END, StateGraph

    graph = StateGraph(AgentState)

    # Add nodes
    graph.add_node("classify", _classify_node)
    graph.add_node("retrieve", _retrieve_node)
    graph.add_node("decide", _decide_node)
    graph.add_node("generate", _generate_node)

    # Set entry
    graph.set_entry_point("classify")

    # Add edges
    graph.add_edge("classify", "retrieve")
    graph.add_edge("retrieve", "decide")
    graph.add_edge("decide", "generate")

    # Conditional edge from generate
    graph.add_conditional_edges(
        "generate",
        _should_loop,
        {"retrieve": "retrieve", "end": END},
    )

    return graph


def run_agent(
    question: str,
    session_id: str = "",
    history_text: str = "",
    settings: Settings | None = None,
) -> ChatResponse | None:
    """Run the LangGraph agent workflow and return a ChatResponse.

    Returns ``None`` if the graph execution fails (should fall back to the
    linear pipeline).
    """
    current_settings = settings or get_settings()

    initial_state: AgentState = {
        "question": question,
        "session_id": session_id,
        "history_text": history_text,
        "category": "",
        "need_human": False,
        "missing_fields": [],
        "references": [],
        "answer": "",
        "llm_used": False,
        "iteration_count": 0,
        "max_iterations": current_settings.agent_max_iterations,
        "settings": current_settings,
        "error": "",
    }

    try:
        graph = build_agent_graph()
        app = graph.compile()
        final_state = app.invoke(initial_state)

        if not final_state or not final_state.get("answer"):
            return None

        return ChatResponse(
            answer=final_state["answer"],
            category=final_state.get("category", "通用问题"),
            need_human=final_state.get("need_human", False),
            missing_fields=final_state.get("missing_fields", []),
            references=[
                RetrievedDocument(**ref)
                for ref in final_state.get("references", [])
            ],
            llm_used=final_state.get("llm_used", False),
        )
    except Exception:
        return None
