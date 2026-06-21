package com.example.customerservice.ticket;

import jakarta.validation.constraints.NotBlank;
import jakarta.validation.constraints.NotNull;
import jakarta.validation.constraints.Size;

public record CreateTicketRequest(
        @Size(max = 64) String orderNo,
        @NotNull IssueType issueType,
        @NotBlank @Size(max = 2000) String description
) {
}
