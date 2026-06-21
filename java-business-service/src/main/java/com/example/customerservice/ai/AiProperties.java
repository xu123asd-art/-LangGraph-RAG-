package com.example.customerservice.ai;

import org.springframework.boot.context.properties.ConfigurationProperties;

import java.net.URI;
import java.time.Duration;

@ConfigurationProperties(prefix = "app.ai")
public record AiProperties(URI baseUrl, Duration timeout) {

    public AiProperties {
        if (baseUrl == null || baseUrl.getScheme() == null) {
            throw new IllegalArgumentException("app.ai.base-url must be an absolute URI");
        }
        if (timeout == null || timeout.isNegative() || timeout.isZero()) {
            throw new IllegalArgumentException("app.ai.timeout must be positive");
        }
    }
}
