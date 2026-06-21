# Java Business Service Implementation Plan

**Goal:** Add an independent Spring Boot service for business capabilities while keeping Python responsible for RAG, Agent, FAISS, and LLM orchestration.

**Architecture:** The browser or an upstream gateway calls the Java service. Java authenticates users, owns transactional business data, and proxies AI chat requests to FastAPI. Java stores users, orders, and support tickets in MySQL; Python keeps chat history and AI retrieval data in its existing stores.

**Technology:** Java 21 target, Spring Boot, Spring MVC, Spring Security, Spring Data JPA, JWT, MySQL, H2, Maven Wrapper, JUnit 5, MockMvc.

---

## 1. Project scaffold

- Create `java-business-service` as a sibling of the Python service.
- Add Maven Wrapper because Maven is not installed globally.
- Add a Spring context smoke test before the application class.
- Configure production-style MySQL settings through environment variables and a local H2 profile.

## 2. Authentication and authorization

- Model a unique user with BCrypt password storage and role information.
- Implement `POST /api/auth/register` and `POST /api/auth/login`.
- Issue signed JWT access tokens and validate bearer tokens with a stateless security filter chain.
- Permit authentication and health endpoints; protect all business and AI endpoints.
- Test successful registration/login, duplicate usernames, invalid credentials, and protected routes.

## 3. Order domain

- Model orders with a business order number, owner, amount, status, and timestamps.
- Implement `GET /api/orders` and `GET /api/orders/{orderNo}`.
- Enforce ownership in repository queries so users cannot read another user's orders.
- Seed local demo orders only in the `local` profile.

## 4. Support ticket domain

- Model support tickets linked to a user and optionally an order number.
- Implement `POST /api/tickets` and `GET /api/tickets`.
- Validate issue type and description, initialize status as `OPEN`, and return stable DTOs.
- Test validation and per-user data isolation.

## 5. AI gateway

- Implement `POST /api/ai/chat` as an authenticated proxy to Python `POST /chat`.
- Preserve `session_id`, message content, and `X-Request-ID`; do not forward passwords or JWTs to Python.
- Convert Python availability/time-out failures into a stable `503` business error.
- Test request mapping, response mapping, request ID propagation, and failure behavior with a mock HTTP server.

## 6. Operations and documentation

- Add health checks, Dockerfile, `.dockerignore`, and environment examples.
- Add a root Compose file that can run MySQL, Python AI service, and Java business service together without merging their responsibilities.
- Document startup commands, endpoint examples, service boundaries, and interview talking points.
- Run Java unit/integration tests and the existing Python regression suite.
