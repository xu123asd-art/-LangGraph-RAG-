package com.example.customerservice.ticket;

import java.time.Instant;

public record TicketResponse(
        String ticketNo,
        String orderNo,
        String issueType,
        String description,
        String status,
        Instant createdAt,
        Instant updatedAt
) {
    public static TicketResponse from(SupportTicket ticket) {
        return new TicketResponse(
                ticket.getTicketNo(),
                ticket.getOrderNo(),
                ticket.getIssueType().name(),
                ticket.getDescription(),
                ticket.getStatus().name(),
                ticket.getCreatedAt(),
                ticket.getUpdatedAt()
        );
    }
}
