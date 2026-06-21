package com.example.customerservice.ticket;

import org.springframework.data.jpa.repository.JpaRepository;

import java.util.List;

public interface TicketRepository extends JpaRepository<SupportTicket, Long> {

    List<SupportTicket> findByOwnerUsernameOrderByCreatedAtDesc(String username);
}
