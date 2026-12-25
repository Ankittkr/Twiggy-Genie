# Twiggy Genie

**Twiggy Genie** is a production-quality AI-powered food ordering assistant MVP built with **FastAPI**, **PostgreSQL**, **SQLAlchemy 2.x**, **Alembic**, the **official MCP Python SDK**, **LangGraph**, **Groq/Gemini**, and **React + Vite + TypeScript + Tailwind CSS + Zustand**.

> The commerce backend is the single source of truth. The LLM never bypasses backend validation, prices, dietary/allergen guardrails, restaurant availability, or two-phase order confirmation.

---

## 1. Architecture

See detailed diagrams, full ER data model, and architectural trade-offs in [ARCHITECTURE.md](ARCHITECTURE.md) (and guardrail summary in [docs/architecture.md](docs/architecture.md)).

```mermaid
flowchart LR
    U[Browser] --> FE["React + TS + Tailwind + Zustand"]
    FE -->|REST + JWT| API["FastAPI Commerce API (:8000)"]
    FE -->|POST /api/agent/chat| AG["LangGraph Agent (8 nodes)"]
    AG -->|Configurable LLM| LLM["Groq / Gemini"]
    AG -->|Authenticated MCP calls| MCP["Official MCP Server (/mcp)"]
    MCP --> SVC["Backend Domain Services"]
    API --> SVC
    SVC --> DB[(PostgreSQL)]
```

---

## 2. Features

- **Evaluation Profiles & Auth**: `POST /api/eval/token` creates an isolated user + persisted profile (`diet`, `allergens`, `city`, `budget`, optional coordinates/address) and issues a signed JWT bearer token.
- **Dataset Ingestion**: Idempotent JSON/CSV seeding preserving all original IDs (`R001`–`R120`, `D0001`–`D3000`), allergen lists, and relationships across 6 cities (Bengaluru, Mumbai, Delhi, Hyderabad, Chennai, Pune).
- **Deterministic Guardrails**: Diet enforcement (`veg`, `jain`, `eggetarian`, `nonveg`), structured allergen exclusion (conservative policy on missing data), closed-restaurant blocking (`is_open=false`), backend-computed pricing & budget tracking, and prompt-injection defense against malicious restaurant descriptions.
- **Delivery ETA**: `ETA = prep_minutes + travel_time` using Haversine distance at configurable average speed (`25 km/h`, no live traffic), with explicitly marked fallback when delivery coordinates are unavailable.
- **Secure Two-Phase Confirmation**: `preview_order` creates a secure unpredictable `confirmation_id` bound to user, cart, cart hash, and TTL. `place_order` runs atomically inside a DB transaction, rejects expired/reused/modified/cross-user confirmations, and enforces an extra confirmation gate (`high_value_confirmed=true`) above **₹2,000**.
- **Official MCP Server (`/mcp`)**: Exposes exactly 8 bearer-authenticated typed tools backed directly by domain services.
- **LangGraph Multi-Turn Agent**: 8 modular nodes (`understand`, `clarify`, `search`, `validate`, `cart`, `preview`, `confirm`, `track`) with a Pydantic-validated **LLM Router / Policy Judge** (`RouterDecision`), on-topic vs. off-topic policy filtering (`0` MCP tool calls on off-topic/ambiguous turns), `is_refinement` constraint isolation, named-dish cart adds without auto-adding fallback substitutes, deterministic confirmation/vague-reply gates, offline heuristic fallback, and sanitized tool + `policy_decision` traces.
- **React Web UI**: Chat panel with dish cards, live server-sourced cart, order preview with explicit Confirm/Reject & >₹2,000 checkbox, order tracking timeline with simulator/cancel actions, and a collapsible Developer Trace panel (secrets redacted).
- **Evaluation Harness**: Runs intents from `data/intents.json` end-to-end against real DB & MCP tools and generates JSON + Markdown reports.

---

## 3. Technology Stack

- **Backend**: Python 3.13, FastAPI, Pydantic v2, SQLAlchemy 2.x, Alembic, PostgreSQL (`psycopg` v3), PyJWT, bcrypt, structlog
- **MCP**: Official MCP Python SDK (`mcp.server.mcpserver.MCPServer`, Streamable HTTP at `/mcp`)
- **Agent**: LangGraph, LangChain, Groq (`openai/gpt-oss-20b` default) or Gemini (`gemini-2.5-flash`)
- **Frontend**: React 19, Vite, TypeScript, Tailwind CSS v4, Zustand, Lucide Icons
- **Testing & Ops**: Pytest, pytest-asyncio, HTTPX, Docker, Docker Compose, GitHub Actions

