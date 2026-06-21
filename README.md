# 基于 LangGraph 的 RAG 智能客服问答系统

> **面向岗位**：AI 应用开发 / 后端开发  
> **一句话概括**：从零构建的生产级 RAG + Agent 智能客服系统，覆盖检索增强生成全链路、LangGraph 状态图编排、流式响应、限流缓存和 Docker 容器化部署。

---

## 项目概述

这是一个面向 AI 应用开发岗位的全栈智能客服项目。系统以 **Python FastAPI** 为核心，**LangChain + LangGraph** 组织 AI 管线，**FAISS** 构建本地向量索引，配备独立的 **Java Spring Boot 业务服务**（认证 + 订单 + 工单 + AI 网关）。支持 DeepSeek/OpenAI 大模型调用与本地规则兜底双模式。

### 系统架构

```
┌──────────────────────────────────────────────────────────────┐
│                         Browser                              │
└──────────────────────────┬───────────────────────────────────┘
                           │
                           ▼
┌──────────────────────────────────────────────────────────────┐
│              Java Spring Boot :8080                           │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌───────────────┐  │
│  │ JWT 认证  │ │ 订单管理  │ │ 工单系统  │ │ AI 网关 (代理) │  │
│  └──────────┘ └──────────┘ └──────────┘ └───────┬───────┘  │
│                                                  │           │
│  MySQL (business): 用户 / 订单 / 工单              │           │
└──────────────────────────────────────────────────┼───────────┘
                                                   │ POST /chat
                                                   ▼
┌──────────────────────────────────────────────────────────────┐
│              Python FastAPI :8000                             │
│  ┌──────────────────────────────────────────────────────┐   │
│  │                  RAG 检索管线                          │   │
│  │  Query Rewriting → Hybrid Search → Cross-encoder     │   │
│  │  (LLM改写)        (BM25+向量+RRF)    (精排 Top-K)    │   │
│  └──────────────────────┬───────────────────────────────┘   │
│                         ▼                                    │
│  ┌──────────────────────────────────────────────────────┐   │
│  │           LangGraph Agent 状态图                       │   │
│  │   classify → retrieve → decide → generate             │   │
│  │                          ↑          │                 │   │
│  │                          └──────────┘ (反思循环)       │   │
│  └──────────────────────┬───────────────────────────────┘   │
│                         ▼                                    │
│  ┌──────────┐ ┌──────────┐ ┌──────────┐ ┌──────────────┐  │
│  │ SSE 流式  │ │FAQ 缓存   │ │Token限流  │ │多轮对话上下文 │  │
│  └──────────┘ └──────────┘ └──────────┘ └──────────────┘  │
│                                                              │
│  MySQL (chat) + FAISS 向量索引                                │
└──────────────────────────────────────────────────────────────┘
```

---

## 核心技术栈

| 层级 | 技术 | 用途 |
|------|------|------|
| **Web 框架** | FastAPI + Starlette | REST API + SSE 流式 + 中间件链 |
| **RAG 检索** | LangChain + FAISS + HuggingFace | 向量检索 + BM25 混合检索 + Cross-encoder 重排序 |
| **Agent 编排** | LangGraph | 状态图（分类→检索→决策→生成→反思循环） |
| **LLM 调用** | LangChain-OpenAI | DeepSeek V4 Pro / OpenAI 兼容 API（同步+流式） |
| **数据层** | SQLAlchemy + MySQL + PyMySQL | ORM + 连接池 + 聊天记录持久化 |
| **限流缓存** | Token Bucket + LRU | IP 限流 + FAQ 缓存（线程安全） |
| **测试** | Pytest | 21 个测试文件、111 个测试用例 |
| **部署** | Docker + Docker Compose | 多阶段构建 + 服务编排 + 启动引导 |
| **业务服务** | Spring Boot + Spring Security + JPA | 认证授权 + 订单 + 工单 + AI 网关 |

---

## 核心功能详解

### 1. RAG 检索增强生成全链路

系统实现了业内标准的 **检索→重排序→生成** 管线，每步均可通过环境变量独立开关：

