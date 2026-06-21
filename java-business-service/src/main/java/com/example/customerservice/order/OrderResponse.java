package com.example.customerservice.order;

import java.math.BigDecimal;
import java.time.Instant;

public record OrderResponse(
        String orderNo,
        BigDecimal amount,
        String status,
        Instant createdAt,
        Instant updatedAt
) {
    public static OrderResponse from(CustomerOrder order) {
        return new OrderResponse(
                order.getOrderNo(),
                order.getAmount(),
                order.getStatus().name(),
                order.getCreatedAt(),
                order.getUpdatedAt()
        );
    }
}
