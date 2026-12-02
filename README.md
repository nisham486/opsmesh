# OpsMesh — Intelligent Multi-System Integration & Autonomous Workflow Platform

> **Connect enterprise systems, ingest real-time webhooks, orchestrate multi-step workflows visually, and govern AI-assisted operational decisions with human-in-the-loop approvals.**

---

## 1. Project Title & Tagline

**OpsMesh** — *Intelligent Multi-System Integration & Autonomous Workflow Platform*

## 2. Project Overview

OpsMesh is a full-stack enterprise integration and workflow automation platform designed to demonstrate how disparate business applications (CRM, Order Management, Inventory, Customer Support, Email, and external REST APIs) communicate, exchange structured payloads, and execute controlled operational workflows through APIs, webhooks, an asynchronous DAG orchestration engine, and a LangGraph-powered AI Operations Agent.

## 3. Problem Statement

Modern operations teams rely on fragmented SaaS tools that do not share state cleanly. Manual triage of customer refunds, inventory replenishment, and SLA escalations leads to high operational latency, human error, and unverified autonomous actions. Teams need a unified control plane that combines deterministic API orchestration, AI-assisted classification, and strict human-approval guardrails.

## 4. Project Objectives

- Connect multiple enterprise systems behind a unified Integration Hub with encrypted credential storage.
- Ingest, verify (HMAC-SHA256), and deduplicate (idempotency keys) external webhook events.
- Provide a drag-and-drop Visual Workflow Builder backed by a real DAG execution engine.
- Interpret unstructured business requests via a controlled LangGraph AI Operations Agent with read-only tool calling and Pydantic validation.
- Enforce mandatory human-in-the-loop approval gates for sensitive or high-value operations.
- Track every execution step, failure, retry, and API request in real-time observability dashboards without fabricated metrics.

## 5. Key Features

- **Integration Hub:** Manage CRM, Inventory, Support, Orders, Email, and External REST API connectors. Includes credential encryption (Fernet), connection testing, disconnect/reconnect controls, and explicit `LOCAL MOCK` vs `LIVE HTTP` labeling.
- **Visual Workflow Builder:** Interactive `@xyflow/react` canvas supporting 9 node types (`trigger`, `ai_classification`, `database_lookup`, `api_request`, `condition`, `data_transformation`, `approval`, `notification`, `end`), conditional branching, saving, and live execution status indicators.
- **AI Operations Agent:** LangGraph state machine (`classify_and_extract` -> `lookup_context` -> `recommend_and_guard`) supporting OpenAI, Anthropic, or deterministic `local_heuristic` fallback.
- **API Orchestration Engine:** FastAPI + SQLAlchemy + Celery/Redis DAG runner with timeouts, retries, context propagation, and pause/resume around approval gates.
- **Webhook Event Center:** Per-integration endpoints (`POST /api/webhooks/{integration}`), HMAC-SHA256 signature verification, idempotency deduplication, and delivery logs.
- **Human Approval Center:** Centralized queue of paused high-risk actions with full workflow context, AI recommendations, operator notes, and approve/reject audit trail.
- **Execution History & Monitoring:** Step-by-step execution inspector, retry controls, API latency/error-rate telemetry, and filterable API audit logs.

## 6. Real-World Use Cases

1. **Enterprise Customer Refund & Order Resolution:** Ingest refund request -> AI classifies intent & extracts order ID/amount -> CRM & Order lookup -> Condition (`amount >= $100`) -> Human Approval Gate -> Refund API execution -> Customer email notification.
2. **Automated Inventory Replenishment:** Low-stock webhook -> Warehouse SKU lookup -> PO payload transformation -> Manager approval -> Supplier notification.
3. **Priority SLA Incident Escalation:** Critical support ticket -> Enterprise tier verification -> P1 ticket creation -> Manager approval for SLA credit.

## 7. Architecture Diagram

