# RAG + Agent 智能客服系统

该工作区现在包含两个职责独立的后端：

- `java-business-service`：认证、订单、工单、业务数据权限和 AI 网关。
- `ai-customer-service-agent`：FastAPI、LangChain、LangGraph、RAG、FAISS、LLM 和聊天记录。

调用链路：

```text
Browser -> Spring Boot :8080 -> FastAPI :8000 -> RAG / Agent / LLM
                  |                |
                  v                v
          business MySQL     chat MySQL + FAISS
```

本地开发可分别启动两个服务。完整容器环境先复制根目录和 Python 子项目的环境变量模板，然后运行：

```powershell
Copy-Item .env.example .env
Copy-Item ai-customer-service-agent\.env.example ai-customer-service-agent\.env
docker compose up --build
```

Java API 地址为 `http://127.0.0.1:8080`，Python API 地址为 `http://127.0.0.1:8000`。
