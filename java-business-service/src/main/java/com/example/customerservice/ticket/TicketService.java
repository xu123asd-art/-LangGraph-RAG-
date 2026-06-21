package com.example.customerservice.ticket;

import com.example.customerservice.common.BusinessException;
import com.example.customerservice.order.OrderRepository;
import com.example.customerservice.order.OrderService;
import com.example.customerservice.user.AppUser;
import com.example.customerservice.user.UserRepository;
import org.springframework.http.HttpStatus;
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

import java.util.List;
import java.util.UUID;

@Service
public class TicketService {

    private final TicketRepository ticketRepository;
    private final OrderRepository orderRepository;
    private final UserRepository userRepository;

    public TicketService(
            TicketRepository ticketRepository,
            OrderRepository orderRepository,
            UserRepository userRepository
    ) {
        this.ticketRepository = ticketRepository;
        this.orderRepository = orderRepository;
        this.userRepository = userRepository;
    }

    @Transactional
    public TicketResponse create(CreateTicketRequest request, String username) {
        AppUser owner = userRepository.findByUsername(username)
                .orElseThrow(() -> new BusinessException(
                        HttpStatus.UNAUTHORIZED,
                        "UNAUTHORIZED",
                        "Authenticated user no longer exists"
                ));

        String orderNo = normalizeOrderNo(request.orderNo());
        if (orderNo != null
                && orderRepository.findByOrderNoAndOwnerUsername(orderNo, username).isEmpty()) {
            throw OrderService.orderNotFound();
        }

        SupportTicket ticket = ticketRepository.save(new SupportTicket(
                generateTicketNo(),
                owner,
                orderNo,
                request.issueType(),
                request.description().trim()
        ));
        return TicketResponse.from(ticket);
    }

    @Transactional(readOnly = true)
    public List<TicketResponse> listFor(String username) {
        return ticketRepository.findByOwnerUsernameOrderByCreatedAtDesc(username)
                .stream()
                .map(TicketResponse::from)
                .toList();
    }

    private String normalizeOrderNo(String orderNo) {
        if (orderNo == null || orderNo.isBlank()) {
            return null;
        }
        return orderNo.trim();
    }

    private String generateTicketNo() {
        String suffix = UUID.randomUUID().toString().replace("-", "")
                .substring(0, 12)
                .toUpperCase();
        return "TKT-" + suffix;
    }
}
