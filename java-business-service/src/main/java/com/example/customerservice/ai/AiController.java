package com.example.customerservice.ai;

import com.example.customerservice.common.RequestIdFilter;
import jakarta.servlet.http.HttpServletRequest;
import jakarta.validation.Valid;
import org.springframework.web.bind.annotation.PostMapping;
import org.springframework.web.bind.annotation.RequestBody;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

@RestController
@RequestMapping("/api/ai")
public class AiController {

    private final PythonAiClient pythonAiClient;

    public AiController(PythonAiClient pythonAiClient) {
        this.pythonAiClient = pythonAiClient;
    }

    @PostMapping("/chat")
    AiChatResponse chat(
            @Valid @RequestBody AiChatRequest request,
            HttpServletRequest servletRequest
    ) {
        String requestId = (String) servletRequest.getAttribute(RequestIdFilter.ATTRIBUTE_NAME);
        return pythonAiClient.chat(request, requestId);
    }
}