| 步骤 | 实现 | 关键决策 |
|------|------|----------|
| **① Query Rewriting** | LLM 改写用户口语化查询为更精确的检索 query | 默认关闭（额外延迟 vs 召回提升） |
| **② Hybrid Search** | FAISS 向量检索 + BM25 关键词检索并行执行 | 取 Top-K×2 候选，保证 RRF 融合池丰富 |
| **③ RRF 融合** | Reciprocal Rank Fusion（k=60）融合双路排名 | 只关心排位不关心绝对分数，天然适合异构融合 |
| **④ Cross-encoder 重排序** | `ms-marco-MiniLM-L-6-v2` 对候选精排 | 约 100MB，首次加载后常驻内存 |
| **⑤ LLM 生成** | DeepSeek V4 Pro 基于检索结果生成回答 | Prompt 含 System + History + Context 多段结构 |

**BM25 + 向量互补设计**：

| 检索方式 | 擅长 | 盲区 |
|----------|------|------|
| 向量检索（FAISS） | 语义相似、同义词、跨语言 | 精确匹配数字/ID/专有名词 |
| BM25 关键词 | 精确匹配订单号、日期、产品名 | 同义词、句式变换 |

> **面试话术**："我意识到单一检索方式有盲区，所以设计了 BM25 + 向量双路混合检索。融合算法选了 RRF 而非分数归一化，因为 BM25 和余弦相似度的分数分布完全不同，直接加权无意义——RRF 只依赖排位，天然适合异构检索融合。"

### 2. LangGraph Agent 状态图

不同于传统的线性 RAG，系统使用 LangGraph 构建了 **有分支、有循环** 的决策图：

```
                    ┌──────────┐
                    │  START   │
                    └────┬─────┘
                         ▼
           ┌─────────────────────────┐
           │   classify (问题分类)     │
           │   订单/退款/账号/技术/通用  │
           └────────────┬────────────┘
                        ▼
           ┌─────────────────────────┐
           │   retrieve (RAG 检索)    │
           │   混合检索 + 重排序       │
           └────────────┬────────────┘
                        ▼
           ┌─────────────────────────┐
           │   decide (Agent 决策)    │
           │   规则 或 LLM 结构化输出   │
           └────────────┬────────────┘
                        ▼
           ┌──────────────────────────┐
           │   generate (LLM 生成)     │
           └────────┬─────────────────┘
                    │
           ┌────────┴────────┐
           ▼                 ▼
    ┌────────────┐    ┌──────────┐
    │ 空回答/有   │    │ 有回答    │
    │ 缺失信息    │    │          │
    └──────┬─────┘    └────┬─────┘
           │               │
           ▼               ▼
      重新检索        返回给用户
   (最多3次迭代)
```

**Agent 决策两层 fallback**：
```
LLM 决策（尝试 15s 超时）
  ├─ 成功 → 返回结构化 JSON → {need_human, missing_fields}
  ├─ LLM 超时/返回非 JSON → 规则决策（关键词匹配）
  └─ 规则也失败 → 默认值（不转人工 + 空缺失字段）
```

> **面试话术**："Agent 层我做了两层 fallback——LLM 做结构化决策 > 规则引擎兜底 > 默认值兜底。LLM 决策设了 15 秒独立超时，不和全局 60 秒超时混用，防止一步慢拖垮整个请求。"

### 3. SSE 流式回答

实现了 `/chat/stream` 端点，通过 Server-Sent Events 逐 token 推送回答：

```
SSE 事件流：
  event: status   → {"type": "status", "category": "订单问题", ...}
  event: token    → {"type": "token", "content": "您"}
  event: token    → {"type": "token", "content": "好"}
  event: token    → ... (逐 token)
  event: done     → {"type": "done", "answer": "您好...", "references": [...]}
  event: error    → {"type": "error", "message": "..."}  (异常时)
```

**关键工程细节**：
- `asyncio.to_thread()` 将同步的 FAISS 检索放入线程池，不阻塞事件循环
- `asyncio.timeout()` 控制整个流的超时，首 token + 后续 token 统一预算
- LLM 流式失败时自动 fallback 到本地模板逐词输出（延时 30ms 模拟打字效果）
- 流式完成后通过 `done` 事件的完整 `answer` 覆盖前端 token 拼接，保证一致性

### 4. 工程化增强

