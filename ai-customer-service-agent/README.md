# 基于 LangChain 的 RAG 与 Agent 智能客服问答系统

这是一个面向 AI 应用开发岗位的智能客服问答项目。系统使用 FastAPI 提供 Web 服务，使用 LangChain 组织 RAG 流程，使用 FAISS 构建本地向量索引，并通过 Agent 决策判断问题分类、缺失信息和是否需要转人工。

项目支持双模式回答：

- 有 `OPENAI_API_KEY`：调用 OpenAI 兼容大模型生成回答
- 无 `OPENAI_API_KEY`：使用本地规则模板兜底回答，保证项目可离线演示

## 技术栈

- Python 3.11
- FastAPI
- LangChain
- FAISS
- HuggingFace Embeddings
- Pydantic
- SQLAlchemy
- MySQL / PyMySQL
- 原生 HTML / CSS / JavaScript
- unittest

## 核心功能

- 智能客服网页聊天界面
- `/chat` 问答接口
- 问题分类：订单、退款、账号、技术、通用
- Agent 决策：判断是否转人工、是否缺少关键信息
- RAG 检索：从本地知识库检索相关客服知识
- FAISS 本地向量索引
- Prompt 构造
- 大模型调用与本地兜底
- MySQL 聊天记录持久化
- `session_id` 会话追踪
- 历史记录查询 `/history/{session_id}`
- 历史记录 `limit + offset` 分页
- 数据库写入失败时不阻塞核心问答链路
- 请求耗时日志，便于后续性能分析
- `request_id` 请求追踪
- 响应头返回 `X-Request-ID`
- 自动接口文档 `/docs`
- 健康检查 `/health`

## 第二阶段完成内容

第二阶段的目标是把第一阶段的本地 Demo 升级成更接近真实业务系统的后端服务。当前已经完成：

- 接入 OpenAI-compatible 大模型服务，可配置 DeepSeek、OpenAI 或其他兼容接口
- 保留本地兜底回复逻辑，没有 API Key 时仍可离线演示
- 使用 FAISS 保存本地知识库向量索引
- 使用 SQLAlchemy ORM 管理 MySQL 数据表
- 使用数据库连接池提升并发请求下的连接复用能力
- 为每次对话生成或复用 `session_id`
- 将用户问题、AI 回答、问题分类、是否转人工、缺失字段、参考知识片段写入 MySQL
- 提供 `/history/{session_id}` 查询会话历史记录
- 为历史记录接口增加 `limit` 和 `offset`，支持分页查询
- 对聊天记录写入做异常隔离，数据库保存失败不会影响用户获得 AI 回复
- 为 `/chat` 增加请求耗时日志，便于定位 RAG、LLM 或数据库性能瓶颈

面试介绍时可以概括为：

> 第一阶段实现了 RAG + Agent 的核心问答能力；第二阶段重点补齐真实模型接入和数据持久化。我使用 SQLAlchemy + MySQL 保存聊天记录，用 `session_id` 追踪会话，并对数据库写入做异常隔离，保证 MySQL 短暂异常时不影响核心问答链路。同时接口记录请求耗时，为后续高并发和性能优化提供依据。

## 工程化升级内容

这一阶段的目标是将系统从 Demo 升级为具备完整工程链路的智能客服项目。当前已经完成：

### 多轮对话上下文
- 前端保存 `session_id`，后续请求自动带回
- 后端加载最近 N 轮对话历史（可配置轮数和字符数上限）
- 对话历史注入 LLM Prompt，使模型能理解上下文
- 数据库异常时不影响核心问答链路

### 流式回答 (SSE)
- 新增 `/chat/stream` 端点，基于 Server-Sent Events
- LLM 使用 `astream()` 逐 token 流式输出
- 无 LLM 时 fallback 逐词输出模拟打字效果
- 流式回答完成后写入 MySQL，参与后续多轮上下文
- 前端自动检测 `ReadableStream` 支持，不支持时降级为一次性返回
- SSE 事件类型：`status`、`token`、`done`、`error`

### RAG 检索增强
- **Query Rewriting**：可选地用 LLM 改写查询以提升检索质量（默认关闭）
- **Hybrid Search**：BM25 关键词 + FAISS 向量混合检索，使用 Reciprocal Rank Fusion 融合排序
- **Cross-encoder Reranking**：使用 sentence-transformers cross-encoder 对候选文档重排序
- BM25 与向量检索权重可配置，配置会贯穿完整检索链路
- 每步均可通过配置独立开关，离线模式仍可使用基础向量检索

### Agent 升级到 LangGraph
- 使用 LangGraph 构建状态图：classify → retrieve → decide → generate
- 空回答时可按最大迭代次数重新检索和生成
- 当 `llm_agent_enabled=True` 时使用 LLM 做结构化决策
- 默认关闭，可回退到原有线性 pipeline

