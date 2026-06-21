package com.example.customerservice;

import org.junit.jupiter.api.Test;
import org.springframework.boot.test.context.SpringBootTest;
import org.springframework.beans.factory.annotation.Autowired;
import org.springframework.jdbc.core.JdbcTemplate;
import org.springframework.test.context.ActiveProfiles;

import static org.assertj.core.api.Assertions.assertThat;

@ActiveProfiles("test")
@SpringBootTest(classes = CustomerServiceApplication.class)
class CustomerServiceApplicationTests {

    @Autowired
    private JdbcTemplate jdbcTemplate;

    @Test
    void contextLoads() {
    }

    @Test
    void enumFieldsUsePortableVarcharColumns() {
        var dataTypes = jdbcTemplate.queryForList("""
                SELECT DATA_TYPE
                FROM INFORMATION_SCHEMA.COLUMNS
                WHERE (TABLE_NAME = 'APP_USERS' AND COLUMN_NAME = 'ROLE')
                   OR (TABLE_NAME = 'CUSTOMER_ORDERS' AND COLUMN_NAME = 'STATUS')
                   OR (TABLE_NAME = 'SUPPORT_TICKETS' AND COLUMN_NAME IN ('ISSUE_TYPE', 'STATUS'))
                """, String.class);

        assertThat(dataTypes)
                .hasSize(4)
                .containsOnly("CHARACTER VARYING");
    }
}
