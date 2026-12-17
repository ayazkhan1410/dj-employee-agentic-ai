# Brightcart

An AI customer support team built with Django REST Framework, React and Claude. Customers track their orders and chat with support about any order. For refunds, **Support gathers the facts, the Manager decides, and Risk checks for suspicious patterns.** Every agent step is logged so staff can review it.

![Overview](project-images/02-overview.jpg)

## Features

- **Customers:** sign in, track orders, and chat with the AI agent about any order
- **Agent logs:** customers see their own chats, and staff see all. Token usage, searchable conversations, a timeline of each chat and an **Agent activity logs** tab that tells each chat's story step by step
- **Staff:** a custom Django admin with exports, a recycle bin, order history and login protection

## Workflow

```mermaid
flowchart LR
    A[Customer sends a message] --> B[Django saves it]
    B --> C[Support agent]
    C -->|looks up| T[(Order, refund and<br/>delivery tools)]
    C -->|refund request| M[Manager agent]
    M -.->|suspicious pattern| R[Risk agent]
    R -.->|risk level| M
    M -->|approve or deny| C
    C --> D[Reply saved and sent]
    C & M & R -.->|every step| L[(Agent logs)]
    L --> V[Agent logs page]
```

1. The customer sends a message from an order page.
2. The **Support** agent looks up the order, its refund history and its delivery status.
3. For a refund, Support escalates to the **Manager**, who applies the 7-day refund policy.
4. If the customer has a pattern of claims, the Manager asks **Risk** for a risk level.
5. Support replies to the customer. Each tool call, result, reply and token count is saved as an agent log.
6. On the next message, Support is reminded of the Manager's earlier decisions, so it restates them instead of asking again or taking them back.

Refund decisions in chat are simulated. No money moves and no `RefundRequest` is created.

## Screenshots

| Overview | Orders |
|---|---|
| ![Overview](project-images/02-overview.jpg) | ![Orders](project-images/03-orders.jpg) |
| **Order detail** | **Agent logs** |
| ![Order detail](project-images/04-order-detail.jpg) | ![Agent logs](project-images/05-agent-logs.jpg) |
| **Conversation detail** | **Dark theme** |
| ![Conversation detail](project-images/08-conversation-detail.jpg) | ![Dark theme](project-images/06-dark-theme.jpg) |
| **Sign in** | **Mobile** |
| ![Sign in](project-images/01-sign-in.jpg) | <img src="project-images/07-mobile.jpg" alt="Mobile" width="200"> |

## Database

```mermaid
erDiagram
    USER ||--o{ ORDER : places
    USER ||--o{ CONVERSATION : starts
    CATEGORY ||--o{ PRODUCT : groups
    ORDER ||--o{ ORDER_ITEM : contains
    PRODUCT ||--o{ ORDER_ITEM : "sold as"
    ORDER ||--o{ REFUND_REQUEST : has
    ORDER |o--o{ CONVERSATION : "is about"
    CONVERSATION ||--o{ MESSAGE : has
    CONVERSATION ||--o{ AGENT_LOG : records

    USER {
        int id PK
        string email
        string first_name
    }
    CATEGORY {
        int id PK
        string name
    }
    PRODUCT {
        int id PK
        int category_id FK
        string name
        decimal price
        bool in_stock
    }
    ORDER {
        int id PK
        int user_id FK
        string status
        string carrier
        string tracking_number
        decimal total_amount
    }
    ORDER_ITEM {
        int id PK
        int order_id FK
        int product_id FK
        int quantity
        decimal price
    }
    REFUND_REQUEST {
        int id PK
        int order_id FK
        string reason
        string status
    }
    CONVERSATION {
        int id PK
        int user_id FK
        int order_id FK
        string title
    }
    MESSAGE {
        int id PK
        int conversation_id FK
        string role
        text content
    }
    AGENT_LOG {
        int id PK
        int conversation_id FK
        string agent_name
        string event_type
        string tool_name
        int input_tokens
        int output_tokens
    }
```

All tables also have `created_at`, `updated_at` and `archive_id`. A set `archive_id` means the row is in the recycle bin.

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Django 6.1, Django REST Framework, SimpleJWT |
| AI | Claude via the Anthropic SDK |
| Frontend | React 19, React Router 7, Vite |
| Database | MySQL 8.4 (Docker) or SQLite |

## Quick start

```bash
cp .env.example .env    # set SECRET_KEY, DB_PASSWORD and ANTHROPIC_API_KEY
docker compose up --build
```

| Service | URL |
|---|---|
| App | http://localhost:3000 |
| API docs | http://localhost:9000/api/docs/ |
| Admin | http://localhost:9000/admin/ |

The backend runs migrations and seeds demo data on every start. Demo accounts:

| Email | Password |
|---|---|
| `alice@example.com` | `alice1234` |
| `admin@example.com` | `1234` (admin username `admin`) |

Change these before deploying anywhere public.

### Without Docker

Set `DB_ENGINE=django.db.backends.sqlite3` and `DB_NAME=db.sqlite3` in `.env`, then:

```bash
pip install -r requirements.txt
python manage.py migrate && python manage.py seed_demo
python manage.py runserver 9000
```

```bash
cd frontend && npm ci && npm run dev
```

The frontend must run on port 3000, the only origin the API allows by default.

## API

All endpoints except sign-up, sign-in, logout and token refresh need `Authorization: Bearer <access token>`. Try them in [Swagger UI](http://localhost:9000/api/docs/).

Refresh tokens rotate: `POST /api/token/refresh/` returns a new access and refresh token, and the old refresh token is blacklisted. Logging out blacklists the current one.

| Method | Path | Purpose |
|---|---|---|
| `POST` | `/api/auth/signup/` | Create an account |
| `POST` | `/api/auth/login/` | Sign in and get JWTs |
| `POST` | `/api/token/refresh/` | Swap a refresh token for a new access and refresh token |
| `POST` | `/api/auth/logout/` | Sign out and blacklist the refresh token |
| `GET` | `/api/orders/dashboard/` | Order overview |
| `GET` `POST` | `/api/orders/` | List or create orders |
| `GET` `PATCH` `DELETE` | `/api/orders/<id>/` | Read, update or delete an order |
| `GET` `POST` | `/api/support/chat/<order_id>/` | Chat history, or send a message to the agent |
| `GET` | `/api/support/agent-logs/` | Agent activity and token usage (your own chats; staff see all) |
| `GET` | `/api/support/conversations/` | Search conversations |
| `GET` | `/api/support/conversations/<id>/` | Messages, agent timeline and token usage |

## Project layout

```
accounts/      sign-up, sign-in, sign-out, token blacklist, current user
orders/        products, orders, refunds, demo seed
support/       chat, conversations, messages and agent logs
  utils/       Claude agents (agent_v2.py), tools and dispatcher
  prompts/     Support, Manager and Risk prompts
  dashboard/   agent log queries and formatting
super_admin/   custom Django admin
frontend/      React app
```

## Tests

```bash
DB_ENGINE=django.db.backends.sqlite3 DB_NAME=:memory: ANTHROPIC_API_KEY=offline-test \
  python manage.py test super_admin support accounts ai_employee.tests ai_employee.test_integrations
```

The tests mock Claude, so they make no paid API calls. The `test_*.py` scripts in the project root do call real APIs.