```mermaid
flowchart LR
    UI["React + TypeScript + React Flow UI"] -->|REST / JWT| API["FastAPI Orchestration API"]
    EXT["External Systems & Webhooks"] -->|POST /api/webhooks/:slug| API
    API -->|Persist State| DB[("PostgreSQL / SQLite")]
    API -->|Enqueue Tasks| REDIS[("Redis Broker")]
    REDIS --> WORKER["Celery Async Worker"]
    WORKER --> ENGINE["DAG Orchestration Engine"]
    ENGINE --> AGENT["LangGraph AI Operations Agent"]
    ENGINE --> CONN["Connectors (Live HTTP & Local Mock)"]
    ENGINE -->|Pause on Sensitive Action| APPROVAL["Human Approval Center"]
    APPROVAL -->|Approve & Resume| ENGINE
```

## 8. Workflow Execution Architecture

1. Trigger arrives via UI (`POST /api/workflows/{id}/execute`) or Webhook (`POST /api/webhooks/{slug}`).
2. Orchestrator creates a `WorkflowExecution` row and traverses the DAG from the `trigger` node.
3. Each node executes within `workflow.timeout_seconds` and retries up to `workflow.max_retries`.
4. `condition` nodes evaluate safe field/operator/value rules and route along `true` or `false` edges.
5. `approval` nodes pause execution (`waiting_approval`), create an `ApprovalRequest`, and wait until an operator approves (`resume_from_node_key`) or rejects.

## 9. Technology Stack

| Layer | Technologies |
| :--- | :--- |
| **Frontend** | React 18, TypeScript, Vite, Tailwind CSS, Framer Motion, `@xyflow/react`, Recharts, TanStack Query, Lucide Icons |
| **Backend** | Python, FastAPI, Pydantic v2, SQLAlchemy (Async), PyJWT, Cryptography (Fernet), Passlib/Bcrypt, HTTPX |
| **AI & Agents** | LangGraph (`StateGraph`), LangChain Core/OpenAI/Anthropic, Structured JSON Output |
| **Data & Queue** | PostgreSQL 16 (SQLite supported for zero-config local dev), Redis 7, Celery 5 |
| **DevOps & CI** | Docker, Docker Compose, Nginx, GitHub Actions, Pytest, Vitest & React Testing Library |

## 10. Integration Architecture

- **Live HTTP Connector (`connector_mode="live_http"`):** Executes real outbound HTTP requests via `httpx.AsyncClient` with `api_key`, `bearer`, or `oauth2` headers.
- **Local Mock Connectors (`connector_mode="mock"`):** Simulates realistic CRM, Inventory, Support, Orders, and Email API contracts locally. Every mock response and UI card is explicitly labeled `LOCAL MOCK`.

## 11. AI Agent Architecture

The LangGraph agent runs a 3-node controlled pipeline:
1. `classify_and_extract`: Extracts intent, confidence, email, order ID, SKU, amount, and urgency using the configured LLM provider or `local_heuristic`.
2. `lookup_context`: Calls strictly read-only, permission-scoped tools (`lookup_crm_customer`, `lookup_order`, `check_inventory`).
3. `recommend_and_guard`: Computes risk level (`low`/`medium`/`high`/`critical`) and enforces `requires_human_approval=True` for sensitive operations.

## 12. Database Schema Overview

Relational tables defined in `backend/app/models/models.py`:
- `users` — Operator accounts and RBAC roles (`admin`, `operator`, `viewer`).
- `integrations` — Connector metadata, mode, status, and Fernet-encrypted credentials.
- `workflows`, `workflow_nodes`, `workflow_connections` — Versioned workflow DAG definitions.
- `workflow_executions`, `execution_steps` — Execution state, context JSON, timings, and node-level outputs.
- `webhook_events` — Inbound webhook payloads, HMAC status, and unique `idempotency_key`.
- `approval_requests` — Human-in-the-loop gate records, AI recommendations, and operator audit decisions.
- `api_logs`, `system_alerts` — Real-time API telemetry and failure alerts.

## 13. Complete Folder Structure

