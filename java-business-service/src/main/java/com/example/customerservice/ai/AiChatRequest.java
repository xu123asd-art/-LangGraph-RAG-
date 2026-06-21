package com.example.customerservice.ai;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.Size;

public record AiChatRequest(
        @NotBlank @Size(max = 500) String question,
        @Size(max = 64) String sessionId
) {
}
