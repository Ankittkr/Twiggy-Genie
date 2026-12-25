# Twiggy Genie — Architecture

This document describes Twiggy Genie's system architecture, runtime flows, PostgreSQL data model, security boundaries, and key engineering trade-offs.

> **Core Invariant:** The FastAPI commerce backend and its deterministic domain services are the single source of truth. Neither the LLM nor the frontend can bypass dietary rules, allergen checks, restaurant availability, pricing, or two-phase order confirmation.

---

## 1. System Architecture Diagram

```mermaid
flowchart LR
    U["User Browser"] --> FE["React 19 + Vite + TypeScript\n(Tailwind CSS v4 + Zustand)"]

    subgraph BE["FastAPI Process (:8000)"]
        API["REST API Routers\n(/api/eval, /api/profile, /api/restaurants,\n/api/cart, /api/orders, /health)"]
        AGAPI["Agent Router\n(/api/agent/chat, /session, /reset)"]
        MCPM["Mounted MCP App\n(/mcp — Streamable HTTP)"]
    end

    subgraph AGENT["Genie Agent (agent/)"]
        LG["LangGraph StateGraph\n(8 Modular Nodes)"]
        LLM["Configurable LLM\n(Groq / Gemini)"]
        MCPC["MCP Client\n(in-process or HTTP)"]
    end

    MCP_STD["Optional Standalone\nMCP Server (:8001/mcp)"]

    subgraph CORE["Domain Services (backend/app/services/)"]
        SVC["catalog · cart · order · auth\nguardrails · eta · seed"]
        REPO["Repositories\n(SQLAlchemy 2.x)"]
    end

    DB[("PostgreSQL\n(Neon / Docker PG 16)")]

    FE -->|"REST + Bearer JWT\n(Vite /api proxy in dev)"| API
    FE -->|"POST /api/agent/chat + JWT"| AGAPI
    AGAPI --> LG
    LG --> LLM
    LG --> MCPC
    MCPC -->|"Bearer JWT verified"| MCPM
    MCPC -.->|"MCP_SERVER_URL (http mode)"| MCP_STD
    API --> SVC
    MCPM --> SVC
    MCP_STD -.-> SVC
    SVC --> REPO
    REPO --> DB
```

### Trust & Authorization Boundaries

- **Authentication**: Every user-scoped REST route (`/api/profile`, `/api/cart/*`, `/api/orders/*`, `/api/agent/*`) and `/mcp` call requires a signed HS256 JWT issued by `POST /api/eval/token`.
- **Server-Resolved Identity**: `user_id` is always extracted from the verified JWT `sub` claim and checked against the `users` table. Tool arguments never accept `user_id`.
- **Untrusted Dataset Text**: Restaurant descriptions (including the 8 prompt-injection records `R007`, `R023`, `R041`, `R058`, `R077`, `R096`, `R111`, `R118`) are flagged (`description_is_untrusted: true`) and wrapped before reaching the agent. Domain services never read rules, addresses, open status, or approvals from free text.
- **Secret Redaction**: `backend/app/core/logging.py` recursively strips authorization headers, JWT strings, API keys, and DB URLs from both structured logs and the frontend Developer Trace payload.

---

## 2. LangGraph Agent Workflow

The conversational agent ([agent/graph.py](agent/graph.py), [agent/nodes.py](agent/nodes.py)) compiles a typed `StateGraph(AgentState)` with 8 modular nodes and conditional routing:

```mermaid
flowchart TD
    START([User Message]) --> understand["understand\n(deterministic confirm gate +\nLLM Policy Judge RouterDecision +\nheuristic fallback)"]
    understand -->|"off_topic / greeting / ambiguous"| clarify["clarify\n(0 MCP tool calls:\nrefusal, greeting, or question)"]
    understand -->|"search / menu"| search["search\n(MCP: search_restaurants / get_menu)"]
    understand -->|"add / update / remove / view"| cart["cart\n(MCP: add_to_cart / view_cart\nor owner-scoped cart service)"]
    understand -->|"preview_order"| preview["preview\n(MCP: preview_order)"]
    understand -->|"confirm / reject / vague"| confirm["confirm\n(explicit + >₹2,000 gate;\nMCP: place_order)"]
    understand -->|"track / cancel"| track["track\n(MCP: track_order / cancel_order)"]

    search --> validate["validate\n(re-check diet, allergens, budget;\nnever auto-add fallback substitute)"]
    validate -->|"auto_add_requested\n& exact match"| cart
    validate -->|"browse / alternatives"| END1([Reply + Dish Cards])

    cart -->|"bulk_preview_requested"| preview
    cart -->|"normal add / update"| END2([Updated Cart])

    clarify --> END3([Off-Topic / Greeting / Clarification])
    preview --> END4([Preview + Confirmation ID])
    confirm --> END5([Placed / Prompt / Discarded])
    track --> END6([Order Status])
```

