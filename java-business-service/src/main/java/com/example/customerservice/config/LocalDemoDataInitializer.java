package com.example.customerservice.config;

import com.example.customerservice.order.CustomerOrder;
import com.example.customerservice.order.OrderRepository;
import com.example.customerservice.order.OrderStatus;
import com.example.customerservice.user.AppUser;
import com.example.customerservice.user.UserRepository;
import com.example.customerservice.user.UserRole;
import org.springframework.boot.ApplicationArguments;
import org.springframework.boot.ApplicationRunner;
import org.springframework.context.annotation.Profile;
import org.springframework.security.crypto.password.PasswordEncoder;
import org.springframework.stereotype.Component;
import org.springframework.transaction.annotation.Transactional;

import java.math.BigDecimal;

@Component
@Profile("local")
public class LocalDemoDataInitializer implements ApplicationRunner {

    private final UserRepository userRepository;
    private final OrderRepository orderRepository;
    private final PasswordEncoder passwordEncoder;

    public LocalDemoDataInitializer(
            UserRepository userRepository,
            OrderRepository orderRepository,
            PasswordEncoder passwordEncoder
    ) {
        this.userRepository = userRepository;
        this.orderRepository = orderRepository;
        this.passwordEncoder = passwordEncoder;
    }

    @Override
    @Transactional
    public void run(ApplicationArguments args) {
        if (userRepository.existsByUsername("demo")) {
            return;
        }

        AppUser user = userRepository.save(new AppUser(
                "demo",
                "demo@example.com",
                passwordEncoder.encode("DemoPassword123!"),
                UserRole.USER
        ));
        orderRepository.save(new CustomerOrder(
                "ORD-DEMO-001",
                user,
                new BigDecimal("199.00"),
                OrderStatus.PAID
        ));
    }
}
