# Stabilize June 20 Upgrade Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans and test-driven-development. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Repair the June 20 RAG, streaming, LangGraph, concurrency, and Docker integrations so the default application and complete test suite work without network-dependent tests.

**Architecture:** Preserve the existing modules, align their public function contracts, pass `Settings` explicitly through every optional pipeline, and keep external model calls behind deterministic test doubles. Bootstrap MySQL tables and the FAISS index before the container starts serving traffic.

**Tech Stack:** Python 3.11, FastAPI, LangChain, LangGraph, SQLAlchemy, FAISS, pytest, Docker Compose.

---

### Task 1: Repair the synchronous RAG contracts

**Files:** `app/rag_chain.py`, `app/llm_client.py`, `tests/test_rag_chain.py`, `tests/test_llm_client.py`

- [ ] Add regression tests proving a settings-aware retriever and LLM timeout are accepted.
- [ ] Run the tests and confirm the current `TypeError` failures.
- [ ] Align the wrapper signatures and use the provider timeout instead of a blocking executor guard.
- [ ] Run the focused tests.

### Task 2: Repair streaming and persistence

**Files:** `app/streaming.py`, `app/main.py`, `tests/test_streaming.py`, `tests/test_api.py`

- [ ] Add tests for async LLM chunks, settings-aware retrieval, and stream completion persistence.
- [ ] Confirm the tests fail against the current implementation.
- [ ] Replace invalid `asyncio.wait_for` iteration, isolate synchronous retrieval with `asyncio.to_thread`, and persist the final `done` payload.
- [ ] Run focused streaming and API tests.

### Task 3: Repair LangGraph and recent history

**Files:** `app/graph_agent.py`, `app/conversation_context.py`, `app/main.py`, `tests/test_graph_agent.py`, `tests/test_conversation_context.py`

- [ ] Add tests proving injected settings are honored, `/chat` enables the configured graph, and only the newest turns are loaded.
- [ ] Confirm failures.
- [ ] Carry `Settings` through graph state, increment iterations, connect the API flag, and use `load_recent_conversation`.
- [ ] Run focused tests without network/model access.

### Task 4: Honor configuration and concurrency guarantees

**Files:** `app/config.py`, `app/hybrid_search.py`, `app/faq_cache.py`, `app/rate_limiter.py`, `app/main.py`, corresponding tests.

- [ ] Add tests for weighted RRF, disabled streaming route, request IDs on 429 responses, and concurrent cache/bucket access.
- [ ] Confirm failures.
- [ ] Apply configured weights, register routes conditionally, reorder middleware, and protect shared dictionaries with locks.
- [ ] Run focused tests.

### Task 5: Make first-run Docker startup self-contained

**Files:** `app/bootstrap.py`, `Dockerfile`, `docker-compose.yml`, `.env.example`, `tests/test_bootstrap.py`

- [ ] Test that bootstrap creates tables and builds only a missing vector index.
- [ ] Confirm failure before creating the module.
- [ ] Add bootstrap, remove unused PDM installation, use a non-root database user, and require explicit database passwords.
- [ ] Validate the bootstrap tests and statically inspect Compose because Docker is unavailable locally.

### Task 6: Verification and documentation

**Files:** `README.md`, `requirements.txt`, `pyproject.toml`

- [ ] Correct feature claims and test counts.
- [ ] Run `compileall`, `pip check`, and the complete pytest suite.
- [ ] Record any remaining environment-only limitations.
