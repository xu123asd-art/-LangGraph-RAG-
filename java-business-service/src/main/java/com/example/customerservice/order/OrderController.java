package com.example.customerservice.order;

import org.springframework.web.bind.annotation.GetMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RequestMapping;
import org.springframework.web.bind.annotation.RestController;

import java.security.Principal;
import java.util.List;

@RestController
@RequestMapping("/api/orders")
public class OrderController {

    private final OrderService orderService;

    public OrderController(OrderService orderService) {
        this.orderService = orderService;
    }

    @GetMapping
    List<OrderResponse> list(Principal principal) {
        return orderService.listFor(principal.getName());
    }

    @GetMapping("/{orderNo}")
    OrderResponse get(@PathVariable String orderNo, Principal principal) {
        return orderService.getFor(orderNo, principal.getName());
    }
}
