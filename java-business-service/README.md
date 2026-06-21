# Java Business Service

Spring Boot 业务后端，负责智能客服系统中的传统企业业务能力。AI 推理仍由 Python 服务负责，两者通过 HTTP JSON 接口协作。

## 服务边界

Java 负责：

- 用户注册、登录和 BCrypt 密码哈希
- JWT 签发、校验和无状态鉴权
- 用户订单查询及数据权限隔离
- 客服工单创建和查询
- 调用 Python `/chat` 的 AI 网关
- MySQL 事务数据、Flyway 迁移和连接池
- 请求 ID、健康检查和统一错误响应

Python 负责：

- LangChain RAG 管线
- LangGraph Agent 决策
- FAISS 向量检索和混合检索
- LLM 调用、流式生成和聊天上下文

## 本地启动

项目自带 Maven Wrapper，不需要全局安装 Maven。当前编译目标为 Java 21。

```powershell
cd java-business-service
.\mvnw.cmd test
.\mvnw.cmd spring-boot:run "-Dspring-boot.run.profiles=local"
```

本地配置使用 H2 内存数据库，并自动创建演示数据：

- 用户名：`demo`
- 密码：`DemoPassword123!`
- 订单号：`ORD-DEMO-001`

服务地址：`http://127.0.0.1:8080`

健康检查：

```powershell
Invoke-RestMethod http://127.0.0.1:8080/actuator/health
```

## MySQL 启动

先创建数据库：

```sql
CREATE DATABASE customer_service_business
    CHARACTER SET utf8mb4
    COLLATE utf8mb4_unicode_ci;
```

复制 `.env.example` 中的变量到系统环境或 IDE 启动配置，然后运行：

```powershell
$env:DATABASE_PASSWORD = "your-password"
$env:JWT_SECRET = "a-random-secret-with-at-least-32-bytes"
.\mvnw.cmd spring-boot:run
```

生产配置使用 Flyway 执行 `V1__create_business_tables.sql`，JPA 使用 `ddl-auto=validate` 校验实体与表结构，不在生产环境自动改表。

## API

公开接口：

| Method | Path | Purpose |
|---|---|---|
| POST | `/api/auth/register` | 注册并返回 JWT |
| POST | `/api/auth/login` | 登录并返回 JWT |
| GET | `/actuator/health` | 健康检查 |

需要 `Authorization: Bearer <token>`：

| Method | Path | Purpose |
|---|---|---|
| GET | `/api/orders` | 查询当前用户订单 |
| GET | `/api/orders/{orderNo}` | 查询当前用户指定订单 |
| POST | `/api/tickets` | 创建人工客服工单 |
| GET | `/api/tickets` | 查询当前用户工单 |
| POST | `/api/ai/chat` | 通过 Java 网关调用 Python RAG |

登录示例：

```powershell
$login = Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8080/api/auth/login `
  -ContentType "application/json" `
  -Body '{"username":"demo","password":"DemoPassword123!"}'

$headers = @{ Authorization = "Bearer $($login.accessToken)" }
Invoke-RestMethod http://127.0.0.1:8080/api/orders -Headers $headers
```

AI 网关示例：

```powershell
Invoke-RestMethod `
  -Method Post `
  -Uri http://127.0.0.1:8080/api/ai/chat `
  -Headers $headers `
  -ContentType "application/json" `
  -Body '{"question":"我的订单付款后没有显示，怎么办？","sessionId":"demo-session"}'
```

## 面试说明要点

1. **职责拆分**：Java 管理强事务业务和认证，Python 管理变化更快的 AI 编排，避免用一种语言承担所有问题。
2. **越权防护**：订单和工单查询在 Repository SQL 条件中同时限制 `username`，而不是查询后再判断。
3. **无状态鉴权**：Spring Security 不创建 Session，每次请求校验 Bearer JWT，适合多实例水平扩容。
4. **密码安全**：数据库只保存 BCrypt 哈希，JWT 密钥由环境变量注入，不写入仓库。
5. **数据库演进**：Flyway 保存可审计的版本化 SQL；Hibernate 在生产只做 schema validate。
6. **服务降级**：Python 超时或返回错误时，Java 返回稳定的 `503 AI_SERVICE_UNAVAILABLE`，不暴露上游异常细节。
7. **链路追踪**：Java 生成或复用 `X-Request-ID` 并传给 Python，可串联两端日志。
8. **高并发基础**：无状态 API、HikariCP 连接池、Tomcat 线程配置和服务拆分为后续水平扩容提供基础。

## 测试

```powershell
.\mvnw.cmd test
```

测试使用 H2，不依赖本机 MySQL；AI 网关测试会启动随机端口的本地 HTTP Stub，不会调用真实模型服务。