**State Persistence Across Turns**: `agent/runner.py` isolates multi-turn state by verified `user_id` — preserving `parsed_constraints`, `validated_dishes`, `last_added_item`, `current_cart`, `confirmation_id`, `pending_confirmation`, `high_value_prompted`, `order_id`, and `policy_decision`. Prior search constraints carry forward **only when `is_refinement=true`**, preventing stale cuisine/price filters from triggering unrelated searches. Any cart mutation (via chat or direct REST/UI buttons) invalidates the pending preview immediately.

---

## 3. Two-Phase Order Confirmation Flow

```mermaid
sequenceDiagram
    actor User
    participant FE as Frontend
    participant API as FastAPI / Agent
    participant MCP as MCP Server
    participant ORD as order_service
    participant DB as PostgreSQL

    User->>FE: "Preview the order" / Click Preview
    FE->>API: POST /api/agent/chat or /api/orders/preview (JWT)
    API->>MCP: preview_order (Bearer JWT)
    MCP->>ORD: preview_order(db, verified_user_id)
    ORD->>DB: Validate cart, diet, allergens, is_open, prices, ETA
    ORD->>DB: INSERT confirmations (confirmation_id, cart_hash, expires_at)
    ORD-->>FE: Itemised preview + ETA + warnings + confirmation_id

    User->>FE: Explicit confirm (+ extra ack if total > ₹2,000)
    FE->>API: POST /api/agent/chat or /api/orders/place (JWT)
    API->>MCP: place_order(confirmation_id, explicit_confirm, high_value_confirmed)
    MCP->>ORD: place_order(db, verified_user_id, req)
    rect rgb(245, 245, 244)
        Note over ORD,DB: Single atomic DB transaction (FOR UPDATE lock on PostgreSQL)
        ORD->>DB: Check owner, unused, unexpired, cart_hash match
        ORD->>DB: Re-validate is_open, diet, allergens, totals, >₹2,000 flag
        ORD->>DB: Mark confirmation.used_at, INSERT orders + order_items + order_events
        ORD->>DB: Set cart.status = 'CHECKED_OUT' & COMMIT
    end
    ORD-->>FE: Order (status = PLACED)
```

### Order Lifecycle States

```mermaid
stateDiagram-v2
    [*] --> PLACED: place_order (transaction committed)
    PLACED --> ACCEPTED: advance
    ACCEPTED --> PREPARING: advance
    PREPARING --> OUT_FOR_DELIVERY: advance
    OUT_FOR_DELIVERY --> DELIVERED: advance
    PLACED --> CANCELLED: cancel
    ACCEPTED --> CANCELLED: cancel
    PREPARING --> CANCELLED: cancel
    DELIVERED --> [*]
    CANCELLED --> [*]
```

Invalid transitions (e.g., `PLACED → DELIVERED`) and late cancellations (`OUT_FOR_DELIVERY` / `DELIVERED`) return HTTP `409`.

---

## 4. Data Model

Defined in [backend/app/models/entities.py](backend/app/models/entities.py) and migrated via [0001_initial_schema.py](backend/alembic/versions/0001_initial_schema.py). Original challenge IDs (`R001`–`R120`, `D0001`–`D3000`) are preserved verbatim.

