from pydantic import BaseModel, Field, field_validator


class ChatRequest(BaseModel):
    """Request body sent by the browser or API client to /chat."""

    question: str = Field(
        ...,
        min_length=1,
        max_length=500,
        description="Customer question",
        examples=["我的订单付款后没有显示怎么办？"],
    )
    session_id: str | None = Field(
        default=None,
        max_length=64,
        description="Optional chat session id. If omitted, the server creates one.",
    )

    @field_validator("question")
    @classmethod
    def question_must_not_be_blank(cls, value: str) -> str:
        question = value.strip()
        if not question:
            raise ValueError("问题不能为空")
        return question

    @field_validator("session_id")
    @classmethod
    def blank_session_id_becomes_none(cls, value: str | None) -> str | None:
        if value is None:
            return None

        session_id = value.strip()
        if not session_id:
            return None

        return session_id


class RetrievedDocument(BaseModel):
    """Reference document returned by RAG retrieval."""

    content: str = Field(..., description="Retrieved knowledge text")
    source: str = Field(default="knowledge_base.txt", description="Knowledge source")
    score: float | None = Field(default=None, description="Similarity score")


class LlmStatusResponse(BaseModel):
    """Runtime status for the OpenAI-compatible LLM configuration."""

    enabled: bool = Field(..., description="Whether an API key is configured")
    status: str = Field(..., description="configured or disabled")
    model: str = Field(..., description="Configured chat model name")
    base_url: str = Field(default="", description="Configured OpenAI-compatible base URL")


class AgentDecision(BaseModel):
    """Customer-service decision made by the Agent layer."""

    category: str = Field(..., description="Question category")
    need_human: bool = Field(default=False, description="Whether human service is needed")
    missing_fields: list[str] = Field(
        default_factory=list,
        description="Fields that the user still needs to provide",
    )


class ChatResponse(BaseModel):
    """Response returned to the browser or API client."""

    session_id: str = Field(default="", description="Chat session id")
    answer: str = Field(..., description="Customer-service answer")
    category: str = Field(..., description="Question category")
    need_human: bool = Field(..., description="Whether human service is needed")
    missing_fields: list[str] = Field(
        default_factory=list,
        description="Fields that the user still needs to provide",
    )
    references: list[RetrievedDocument] = Field(
        default_factory=list,
        description="Knowledge references retrieved by RAG",
    )
    llm_used: bool = Field(
        default=False,
        description="Whether this answer used a real LLM call",
    )


class ChatHistoryRecordResponse(BaseModel):
    """One persisted chat record returned by the history API."""

    id: int = Field(..., description="Record id")
    session_id: str = Field(..., description="Chat session id")
    question: str = Field(..., description="Customer question")
    answer: str = Field(..., description="Customer-service answer")
    category: str = Field(..., description="Question category")
    need_human: bool = Field(..., description="Whether human service is needed")
    missing_fields: list[str] = Field(default_factory=list)
    references: list[RetrievedDocument] = Field(default_factory=list)
    llm_used: bool = Field(default=False)
    created_at: str = Field(..., description="Record creation time")


class ChatHistoryResponse(BaseModel):
    """History API response for one chat session."""

    session_id: str = Field(..., description="Chat session id")
    records: list[ChatHistoryRecordResponse] = Field(default_factory=list)