| 功能 | 实现方案 | 核心细节 |
|------|----------|----------|
| **Token Bucket 限流** | 按 IP 的令牌桶算法 | 429 + Retry-After 头；/health、/docs 豁免；每万次请求清理空闲桶防内存泄漏 |
| **LRU FAQ 缓存** | OrderedDict + threading.RLock | 查询归一化（去空格/去重标点/截200字符）；Pydantic 反序列化校验防 schema 变更崩溃 |
| **请求追踪** | `X-Request-ID` 全链路透传 | ContextVar 协程安全；中间件顺序：限流优先，确保 429 也带 request_id |
| **多轮对话** | 最近 N 轮注入 Prompt | 双重截断（轮数 + 字符数）；DB 异常时优雅降级为空上下文 |
| **并发安全** | 线程锁 + 异步隔离 | FAQ 缓存用 RLock；同步检索用 `asyncio.to_thread`；连接池 `pool_pre_ping=True` |

> **面试话术**："限流用了令牌桶而非固定窗口，避免窗口边界瞬间放行 2 倍请求。清理策略很轻量——利用'桶满了就是空闲'的事实，不需要额外维护 last_access 时间戳。中间件顺序我特别留意了：限流放外层、request_id 放最内层，这样 429 响应也能带上 request_id 供排查。"

### 5. 双模式回答

系统设计为 **配置驱动**，所有增强功能均可通过 `.env` 独立开关：

```bash
# 完整模式：LLM + LangGraph + 混合检索 + 重排序 + 流式
OPENAI_API_KEY=sk-xxx
GRAPH_AGENT_ENABLED=true
HYBRID_SEARCH_ENABLED=true
RERANKING_ENABLED=true
STREAMING_ENABLED=true

# 离线模式：无需 API Key，全部走本地规则兜底
OPENAI_API_KEY=
GRAPH_AGENT_ENABLED=false
```

无 LLM 时系统仍然可以工作——分类用关键词匹配、决策用规则引擎、回答用模板拼接。**面试时无需依赖外部 API 可用性。**

### 6. 故障隔离设计

```
用户请求 → [FAQ缓存查] → [Agent/RAG] → [LLM]
              ↓ miss                    ↓ 超时
          继续执行               fallback 模板回答
                                         ↓
                    [DB写入] ← 异常被 try/except 包裹
                        ↓ 失败
                  日志告警，但不影响已有回答返回
```

**核心原则**：数据库是辅助功能（聊天记录），不是核心功能（回答用户）。任何辅助功能故障不得阻断核心链路。

---

## 项目结构

```
ai-customer-service-agent/          # Python AI 服务
├── app/
│   ├── main.py                     # FastAPI 入口，路由注册
│   ├── config.py                   # 环境变量配置（Pydantic Settings）
│   ├── schemas.py                  # 请求/响应 Pydantic 模型
│   ├── graph_agent.py              # LangGraph 状态图 Agent
│   ├── rag_chain.py                # RAG 主流程编排（同步）
│   ├── streaming.py                # SSE 流式回答生成器（异步）
│   ├── hybrid_search.py            # BM25+向量混合检索 + RRF 融合
│   ├── vector_store.py             # FAISS 索引构建与检索
│   ├── reranker.py                 # Cross-encoder 重排序
│   ├── query_rewriter.py           # LLM 查询改写
│   ├── classifier.py               # 问题分类（关键词规则）
│   ├── agent.py                    # Agent 业务决策（规则 + LLM 双模式）
│   ├── llm_client.py               # LLM 客户端（同步 + 异步流式）
│   ├── prompts.py                  # Prompt 模板（多段式）
│   ├── fallback_generator.py       # 无 API Key 时的本地兜底回复
│   ├── faq_cache.py                # LRU FAQ 缓存（线程安全）
│   ├── rate_limiter.py             # Token Bucket 限流中间件
│   ├── bootstrap.py                # Docker 启动引导（建表+建索引）
│   ├── database.py                 # SQLAlchemy 连接池管理
│   ├── models.py                   # ORM 数据模型
│   ├── chat_history.py             # 聊天记录 CRUD
│   ├── conversation_context.py     # 多轮对话历史加载与格式化
│   ├── middleware.py               # RequestId 中间件
│   └── request_context.py          # ContextVar 请求上下文
├── tests/                          # 21 个测试文件，111 个测试用例
├── data/knowledge_base.txt         # 60 行客服知识库
├── static/                         # 原生 HTML/CSS/JS 聊天界面
├── Dockerfile                      # 多阶段构建
├── docker-compose.yml              # app + MySQL 编排
└── pyproject.toml

java-business-service/              # Java 业务服务
├── src/main/java/.../
│   ├── auth/                       # JWT 注册/登录
│   ├── security/                   # Spring Security + JWT Filter
│   ├── order/                      # 订单管理
│   ├── ticket/                     # 工单系统
│   ├── ai/                         # AI 网关（代理 Python /chat）
│   └── common/                     # 全局异常处理 + RequestId
└── src/test/                       # 4 个集成测试类

docker-compose.yml                  # 根编排（MySQL + Java + Python）
```