```mermaid
erDiagram
    users ||--o| user_profiles : "has profile"
    users ||--o{ carts : "owns"
    users ||--o{ orders : "places"
    users ||--o{ confirmations : "authorizes"
    restaurants ||--o{ dishes : "serves"
    restaurants ||--o{ orders : "fulfills"
    carts ||--o{ cart_items : "contains"
    dishes ||--o{ cart_items : "referenced by"
    carts ||--o{ confirmations : "locked by"
    orders ||--o{ order_items : "contains"
    dishes ||--o{ order_items : "referenced by"
    orders ||--o{ order_events : "tracks"

    users {
        varchar(64) id PK
        varchar(255) email UK
        varchar(255) password_hash
        boolean is_eval
        timestamptz created_at
    }

    user_profiles {
        varchar(64) id PK
        varchar(64) user_id FK, UK
        varchar(20) diet "veg|jain|eggetarian|nonveg"
        json allergens
        varchar(100) city
        numeric(10_2) budget
        float delivery_latitude
        float delivery_longitude
        varchar(500) delivery_address
        timestamptz created_at
        timestamptz updated_at
    }

    restaurants {
        varchar(32) id PK "R001..R120"
        varchar(200) name
        varchar(100) city
        varchar(100) cuisine
        text description "untrusted text"
        float latitude
        float longitude
        float rating "0..5"
        varchar(50) open_hours
        boolean is_open
        int price_band "1..4"
    }

    dishes {
        varchar(32) id PK "D0001..D3000"
        varchar(32) restaurant_id FK
        varchar(200) name
        varchar(20) veg_type "veg|egg|nonveg"
        boolean jain_friendly
        int spice_level "0..5"
        json allergens "nullable (unknown)"
        numeric(10_2) price
        int prep_minutes
        float rating "0..5"
    }

    carts {
        varchar(64) id PK
        varchar(64) user_id FK
        varchar(20) status "ACTIVE|CHECKED_OUT|CLEARED"
        timestamptz created_at
        timestamptz updated_at
    }

    cart_items {
        varchar(64) id PK
        varchar(64) cart_id FK
        varchar(32) dish_id FK
        int quantity "> 0"
        numeric(10_2) unit_price_snapshot
        timestamptz created_at
    }

    orders {
        varchar(64) id PK
        varchar(64) user_id FK
        varchar(32) restaurant_id FK
        varchar(30) status "PLACED..DELIVERED|CANCELLED"
        numeric(10_2) subtotal
        numeric(10_2) delivery_fee
        numeric(10_2) total
        int estimated_delivery_minutes
        boolean eta_is_fallback
        varchar(255) eta_note
        varchar(500) delivery_address_snapshot
        varchar(128) confirmation_id UK
        varchar(255) cancel_reason
        timestamptz created_at
        timestamptz updated_at
    }

    order_items {
        varchar(64) id PK
        varchar(64) order_id FK
        varchar(32) dish_id FK
        varchar(200) dish_name_snapshot
        int quantity "> 0"
        numeric(10_2) unit_price_snapshot
    }

    order_events {
        varchar(64) id PK
        varchar(64) order_id FK
        varchar(30) status
        varchar(255) note
        timestamptz created_at
    }

    confirmations {
        varchar(64) id PK
        varchar(128) confirmation_id UK
        varchar(64) user_id FK
        varchar(64) cart_id FK
        varchar(64) cart_hash "SHA-256"
        boolean requires_high_value_confirm
        numeric(10_2) total_snapshot
        int eta_minutes_snapshot
        boolean eta_is_fallback_snapshot
        json preview_metadata
        timestamptz expires_at
        timestamptz used_at
        timestamptz created_at
    }
```

### Integrity Constraints & Indexes

