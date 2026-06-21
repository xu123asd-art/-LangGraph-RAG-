package com.example.customerservice.order;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;
import java.util.Optional;

public interface OrderRepository extends JpaRepository<CustomerOrder, Long> {

    List<CustomerOrder> findByOwnerUsernameOrderByCreatedAtDesc(String username);

    Optional<CustomerOrder> findByOrderNoAndOwnerUsername(String orderNo, String username);
}
