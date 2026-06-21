package com.example.customerservice.ai;

import com.example.customerservice.order.OrderRepository;
import com.example.customerservice.ticket.TicketRepository;
import com.example.customerservice.user.UserRepository;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import com.sun.net.httpserver.HttpExchange;
import com.sun.net.httpserver.HttpServer;
import org.junit.jupiter.api.AfterAll;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.context.DynamicPropertyRegistry;
import org.springframework.test.context.DynamicPropertySource;
import org.springframework.test.web.servlet.MockMvc;

import java.io.IOException;
import java.net.InetSocketAddress;
import java.nio.charset.StandardCharsets;
import java.util.Map;
import java.util.concurrent.atomic.AtomicBoolean;
import java.util.concurrent.atomic.AtomicReference;

import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.header;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ActiveProfiles("test")
@SpringBootTest
@AutoConfigureMockMvc
class AiGatewayIntegrationTest {

    private static final AtomicReference<String> RECEIVED_BODY = new AtomicReference<>();
    private static final AtomicReference<String> RECEIVED_REQUEST_ID = new AtomicReference<>();
    private static final AtomicBoolean FAIL_NEXT_REQUEST = new AtomicBoolean(false);
    private static final HttpServer AI_SERVER = startAiServer();

    @Autowired
    private MockMvc mockMvc;

    @Autowired
    private ObjectMapper objectMapper;

    @Autowired
    private UserRepository userRepository;

    @Autowired
    private OrderRepository orderRepository;

    @Autowired
    private TicketRepository ticketRepository;

    @DynamicPropertySource
    static void aiServiceProperties(DynamicPropertyRegistry registry) {
        registry.add("app.ai.base-url", () -> "http://127.0.0.1:" + AI_SERVER.getAddress().getPort());
    }

    @AfterAll
    static void stopAiServer() {
        AI_SERVER.stop(0);
    }

    @BeforeEach
    void resetState() {
        ticketRepository.deleteAll();
        orderRepository.deleteAll();
        userRepository.deleteAll();
        RECEIVED_BODY.set(null);
        RECEIVED_REQUEST_ID.set(null);
        FAIL_NEXT_REQUEST.set(false);
    }

    @Test
    void authenticatedChatIsProxiedToPythonContract() throws Exception {
        String token = registerAndGetToken();

        mockMvc.perform(post("/api/ai/chat")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .header("X-Request-ID", "trace-123")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "question", "Where is my paid order?",
                                "sessionId", "session-1"))))
                .andExpect(status().isOk())
                .andExpect(header().string("X-Request-ID", "trace-123"))
                .andExpect(jsonPath("$.sessionId").value("session-1"))
                .andExpect(jsonPath("$.answer").value("Please refresh the order page."))
                .andExpect(jsonPath("$.category").value("order_query"))
                .andExpect(jsonPath("$.needHuman").value(false))
                .andExpect(jsonPath("$.references[0].source").value("knowledge_base.txt"))
                .andExpect(jsonPath("$.llmUsed").value(true));

        JsonNode forwardedBody = objectMapper.readTree(RECEIVED_BODY.get());
        org.assertj.core.api.Assertions.assertThat(forwardedBody.get("question").asText())
                .isEqualTo("Where is my paid order?");
        org.assertj.core.api.Assertions.assertThat(forwardedBody.get("session_id").asText())
                .isEqualTo("session-1");
        org.assertj.core.api.Assertions.assertThat(RECEIVED_REQUEST_ID.get())
                .isEqualTo("trace-123");
    }

    @Test
    void pythonFailureBecomesStableServiceUnavailableResponse() throws Exception {
        String token = registerAndGetToken();
        FAIL_NEXT_REQUEST.set(true);

        mockMvc.perform(post("/api/ai/chat")
                        .header(HttpHeaders.AUTHORIZATION, "Bearer " + token)
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of("question", "Hello"))))
                .andExpect(status().isServiceUnavailable())
                .andExpect(header().exists("X-Request-ID"))
                .andExpect(jsonPath("$.code").value("AI_SERVICE_UNAVAILABLE"));
    }

    private String registerAndGetToken() throws Exception {
        String body = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "username", "alice",
                                "email", "alice@example.com",
                                "password", "Password123!"))))
                .andExpect(status().isCreated())
                .andReturn()
                .getResponse()
                .getContentAsString();
        return objectMapper.readTree(body).get("accessToken").asText();
    }

    private String json(Object value) throws Exception {
        return objectMapper.writeValueAsString(value);
    }

    private static HttpServer startAiServer() {
        try {
            HttpServer server = HttpServer.create(new InetSocketAddress("127.0.0.1", 0), 0);
            server.createContext("/chat", AiGatewayIntegrationTest::handleChat);
            server.start();
            return server;
        } catch (IOException exception) {
            throw new IllegalStateException("Could not start test AI server", exception);
        }
    }

    private static void handleChat(HttpExchange exchange) throws IOException {
        RECEIVED_BODY.set(new String(exchange.getRequestBody().readAllBytes(), StandardCharsets.UTF_8));
        RECEIVED_REQUEST_ID.set(exchange.getRequestHeaders().getFirst("X-Request-ID"));

        if (FAIL_NEXT_REQUEST.compareAndSet(true, false)) {
            byte[] error = "{\"detail\":\"upstream failed\"}".getBytes(StandardCharsets.UTF_8);
            exchange.getResponseHeaders().set("Content-Type", "application/json");
            exchange.sendResponseHeaders(500, error.length);
            exchange.getResponseBody().write(error);
            exchange.close();
            return;
        }

        String response = """
                {
                  "session_id": "session-1",
                  "answer": "Please refresh the order page.",
                  "category": "order_query",
                  "need_human": false,
                  "missing_fields": [],
                  "references": [
                    {"content": "Refresh the page.", "source": "knowledge_base.txt", "score": 0.92}
                  ],
                  "llm_used": true
                }
                """;
        byte[] bytes = response.getBytes(StandardCharsets.UTF_8);
        exchange.getResponseHeaders().set("Content-Type", "application/json");
        exchange.sendResponseHeaders(200, bytes.length);
        exchange.getResponseBody().write(bytes);
        exchange.close();
    }
}