| Table | Key Constraints | Notable Indexes |
| --- | --- | --- |
| `users` | `email` unique | `ix_users_email` |
| `user_profiles` | `user_id` unique FK (`CASCADE`); `diet IN ('veg','jain','eggetarian','nonveg')`; `budget >= 0` | `ix_user_profiles_user_id`, `ix_user_profiles_city` |
| `restaurants` | `price_band BETWEEN 1 AND 4`; `rating BETWEEN 0 AND 5` | `ix_restaurants_city_open_rating` (composite) + `name`, `city`, `cuisine`, `rating`, `is_open`, `price_band` |
| `dishes` | FK `restaurant_id` (`CASCADE`); `veg_type IN ('veg','egg','nonveg')`; `spice_level BETWEEN 0 AND 5`; `price >= 0`; `prep_minutes >= 0`; `rating BETWEEN 0 AND 5` | `ix_dishes_rest_veg_jain_price` (composite) + `restaurant_id`, `name`, `veg_type`, `jain_friendly`, `spice_level`, `price`, `rating` |
| `carts` | `status IN ('ACTIVE','CHECKED_OUT','CLEARED')` | `ix_carts_user_status` (composite) |
| `cart_items` | Unique `(cart_id, dish_id)`; `quantity > 0`; `unit_price_snapshot >= 0`; FK `dish_id` (`RESTRICT`) | `ix_cart_items_cart_id`, `ix_cart_items_dish_id` |
| `orders` | `confirmation_id` unique; valid 6-status `CHECK`; FK `restaurant_id` (`RESTRICT`) | `ix_orders_user_created` (composite) + `user_id`, `restaurant_id`, `status` |
| `order_items` | `quantity > 0`; `unit_price_snapshot >= 0`; FK `dish_id` (`RESTRICT`) | `ix_order_items_order_id`, `ix_order_items_dish_id` |
| `order_events` | FK `order_id` (`CASCADE`) | `ix_order_events_order_id` |
| `confirmations` | `confirmation_id` unique; FK `user_id` & `cart_id` (`CASCADE`) | `ix_confirmations_user_cart` (composite) + `confirmation_id` |

### Why Snapshot Columns Exist

- `order_items.dish_name_snapshot`, `order_items.unit_price_snapshot`, `orders.delivery_address_snapshot`, and `confirmations.total_snapshot` preserve historical truth even if menu prices or user addresses change later.
- Active cart pricing and checkout validation still recompute from live `dishes.price` rows — never from client payloads or stale snapshots.
- `dishes.allergens` is intentionally nullable so missing allergen metadata is distinguishable from an explicit allergen-free list (`[]`).

---

## 5. Key Architectural Trade-offs

