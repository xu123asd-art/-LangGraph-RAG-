package com.example.customerservice.order;

import com.example.customerservice.common.BusinessException;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;

@Service
public class OrderService {

    private final OrderRepository orderRepository;

    public OrderService(OrderRepository orderRepository) {
        this.orderRepository = orderRepository;
    }

    @Transactional(readOnly = true)
    public List<OrderResponse> listFor(String username) {
        return orderRepository.findByOwnerUsernameOrderByCreatedAtDesc(username)
                .stream()
                .map(OrderResponse::from)
                .toList();
    }

    @Transactional(readOnly = true)
    public OrderResponse getFor(String orderNo, String username) {
        return orderRepository.findByOrderNoAndOwnerUsername(orderNo, username)
                .map(OrderResponse::from)
                .orElseThrow(OrderService::orderNotFound);
    }

    public static BusinessException orderNotFound() {
        return new BusinessException(
                HttpStatus.NOT_FOUND,
                "ORDER_NOT_FOUND",
                "Order was not found"
        );
    }
}
