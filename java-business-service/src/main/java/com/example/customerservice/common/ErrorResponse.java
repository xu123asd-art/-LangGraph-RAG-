package com.example.customerservice.common;

import java.time.Instant;
import java.util.Map;

public record ErrorResponse(
        Instant timestamp,
        String code,
        String message,
        Map<String, String> details
) {
    public static ErrorResponse of(String code, String message) {
        return new ErrorResponse(Instant.now(), code, message, Map.of());
    }
}