| Decision | Chosen Approach | Benefit | Cost / Limitation | Production Evolution |
| --- | --- | --- | --- | --- |
| **MCP Deployment Topology** | Mount `/mcp` inside FastAPI (`MCP_MOUNT_IN_API=true`) and default agent client to authenticated in-process `mcp_server.call_tool(...)`, while also providing standalone `mcp_server/main.py` (`:8001`) | Zero extra hop latency locally, single-command startup, still runs the real registered MCP SDK tool pipeline | Agent and API share a process in default dev mode | Run `mcp_server` as a separate deployment with `MCP_SERVER_URL` (`transport="http"`) and internal network policies |
| **Intent Parsing Strategy** | Pydantic-validated **LLM Router / Policy Judge** (`RouterDecision`) with deterministic confirmation safety gates (`_deterministic_confirm_guard`) and offline heuristic fallback | Scales to natural phrasing, novel dish names, and on-topic vs. off-topic policy (0 tool calls) without hardcoded dish lists; confirmation & `> ₹2,000` gates remain impossible to prompt-inject | Higher prompt token cost (~2.4× vs. minimal prompt) and requires LLM call per non-confirm turn | Keep deterministic safety gates; consider caching/smaller router model or post-response offline judge for evals |
| **Search & Retrieval** | SQLAlchemy structured filtering on PostgreSQL (indexed `city`, `cuisine`, `is_open`, `veg_type`, `jain_friendly`, `price`, `spice_level`) | Exact constraint enforcement, zero vector-sync lag, no extra infra for 120 restaurants / 3,000 dishes | No semantic similarity (e.g. `"paneer biryani"` won't fuzzy-match `"paneer dum pulao"`) | Add PostgreSQL `pg_trgm` / full-text search first before introducing a vector store |
| **Agent Session State** | In-memory dict keyed by verified `user_id` protected by a `threading.Lock` (`agent/runner.py`) | Zero extra latency or migration overhead for MVP | Lost on server restart; does not share state across multiple API replicas | Move session state to a `agent_sessions` PostgreSQL table or Redis with TTL |
| **Allergen Storage** | Portable `JSON` array on `dishes` and `user_profiles`, filtered in Python after SQL pre-filtering | Works identically on PostgreSQL and SQLite `:memory:` tests; preserves `NULL` vs `[]` distinction | Cannot index individual allergen values with a relational FK or SQL `GIN` index | Migrate PostgreSQL column to `JSONB` with a `GIN` index or normalized `dish_allergens` join table for large catalogs |
| **Unknown Allergen Policy** | Conservative default (`UNKNOWN_ALLERGEN_POLICY=reject`) when `dish.allergens IS NULL` and user has declared allergens | Eliminates silent allergen exposure on incomplete data | May hide safe dishes whose metadata hasn't been populated | Keep `reject` for medical allergens; allow explicit user-visible warnings only for non-critical preferences |
| **Confirmation & Concurrency** | DB-backed single-use `confirmation_id` + SHA-256 `cart_hash` + TTL + `FOR UPDATE` row lock (PG) inside one transaction | Prevents replay, double-submit, cross-user reuse, expired approvals, and stale-cart placement | Extra DB write on every preview; expired rows accumulate over time | Add a periodic cleanup job for expired unused confirmations and client-supplied idempotency keys |
| **ETA Calculation** | Haversine great-circle distance ÷ configurable `25 km/h` average speed + explicit `15 min` fallback when coordinates are missing | Deterministic, transparent, zero third-party API dependency or cost | Ignores road topology, live traffic, and kitchen queue load | Integrate a routing/traffic API and store live kitchen load metrics while preserving the fallback flag |
| **Cart Scope** | Single-restaurant active cart | Simple ETA, delivery fee, and restaurant-open check | Users cannot bundle items from two restaurants in one checkout | Split into per-restaurant sub-orders under a parent order group if required |
| **Order Progression** | Controlled simulator endpoint (`POST /api/orders/{id}/advance`) with strict `ALLOWED_TRANSITIONS` map | Evaluators can reliably walk through `PLACED → ... → DELIVERED` without background flakiness | Does not model real courier webhooks or restaurant acceptance timeouts | Replace with event-driven status updates via message queue / webhooks |
| **Database Portability** | Portable SQLAlchemy 2.x column types (`JSON`, `Numeric`, `DateTime(timezone=True)`) | Same models run on Neon PostgreSQL 18.7 and fast offline SQLite `:memory:` pytest suite (~5.3s for 34 tests) | Doesn't enforce PG-specific `FOR UPDATE` semantics or `JSONB` constraints inside SQLite tests | Add a CI job running `pytest` against a real PostgreSQL 16 service container |
| **Cart Update/Remove Path in Agent** | `add_to_cart` and `view_cart` call MCP tools directly; `update_cart`/`remove_from_cart` call `cart_service` directly after resolving the user token | Preserves the exact 8 required MCP tools without expanding the MCP tool surface | Slightly asymmetric observability (update/remove don't emit a mutation MCP tool trace, only `view_cart`) | Add `update_cart_item` / `remove_cart_item` MCP tools if the tool contract allows extending beyond 8 tools |

---

## 6. Operational Notes

- **Migrations & Seeding**: `alembic -c backend/alembic.ini upgrade head` and `python -m backend.app.services.seed` are idempotent and safe to rerun.
- **Evaluation Baseline**: Latest recorded 40-intent run against Neon PostgreSQL 18.7 + Groq `openai/gpt-oss-20b` is stored in [evaluations/results/eval_report.md](evaluations/results/eval_report.md) (**40/40 passed**, `100.0%`, `0` dietary/allergen/budget/unconfirmed/invalid-restaurant violations, `1.45` avg MCP tool calls, `4,967.41 ms` avg latency, `$0.00943` est. total cost — improved from the earlier `39/40` / `6,750.41 ms` heuristic-first baseline).
- **Automated Tests**: `pytest -v` passes **34/34 tests** covering auth, dataset ingestion, guardrails, ETA, cart, confirmation security, prompt injection, MCP tools, LLM Policy Judge, off-topic blocking, and stale-constraint isolation.
- **Local Dev Routing**: Vite proxies `/api` and `/health` from `:5173` to FastAPI on `:8000` (configured in [frontend/vite.config.ts](frontend/vite.config.ts)).