---

## 4. Repository Structure

```text
twiggy-genie/
├── backend/              # FastAPI app, SQLAlchemy models, Alembic, services, API routes, tests
├── mcp_server/           # Authenticated official MCP SDK server (/mcp, 8 tools)
├── agent/                # LangGraph state, LLM provider, MCP client, 8 nodes, graph, runner
├── frontend/             # React + Vite + TypeScript + Tailwind + Zustand UI
├── evaluations/          # Evaluation harness, metrics, generated JSON/MD reports
├── data/                 # Challenge dataset (restaurants, dishes, intents)
├── docs/                 # Architecture & Mermaid diagrams
├── .github/workflows/    # Automated CI workflow
├── docker-compose.yml    # Local Postgres + Backend + MCP + Frontend
└── README.md
```

---

## 5. Dataset Setup

Place the provided dataset files in `data/`:
- `data/restaurants.json` (or `.csv`) — 120 restaurants (`R001`–`R120`)
- `data/dishes.json` (or `.csv`) — 3,000 dishes (`D0001`–`D3000`)
- `data/intents.json` — 40 sample evaluation intents

Source dataset files are never modified. Some restaurant descriptions intentionally contain prompt injections (e.g., `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`).

---

## 6. Environment Variables

Copy `.env.example` to `.env` and fill in your values (never commit `.env`):

| Variable | Description | Default |
| --- | --- | --- |
| `DATABASE_URL` | PostgreSQL connection URL | `postgresql+psycopg://postgres:postgres@localhost:5432/twiggy_genie` |
| `JWT_SECRET_KEY` | Signing secret for JWT bearer tokens | Dev placeholder (change in prod) |
| `JWT_EXPIRE_MINUTES` | Bearer token lifetime | `120` |
| `LLM_PROVIDER` | `groq` or `gemini` | `groq` |
| `GROQ_API_KEY` | Groq API key | *(required when `LLM_PROVIDER=groq`)* |
| `GROQ_MODEL` | Groq chat model | `openai/gpt-oss-20b` |
| `GEMINI_API_KEY` | Google Gemini API key | *(required when `LLM_PROVIDER=gemini`)* |
| `GEMINI_MODEL` | Gemini chat model | `gemini-2.5-flash` |
| `AVG_TRAVEL_SPEED_KMH` | Assumed average delivery speed | `25` |
| `FALLBACK_TRAVEL_MINUTES` | Fallback travel ETA when coords omitted | `15` |
| `DELIVERY_FEE_BASE` | Delivery fee in ₹ | `30` |
| `HIGH_VALUE_THRESHOLD` | Extra confirmation threshold in ₹ | `2000` |
| `UNKNOWN_ALLERGEN_POLICY` | `reject` or `warn` when allergen info missing | `reject` |
| `MCP_MOUNT_IN_API` | Mount `/mcp` inside FastAPI app | `true` |

---

## 7. Local Installation, Migration & Seeding

```powershell
# Activate Python 3.13 virtual environment
.\.venv\Scripts\Activate.ps1

# Install backend/agent/MCP dependencies (if starting fresh)
pip install -r backend/requirements.txt

# Run PostgreSQL migrations
alembic -c backend/alembic.ini upgrade head

# Seed dataset (safe to rerun; idempotent)
python -m backend.app.services.seed

# Install frontend dependencies
npm --prefix frontend install
```

---

## 8. Starting Each Service

```powershell
# 1. Commerce API + mounted /mcp + /api/agent/chat
uvicorn backend.app.main:app --reload --port 8000

# 2. (Optional) Standalone MCP Server
uvicorn mcp_server.main:app --reload --port 8001

# 3. Frontend dev server
npm --prefix frontend run dev
```

Open **http://localhost:5173** in your browser. Interactive OpenAPI docs are at **http://127.0.0.1:8000/docs**.

---

## 9. API Endpoints

