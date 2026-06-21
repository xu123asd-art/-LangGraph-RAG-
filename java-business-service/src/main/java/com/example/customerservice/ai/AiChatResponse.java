package com.example.customerservice.ai;

import com.fasterxml.jackson.annotation.JsonAlias;

import java.util.List;

public record AiChatResponse(
        @JsonAlias("session_id") String sessionId,
        String answer,
        String category,
        @JsonAlias("need_human") boolean needHuman,
        @JsonAlias("missing_fields") List<String> missingFields,
        List<RetrievedReference> references,
        @JsonAlias("llm_used") boolean llmUsed
) {
}