### 缓存与限流
- **FAQ 缓存**：基于问题归一化的 LRU 内存缓存，可配置大小
- **速率限制**：令牌桶算法，按 IP 限流，返回 429 + Retry-After
- `/health`、`/docs`、`/static` 路由豁免
- 均为配置驱动的可选功能

### Docker 支持
- 多阶段 `Dockerfile`（builder + runtime），非 root 用户运行
- `docker-compose.yml`：app + MySQL
- 容器启动时自动创建数据库表，并在缺失时构建 FAISS 索引
- 应用使用独立 MySQL 用户，数据库密码必须显式配置
- `.dockerignore` 排除 venv、cache、存储数据

### 代码清理
- 删除废弃的 `retriever.py`（语法错误占位代码）和 `response_generator.py`（旧版重复）
- 创建 `pyproject.toml` 现代化 Python 包管理
- 知识库从 ~10 行扩展至 ~60 行，覆盖五大场景
- 当前共有 21 个测试文件、111 个测试用例

面试介绍时可以概括为：

> 工程化升级阶段实现了 session 级多轮上下文和 SSE 流式回答。RAG 检索引入 BM25 与向量混合检索，并用 cross-encoder 对候选结果重排序。Agent 层使用 LangGraph 组织分类、检索、决策和生成节点。系统还加入线程安全缓存、按 IP 限流、请求追踪和 Docker 启动引导，各项增强能力均可通过配置控制。

## 项目结构

```text
ai-customer-service-agent/
├─ app/
│  ├─ main.py                  # FastAPI 应用入口
│  ├─ bootstrap.py             # Docker 首次启动：建表与构建索引
│  ├─ config.py                # 环境变量和路径配置
│  ├─ schemas.py               # 请求/响应数据结构
│  ├─ request_context.py       # 请求级上下文，保存 request_id
│  ├─ middleware.py            # request_id 中间件
│  ├─ database.py              # SQLAlchemy 数据库连接与会话管理
│  ├─ models.py                # MySQL ORM 数据模型
│  ├─ chat_history.py          # 聊天记录保存与查询
│  ├─ conversation_context.py  # 多轮对话历史加载与格式化
│  ├─ llm_client.py            # OpenAI-compatible 大模型客户端（含流式）
│  ├─ classifier.py            # 问题分类
│  ├─ agent.py                 # Agent 业务决策（规则）
│  ├─ graph_agent.py           # LangGraph Agent 状态图
│  ├─ vector_store.py          # FAISS 向量索引构建与检索
│  ├─ hybrid_search.py         # BM25+向量混合检索
│  ├─ query_rewriter.py        # LLM 查询改写
│  ├─ reranker.py              # Cross-encoder 重排序
│  ├─ rag_chain.py             # RAG + Agent 主流程
│  ├─ streaming.py             # SSE 流式回答
│  ├─ faq_cache.py             # FAQ LRU 缓存
│  ├─ rate_limiter.py          # 令牌桶限流中间件
│  ├─ prompts.py               # 大模型 Prompt 模板
│  └─ fallback_generator.py    # 无 API Key 时的本地兜底回复
├─ data/
│  └─ knowledge_base.txt       # 客服知识库
├─ static/
│  ├─ index.html               # 网页聊天界面
│  ├─ style.css
│  └─ app.js
├─ tests/                      # 21 个测试文件，111 个测试用例
├─ Dockerfile
├─ docker-compose.yml
├─ .dockerignore
├─ pyproject.toml
├─ requirements.txt
├─ .env.example
└─ README.md
```

## 常用接口

### 问答接口

```http
POST /chat
Content-Type: application/json

{
  "session_id": "optional-session-id",
  "question": "我的订单付款后没有显示，怎么办？"
}
```

如果不传 `session_id`，后端会自动生成一个新的会话 ID。

响应头会包含：

```http
X-Request-ID: 6f8d6d0a5c7d4e6fa1c9c41b8c98a123
```

如果请求时传入 `X-Request-ID`，后端会复用该值并原样返回。

### 历史记录接口

```http
GET /history/{session_id}?limit=20&offset=0
```

`limit` 控制返回条数，`offset` 控制从第几条开始查询，适合前端实现分页或“加载更多”。

## 本地测试

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -p "test_*.py" -v
```

## Docker 启动

在 `.env` 中配置 `MYSQL_ROOT_PASSWORD`、`MYSQL_PASSWORD`、`MYSQL_USER` 以及模型服务参数，然后运行：

```powershell
docker compose up --build
```

容器启动时会先运行 `python -m app.bootstrap`。它会创建 MySQL 表，并在持久化目录中缺少 `index.faiss` 或 `index.pkl` 时自动构建知识库索引。
