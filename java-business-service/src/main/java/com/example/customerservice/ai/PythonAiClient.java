package com.example.customerservice.ai;

import com.example.customerservice.common.BusinessException;
import com.fasterxml.jackson.annotation.JsonProperty;
import org.springframework.http.HttpStatus;
import org.springframework.http.client.SimpleClientHttpRequestFactory;
import org.springframework.stereotype.Component;
import org.springframework.web.client.RestClient;
import org.springframework.web.client.RestClientException;

@Component
public class PythonAiClient {

    private final RestClient restClient;

    public PythonAiClient(AiProperties properties) {
        SimpleClientHttpRequestFactory requestFactory = new SimpleClientHttpRequestFactory();
        requestFactory.setConnectTimeout(properties.timeout());
        requestFactory.setReadTimeout(properties.timeout());
        this.restClient = RestClient.builder()
                .baseUrl(properties.baseUrl().toString())
                .requestFactory(requestFactory)
                .build();
    }

    public AiChatResponse chat(AiChatRequest request, String requestId) {
        try {
            AiChatResponse response = restClient.post()
                    .uri("/chat")
                    .header("X-Request-ID", requestId)
                    .body(new PythonChatRequest(request.question().trim(), normalize(request.sessionId())))
                    .retrieve()
                    .body(AiChatResponse.class);
            if (response == null) {
                throw unavailable();
            }
            return response;
        } catch (RestClientException exception) {
            throw unavailable();
        }
    }

    private String normalize(String sessionId) {
        if (sessionId == null || sessionId.isBlank()) {
            return null;
        }
        return sessionId.trim();
    }

    private BusinessException unavailable() {
        return new BusinessException(
                HttpStatus.SERVICE_UNAVAILABLE,
                "AI_SERVICE_UNAVAILABLE",
                "AI service is temporarily unavailable"
        );
    }

    private record PythonChatRequest(
            String question,
            @JsonProperty("session_id") String sessionId
    ) {
    }
}