---

## 快速开始

### 本地开发（仅 Python 服务）

```powershell
cd ai-customer-service-agent
python -m venv .venv
.\.venv\Scripts\activate
pip install -r requirements.txt

# 配置环境变量（可选：填入 API Key 启用 LLM）
Copy-Item .env.example .env

# 构建 FAISS 索引
python -m app.vector_store

# 启动服务
python -m uvicorn app.main:app --reload --port 8000
```

浏览器打开 http://127.0.0.1:8000 即可使用聊天界面，或访问 http://127.0.0.1:8000/docs 查看 API 文档。

### Docker 完整部署

```powershell
Copy-Item .env.example .env
Copy-Item ai-customer-service-agent\.env.example ai-customer-service-agent\.env
# 编辑 .env 填入 API Key 和数据库密码
docker compose up --build
```

访问：
- **聊天界面**：http://127.0.0.1:8000
- **Java API**：http://127.0.0.1:8080
- **API 文档**：http://127.0.0.1:8000/docs

---

## API 接口

| 方法 | 路径 | 说明 |
|------|------|------|
| `GET` | `/` | 聊天界面 |
| `GET` | `/health` | 健康检查 |
| `GET` | `/llm/status` | LLM 配置状态 |
| `POST` | `/chat` | 问答接口（一次性返回） |
| `POST` | `/chat/stream` | 问答接口（SSE 流式） |
| `GET` | `/history/{session_id}` | 聊天历史（支持 limit+offset 分页） |

---

## 测试

```powershell
# Python 测试（21个文件，111个用例）
.\.venv\Scripts\python.exe -m pytest tests/ -v

# Java 测试（4个集成测试类）
cd java-business-service
.\mvnw test
```

**测试设计原则**：所有测试网络无关（test double 替代外部 API），配置驱动（环境变量注入开关），故障注入（DB 异常、LLM 超时的降级验证）。

---

## 个人技术贡献

| 维度 | 具体内容 |
|------|----------|
| **架构设计** | 独立完成 Python AI 服务 + Java 业务服务的职责分离设计，定义了清晰的服务边界和调用链路 |
| **RAG 全链路** | 独立实现向量检索→BM25关键词→RRF融合→Cross-encoder重排序的完整检索管线，每步可独立开关 |
| **Agent 编排** | 独立使用 LangGraph 构建 4 节点状态图，实现条件路由和反思循环（空回答重检索），LLM 决策 + 规则双层 fallback |
| **流式工程** | 独立实现 SSE 流式回答，解决异步事件循环阻塞（`asyncio.to_thread`）、流超时控制、LLM 失败后的 fallback 流式切换 |
| **并发安全** | 独立实现线程安全的 Token Bucket 限流和 LRU 缓存，处理中间件顺序、空闲资源清理和协程安全 |
| **容器化** | 独立编写多阶段 Dockerfile（builder→runtime，非 root 运行）和 docker-compose 编排（healthcheck + depends_on + 启动引导） |
| **测试** | 独立编写 21 个测试文件共 111 个用例，覆盖 API、Agent、RAG、流式、缓存、限流、对话上下文 |

---

## 技术文章参考

系统实现中涉及的核心算法和设计模式：

- **RRF (Reciprocal Rank Fusion)**：Cormack et al., "Reciprocal Rank Fusion outperforms Condorcet and individual rank learning methods", SIGIR 2009
- **Cross-encoder Reranking**：Nogueira & Cho, "Passage Re-ranking with BERT", arXiv:1901.04085
- **Token Bucket 算法**：用于网络流量整形的经典算法，本系统用于 API 限流
- **LangGraph**：LangChain 团队开源的 Agent 状态图框架，支持条件边和状态持久化