```text
OPSSMESH/
├── .env.example
├── .gitignore
├── LICENSE
├── README.md
├── docker-compose.yml
├── .github/workflows/ci.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   ├── app/
│   │   ├── main.py
│   │   ├── core/          # config.py, database.py, security.py, rate_limit.py
│   │   ├── models/        # models.py (11 SQLAlchemy tables)
│   │   ├── schemas/       # schemas.py (Pydantic v2 contracts)
│   │   ├── services/      # connectors.py, ai_agent.py, orchestrator.py, seed.py
│   │   ├── workers/       # celery_app.py, tasks.py
│   │   └── api/routes/    # health, auth, integrations, workflows, executions, webhooks, agent, approvals, monitoring
│   └── tests/             # conftest.py, test_opsmesh_e2e.py
└── frontend/
    ├── Dockerfile
    ├── nginx.conf
    ├── package.json
    ├── vite.config.ts
    └── src/
        ├── App.tsx
        ├── api/client.ts
        ├── types/index.ts
        ├── components/ui/Badges.tsx
        ├── pages/         # Overview, Integrations, WorkflowBuilder, Agent, Webhooks, Approvals, Executions, Monitoring, Settings
        └── test/          # setup.ts, App.test.tsx
```

## 14. Prerequisites

- **Python** 3.11+
- **Node.js** 20+ and **npm** 10+
- **Docker & Docker Compose** (optional, for containerized PostgreSQL + Redis + Celery stack)

## 15. Installation Instructions

```bash
git clone <your-repo-url> opsmesh
cd opsmesh
cp .env.example .env
```

## 16. Environment Variable Configuration

Edit `.env` (copied from `.env.example`):
- `SECRET_KEY`: Random 32+ character string for JWT signing and credential encryption.
- `DATABASE_URL`: PostgreSQL (`postgresql+asyncpg://...`) or SQLite (`sqlite+aiosqlite:///./opsmesh.db`) for local dev.
- `CELERY_TASK_ALWAYS_EAGER`: Set `true` when running without a local Redis server, or `false` with Redis + Celery worker.
- `LLM_PROVIDER`: `local_heuristic`, `openai`, or `anthropic`.

## 17. PostgreSQL Setup

For local PostgreSQL (or use `docker-compose.yml` which provisions it automatically):
```bash
createdb opsmesh
```
Update `DATABASE_URL` and `SYNC_DATABASE_URL` in `.env` to point to your PostgreSQL instance. Tables and seed data are created automatically on FastAPI startup.

## 18. Redis Setup

Start Redis locally or via Docker (`docker compose up -d redis`), and set `CELERY_TASK_ALWAYS_EAGER=false` in `.env`.

## 19. Backend Installation

```bash
cd backend
python -m venv .venv
# Windows: .venv\Scripts\activate
# macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
```

## 20. Frontend Installation

```bash
cd frontend
npm install
```

## 21. Docker Setup

Run the full production-like stack (PostgreSQL, Redis, FastAPI, Celery Worker, React/Nginx):
```bash
docker compose up --build
```
- Frontend: `http://localhost:3000`
- Backend API & Swagger: `http://localhost:8000/docs`

## 22. How to Run the Application (Local Dev)

**Terminal 1 — Backend:**
```bash
cd backend
.venv\Scripts\uvicorn app.main:app --reload --port 8000
```

**Terminal 2 — Frontend:**
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` and sign in with the seeded demo account:
- **Email:** `admin@opsmesh.io`
- **Password:** `admin123`

## 23. API Documentation

Interactive OpenAPI / Swagger UI is served at `http://localhost:8000/docs`:
- `GET /api/health`
- `POST /api/auth/login`, `POST /api/auth/register`, `GET /api/auth/me`
- `GET/POST /api/integrations`, `PUT /api/integrations/{id}`, `POST /api/integrations/{id}/test`, `DELETE /api/integrations/{id}`
- `GET/POST /api/workflows`, `GET/PUT /api/workflows/{id}`, `POST /api/workflows/{id}/execute`
- `GET /api/executions`, `GET /api/executions/{id}`, `POST /api/executions/{id}/retry`
- `POST /api/webhooks/{integration}`, `GET /api/webhooks/events`
- `POST /api/agent/analyze`, `POST /api/agent/recommend`
- `GET /api/approvals`, `POST /api/approvals/{id}/approve`, `POST /api/approvals/{id}/reject`
- `GET /api/monitoring/metrics`, `GET /api/monitoring/logs`