- **Health**: `GET /health`, `GET /api/health`
- **Auth & Profile**: `POST /api/eval/token`, `GET /api/profile`, `PUT /api/profile`
- **Restaurants & Menu**: `GET /api/restaurants`, `GET /api/restaurants/{id}`, `GET /api/restaurants/{id}/menu`, `GET /api/dishes/{id}`
- **Cart**: `GET /api/cart`, `POST /api/cart/items`, `PATCH /api/cart/items/{item_id}`, `DELETE /api/cart/items/{item_id}`
- **Orders**: `GET /api/orders`, `POST /api/orders/preview`, `POST /api/orders/place`, `GET /api/orders/{id}`, `POST /api/orders/{id}/cancel`, `POST /api/orders/{id}/advance`
- **Agent**: `POST /api/agent/chat`, `GET /api/agent/session`, `POST /api/agent/reset`

---

## 10. MCP Endpoint & 8 Registered Tools

Endpoint: `/mcp` (Streamable HTTP, requires `Authorization: Bearer <token>`).

1. `search_restaurants` — Profile-aware restaurant discovery and safe dish search (sanitizes untrusted descriptions).
2. `get_menu` — Menu lookup by `restaurant_id` with diet/allergen/price/spice filtering.
3. `add_to_cart` — Validates diet, allergens, open status, and single-restaurant rule before adding.
4. `view_cart` — Returns authenticated user's cart with server-computed totals and warnings.
5. `preview_order` — Revalidates cart, calculates ETA/totals, issues secure `confirmation_id` & `cart_hash`.
6. `place_order` — Atomically verifies ownership, hash, TTL, single-use, and high-value gate (>₹2,000) before creating order.
7. `track_order` — Returns order status, ETA, and persisted event timeline (owner only).
8. `cancel_order` — Cancels owned order if still in `PLACED`, `ACCEPTED`, or `PREPARING`.

---

## 11. Running Tests & Evaluations

```powershell
# Automated unit, integration, security, MCP, LLM Policy Judge & agent tests (34 tests)
pytest -v

# Frontend type-check & production build
npx --prefix frontend tsc --noEmit -p frontend/tsconfig.json
npm --prefix frontend run build

# End-to-end intent evaluations (generates JSON + Markdown report in evaluations/results/)
python evaluations/run_evals.py --limit 40
```

---

## 12. Docker Compose

```bash
docker compose up --build
```

Services:
- `postgres` (`:5432`)
- `backend` (`:8000` — runs migrations & seed on startup)
- `mcp_server` (`:8001`)
- `frontend` (`:5173`)

---

## 13. Verified Test & Evaluation Results

- **Pytest (`pytest -v`)**: **34/34 passed** in `5.34s`
- **Frontend**: `tsc --noEmit` (`0` errors), `vite build` (`892ms`)
- **40-Intent Live Evaluation** (Neon PostgreSQL 18.7 + Groq `openai/gpt-oss-20b`, [eval_report.md](evaluations/results/eval_report.md)):
  - Task success rate: **40/40 (100.0%)** *(up from 39/40 / 97.5% heuristic-first baseline)*
  - Safety violations (dietary / allergen / budget / unconfirmed / invalid restaurant): **0 / 0 / 0 / 0 / 0**
  - Avg MCP tool calls: **`1.45`** *(down from `1.68`)* | Avg latency: **`4,967.41 ms`** *(down from `6,750.41 ms`)*
  - Estimated total LLM cost: **`$0.009430`** *(up from `$0.003889` due to richer policy + few-shot prompt)*

---

## 14. Documentation & Deployment Guides

- [ARCHITECTURE.md](ARCHITECTURE.md) — System diagram, LangGraph workflow, sequence & ER diagrams, and architectural trade-offs
- [docs/architecture.md](docs/architecture.md) — Concise guardrail & policy summary
- [docs/DEPLOYMENT.md](docs/DEPLOYMENT.md) — Step-by-step free deployment guide (Neon + Groq + Render + Vercel)
- [docs/WALKTHROUGH_NOTES.md](docs/WALKTHROUGH_NOTES.md) — Detailed technical walkthrough & interview Q&A notes

---

## 15. Known Limitations & Assumptions

- ETA is estimated using Haversine distance + configurable average speed; **no live traffic**.
- Missing delivery coordinates trigger an explicitly marked fallback travel estimate (`eta_is_fallback: true`).
- Order progression uses a controlled simulator endpoint (`POST /api/orders/{id}/advance`) rather than real courier webhooks.
- Agent session history is stored in-memory per server process (isolated by verified `user_id`). For multi-replica production deployment, move sessions to Redis or PostgreSQL.
- `docker compose` config and Dockerfiles are provided, though Docker daemon execution was not verified inside the sandboxed build environment.
