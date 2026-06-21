package com.example.customerservice.business;

import com.example.customerservice.order.CustomerOrder;
import com.example.customerservice.order.OrderRepository;
import com.example.customerservice.order.OrderStatus;
import com.example.customerservice.ticket.TicketRepository;
import com.example.customerservice.user.AppUser;
import com.example.customerservice.user.UserRepository;
import com.fasterxml.jackson.databind.JsonNode;
import com.fasterxml.jackson.databind.ObjectMapper;
import org.junit.jupiter.api.BeforeEach;
import org.junit.jupiter.api.Test;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.boot.test.autoconfigure.web.servlet.AutoConfigureMockMvc;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.http.HttpHeaders;
import org.springframework.http.MediaType;
import org.springframework.test.context.ActiveProfiles;
import org.springframework.test.web.servlet.MockMvc;

import java.math.BigDecimal;
import java.util.Map;

import static org.hamcrest.Matchers.hasSize;
import static org.hamcrest.Matchers.startsWith;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.get;
import static org.springframework.test.web.servlet.request.MockMvcRequestBuilders.post;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.jsonPath;
import static org.springframework.test.web.servlet.result.MockMvcResultMatchers.status;

@ActiveProfiles("test")
@SpringBootTest
@AutoConfigureMockMvc
class BusinessDomainIntegrationTest {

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

    @BeforeEach
    void cleanDatabase() {
        ticketRepository.deleteAll();
        orderRepository.deleteAll();
        userRepository.deleteAll();
    }

    @Test
    void orderQueriesOnlyReturnCurrentUsersData() throws Exception {
        String aliceToken = registerAndGetToken("alice", "alice@example.com");
        registerAndGetToken("bob-user", "bob@example.com");
        AppUser alice = userRepository.findByUsername("alice").orElseThrow();
        AppUser bob = userRepository.findByUsername("bob-user").orElseThrow();

        orderRepository.save(new CustomerOrder(
                "ORD-ALICE-001", alice, new BigDecimal("199.00"), OrderStatus.PAID));
        orderRepository.save(new CustomerOrder(
                "ORD-BOB-001", bob, new BigDecimal("299.00"), OrderStatus.SHIPPED));

        mockMvc.perform(get("/api/orders")
                        .header(HttpHeaders.AUTHORIZATION, bearer(aliceToken)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(1)))
                .andExpect(jsonPath("$[0].orderNo").value("ORD-ALICE-001"))
                .andExpect(jsonPath("$[0].amount").value(199.00))
                .andExpect(jsonPath("$[0].status").value("PAID"));

        mockMvc.perform(get("/api/orders/ORD-BOB-001")
                        .header(HttpHeaders.AUTHORIZATION, bearer(aliceToken)))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }

    @Test
    void createAndListSupportTicketForOwnedOrder() throws Exception {
        String token = registerAndGetToken("alice", "alice@example.com");
        AppUser alice = userRepository.findByUsername("alice").orElseThrow();
        orderRepository.save(new CustomerOrder(
                "ORD-ALICE-001", alice, new BigDecimal("199.00"), OrderStatus.PAID));

        mockMvc.perform(post("/api/tickets")
                        .header(HttpHeaders.AUTHORIZATION, bearer(token))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "orderNo", "ORD-ALICE-001",
                                "issueType", "PAYMENT",
                                "description", "Payment succeeded but the order was not displayed."))))
                .andExpect(status().isCreated())
                .andExpect(jsonPath("$.ticketNo", startsWith("TKT-")))
                .andExpect(jsonPath("$.orderNo").value("ORD-ALICE-001"))
                .andExpect(jsonPath("$.issueType").value("PAYMENT"))
                .andExpect(jsonPath("$.status").value("OPEN"));

        mockMvc.perform(get("/api/tickets")
                        .header(HttpHeaders.AUTHORIZATION, bearer(token)))
                .andExpect(status().isOk())
                .andExpect(jsonPath("$", hasSize(1)))
                .andExpect(jsonPath("$[0].description")
                        .value("Payment succeeded but the order was not displayed."));
    }

    @Test
    void ticketCannotReferenceAnotherUsersOrder() throws Exception {
        String aliceToken = registerAndGetToken("alice", "alice@example.com");
        registerAndGetToken("bob-user", "bob@example.com");
        AppUser bob = userRepository.findByUsername("bob-user").orElseThrow();
        orderRepository.save(new CustomerOrder(
                "ORD-BOB-001", bob, new BigDecimal("299.00"), OrderStatus.PAID));

        mockMvc.perform(post("/api/tickets")
                        .header(HttpHeaders.AUTHORIZATION, bearer(aliceToken))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "orderNo", "ORD-BOB-001",
                                "issueType", "ORDER",
                                "description", "Please check this order."))))
                .andExpect(status().isNotFound())
                .andExpect(jsonPath("$.code").value("ORDER_NOT_FOUND"));
    }

    @Test
    void ticketDescriptionIsValidated() throws Exception {
        String token = registerAndGetToken("alice", "alice@example.com");

        mockMvc.perform(post("/api/tickets")
                        .header(HttpHeaders.AUTHORIZATION, bearer(token))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "issueType", "OTHER",
                                "description", " "))))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("VALIDATION_FAILED"))
                .andExpect(jsonPath("$.details.description").exists());
    }

    @Test
    void invalidIssueTypeReturnsStableBadRequest() throws Exception {
        String token = registerAndGetToken("alice", "alice@example.com");

        mockMvc.perform(post("/api/tickets")
                        .header(HttpHeaders.AUTHORIZATION, bearer(token))
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "issueType", "NOT_A_REAL_TYPE",
                                "description", "Please investigate."))))
                .andExpect(status().isBadRequest())
                .andExpect(jsonPath("$.code").value("INVALID_REQUEST"));
    }

    private String registerAndGetToken(String username, String email) throws Exception {
        String response = mockMvc.perform(post("/api/auth/register")
                        .contentType(MediaType.APPLICATION_JSON)
                        .content(json(Map.of(
                                "username", username,
                                "email", email,
                                "password", "Password123!"))))
                .andExpect(status().isCreated())
                .andReturn()
                .getResponse()
                .getContentAsString();
        JsonNode body = objectMapper.readTree(response);
        return body.get("accessToken").asText();
    }

    private String json(Object value) throws Exception {
        return objectMapper.writeValueAsString(value);
    }

    private String bearer(String token) {
        return "Bearer " + token;
    }
}