## 24. Workflow Creation Tutorial

1. Navigate to **Workflow Builder** in the sidebar.
2. Select a workflow or add nodes from the top palette (`Trigger`, `AI Classification`, `Condition`, `Human Approval`, etc.).
3. Drag handles between nodes to connect them, click **Save**, edit the JSON execution payload, and click **Execute Workflow**.
4. If the workflow reaches a **Human Approval** node, open **Approval Center** to approve or reject and watch the workflow resume to completion.

## 25. Integration Configuration Guide

1. Open **Integration Hub**.
2. Click **Add Integration**, select category and mode (`Local Mock Contract` or `Live HTTP Endpoint`), enter Base URL and credentials.
3. Click **Test** to verify connectivity and inspect latency.

## 26. Webhook Testing Guide

Send a webhook via the **Webhook Center** UI or `curl`:
```bash
curl -X POST http://localhost:8000/api/webhooks/orders-hub \
  -H "Content-Type: application/json" \
  -H "X-Idempotency-Key: demo-evt-001" \
  -d '{"event_type":"order.refund_requested","customer_email":"sarah.chen@acmecorp.io","order_id":"ORD-90210","amount":1450}'
```
Sending the same `X-Idempotency-Key` again returns `delivery_status: "duplicate"`.

## 27. AI Provider Configuration

Set `LLM_PROVIDER` in `.env`:
- `local_heuristic` (default): Zero-dependency deterministic NLP extraction and tool calling.
- `openai`: Set `LLM_PROVIDER=openai`, `LLM_MODEL=gpt-4o-mini`, and `OPENAI_API_KEY=...`.
- `anthropic`: Set `LLM_PROVIDER=anthropic`, `LLM_MODEL=claude-3-5-sonnet-latest`, and `ANTHROPIC_API_KEY=...`.

## 28. Testing Instructions

**Backend (Pytest):**
```bash
cd backend
.venv\Scripts\pytest -v
```

**Frontend (TypeScript Build & Vitest):**
```bash
cd frontend
npm run build
npm test -- --run
```

## 29. Deployment Guide

The `docker-compose.yml` architecture maps directly to AWS ECS / Fargate (backend, celery_worker, frontend), Amazon RDS (PostgreSQL 16), and Amazon ElastiCache (Redis 7). Configure secrets via AWS Secrets Manager and terminate TLS at an Application Load Balancer.

## 30. Screenshots

- *Overview Dashboard* — `[Placeholder: docs/screenshots/overview.png]`
- *Visual Workflow Builder* — `[Placeholder: docs/screenshots/workflow-builder.png]`
- *Human Approval Center* — `[Placeholder: docs/screenshots/approval-center.png]`

## 31. Security Considerations

- Integration credentials are encrypted at rest with Fernet (`app/core/security.py`) and masked in all API responses.
- Webhook payloads support HMAC-SHA256 verification (`X-OpsMesh-Signature`).
- JWT authentication + RBAC (`admin`, `operator`, `viewer`) + sliding-window rate limiting protect all operational endpoints.
- AI Agent tools are strictly read-only; state-changing actions require explicit workflow nodes and human approval.

## 32. Known Limitations

- Built-in CRM, Inventory, Support, Orders, and Email connectors run as `LOCAL MOCK` contracts unless reconfigured to `live_http` with external credentials.
- In-memory rate limiter resets on process restart (use Redis-backed rate limiting for multi-replica production clusters).

## 33. Future Enhancements

- OAuth 2.0 interactive authorization code callback UI.
- Cron/scheduled workflow triggers via Celery Beat.
- Multi-tenant workspace isolation.

## 34. Contribution Guidelines

1. Fork the repository and create a feature branch.
2. Add tests for any new backend endpoints or frontend components.
3. Ensure `pytest -v`, `npm run build`, and `npm test -- --run` pass before opening a Pull Request.

## 35. License

Licensed under the [MIT License](LICENSE).
