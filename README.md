# Brightcart

**An order desk with an AI support agent built in.** Customers sign in, follow each order on a shipping-label view (carrier, tracking, animated delivery steps) and chat with "Benjamin", a support agent scoped to that one order. A second dashboard shows every step the agent took: messages, tool calls, tool results and final replies.

Built with Django REST Framework, React 19 (Vite) and Claude through the Anthropic SDK. An earlier OpenRouter agent with tool calling and a manager agent for refunds is kept in the codebase.

![Overview: the active order as a shipping label, next to its support chat](project-images/02-overview.jpg)

## Screenshots

From the running app with the built-in demo data (`seed_demo`).

| Overview | Orders |
|---|---|
| ![Overview](project-images/02-overview.jpg) | ![Orders, each status with its drawing](project-images/03-orders.jpg) |
| **Order detail** | **Agent logs** |
| ![Order detail](project-images/04-order-detail.jpg) | ![Agent logs dashboard](project-images/05-agent-logs.jpg) |
| **Dark theme** | **Sign in** |
| ![Dark theme](project-images/06-dark-theme.jpg) | ![Sign in](project-images/01-sign-in.jpg) |

<img src="project-images/07-mobile.jpg" alt="Overview on a phone" width="260">

## Features

**For customers**

- Sign up and sign in with email and password (JWT, refreshed automatically)
- Overview: order count, what is on the road, the most relevant order as a shipping label with a barcode drawn from its tracking number, and the last 5 orders
- Orders: search by tracking, address or phone; filter by status and carrier; sort by date, total or status; pages of 5; create, re-status and delete orders
- Order detail: shipping label with delivery steps, details, line items and order total
- Support chat on every order: the earlier conversation is restored when you come back

**For whoever runs support**

- Agent logs dashboard: totals per event type, activity over the last 7 days, event mix, tools used, busiest conversations and a step-by-step feed
- Click a number, a day, an event type or a conversation to filter the feed; live refresh every 12 seconds, which can be paused
- Agent behaviour lives in Markdown in `support/prompts/`
- Django admin for users, products, orders, refunds, conversations and agent logs

**Interface**

- Account menu in the header: your avatar is a 3D yellow parcel with your initials; it opens a label-style card with your name, email, quick links and Log out
- Light and dark theme, switched with a sliding sun/moon toggle, following the system setting until you pick one (saved in the browser)
- Responsive from 320 px phones up to wide desktops: the label and chat stack, tables scroll sideways
- Each delivery step on the label has its own 3D drawing (parcel, warehouse, truck, house). Steps not reached yet wait in grey, and the current one is animated: the parcel floats while it waits, parcels roll out of the warehouse while processing, the truck drives with spinning wheels once shipped, and on delivery a parcel drops at the door with a green tick
- The same drawings appear across the app: next to every order status in the tables, as the loading indicator (a truck on the move), in empty states (an open, empty box; a chat bubble on agent logs), on cancelled orders (a crossed-out parcel) and on the sign-in page, where a truck hauls parcels from the warehouse to a house
- The label prints in, the barcode draws and the delivery steps fill when a page opens. Chat messages and chart bars ease in. All motion is switched off for people who set "reduce motion"
- Keyboard focus rings, a skip link, labelled controls and text colours picked to meet WCAG AA contrast

## How the support agent works

The chat on an order calls `POST /api/support/chat/<order_id>/`. The view checks the order belongs to the signed-in user, stores the message in that order's conversation and asks the agent for a reply. The agent is only ever given the server's order and user IDs, never IDs typed by the customer.

There are two agent implementations in `support/`:

| | `utils/agent_v2.py` (active) | `legacy/agent.py` (v1, kept for reference) |
|---|---|---|
| Model | Claude Haiku through the Anthropic SDK | Any OpenAI-compatible model through OpenRouter |
| Tools | Each agent receives its own tool definitions from `utils/agent_tools.py`. Calls run through `utils/execute_tool.py`. | `get_order_details`, `check_delivery_status`, `get_refund_history`, `escalate_to_manager`, up to 5 tool rounds per reply |
| Refunds | The support agent can escalate to the manager, who can ask the risk agent to review refund patterns. | Handed to a manager agent that reviews refund history and returns a decision with a reason |
| Agent logs | Not written yet | Every step written to `AgentLog`, which feeds the dashboard |

v2 is work in progress. The agent logs dashboard shows events written by v1. To switch back to v1, import `support_agent_tool` from `support.legacy.agent` and call it in `ChatSupportOrderDetailAPIView.post` in `support/views.py`.

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Python, Django 6.1, Django REST Framework, SimpleJWT, django-cors-headers |
| Database | MySQL 8.4 in Docker; SQLite for quick local runs |
| AI | Anthropic SDK (Claude Haiku); OpenRouter chat completions for v1 |
| Frontend | React 19, React Router 7, Vite 8, plain CSS with theme tokens, Archivo from Google Fonts |
| Tooling | Ruff (Python), oxlint (JavaScript) |
| Run | Docker Compose: MySQL, backend and frontend |

## Quick start with Docker

```bash
cp .env.example .env
```

Edit `.env`: set `SECRET_KEY`, `DB_PASSWORD` and `ANTHROPIC_API_KEY` (and `LANDING_CHAT_SUPPORT_API_KEY` only if you switch to the v1 agent).

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| App | http://localhost:3000 |
| API | http://localhost:9000 |
| Django admin | http://localhost:9000/admin |

On every start the backend waits for MySQL, runs migrations and seeds demo data:

| Email | Password |
|---|---|
| `admin@example.com` | `1234` |
| `alice@example.com` | `alice1234` |
| `bob@example.com` | `bob1234` |
| `cara@example.com` | `cara1234` |

Django admin: username `admin`, password `1234`. Change these before deploying anywhere public.

## Local setup without Docker (SQLite)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt   # mysqlclient needs MySQL client headers; skip it if you only use SQLite
cp .env.example .env
```

In `.env`, switch the database to SQLite:

```
DB_ENGINE=django.db.backends.sqlite3
DB_NAME=db.sqlite3
```

```bash
python manage.py migrate
python manage.py seed_demo
python manage.py runserver 9000
```

In a second terminal:

```bash
cd frontend
npm ci
npm run dev        # http://localhost:3000
```

The API only accepts browser requests from port 3000 (localhost and private LAN addresses, see `CORS_ALLOWED_ORIGIN_REGEXES` in `ai_employee/settings.py`), so keep the frontend on that port or add your origin to `CORS_ALLOWED_ORIGINS`.

To use the Docker MySQL from a local shell, keep `DB_HOST=127.0.0.1` and `DB_PORT=3307`: Compose publishes MySQL on host port 3307.

## Configuration

| Variable | Purpose |
|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `TIME_ZONE` | Django core settings (`TIME_ZONE` defaults to `Asia/Karachi`) |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `MYSQL_ROOT_PASSWORD` | Database |
| `CORS_ALLOWED_ORIGINS` | Extra frontend origins allowed to call the API |
| `JWT_ACCESS_DAYS`, `JWT_REFRESH_DAYS` | Token lifetimes, 1 and 7 days by default |
| `PAGE_SIZE` | Default page size for order lists |
| `ANTHROPIC_API_KEY` | Required: the active support agent (v2) reads it when the app starts |
| `CLAUDE_MODEL_HAIKU`, `CLAUDE_MODEL_SONNET` | Claude model IDs, default `claude-haiku-5-5` and `claude-sonnet-5-5` |
| `LANDING_CHAT_SUPPORT_API_KEY`, `LANDING_CHAT_MODELS`, `OPENROUTER_BASE_URL` | OpenRouter key, models and URL for the v1 agent |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional, only for `test_gemini.py` |
| `VITE_API_URL` | API URL the frontend calls; defaults to the page's host on port 9000 |

Get an Anthropic key from the [Claude Console](https://console.anthropic.com) under API keys. For v1, create a key at [openrouter.ai](https://openrouter.ai) under Keys; models ending in `:free` cost nothing. Never commit `.env`, and replace any key that has been exposed.

The `test_claude.py`, `test_openrouter.py` and `test_gemini.py` scripts at the root check that a key and model answer.

## API

Open [Swagger UI](http://localhost:9000/api/docs/) to browse and try the API.
The [OpenAPI schema](http://localhost:9000/api/schema/) is available for API clients.

1. Open **Authentication → Sign in and get JWTs**, select **Try it out**, and send your local
   account's email and password.
2. Copy the `access` token from the response. Select **Authorize** and paste the token without the
   `Bearer` prefix. Swagger adds that prefix to the request header.
3. Open an order or support operation, select **Try it out**, fill in the fields, and select
   **Execute**. Write requests change the connected database. Use a test account and test orders.

The application endpoints below require `Authorization: Bearer <access token>` except for sign-up,
sign-in, and token refresh.

| Method | Path | What it does |
|---|---|---|
| `POST` | `/api/auth/signup/` | Create an account (`name`, `email`, `password`) |
| `POST` | `/api/auth/login/` | Sign in with email and password, returns `access`, `refresh` and `user` |
| `POST` | `/api/token/refresh/` | New access token from a refresh token |
| `GET` | `/api/auth/me/` | The signed-in user |
| `GET` | `/api/orders/dashboard/` | Counts by status and carrier, last 7 days, last 5 orders |
| `GET` `POST` | `/api/orders/` | List (`page`, `page_size`, `status`, `carrier`, `search`, `ordering`) or create an order |
| `GET` `PUT` `PATCH` `DELETE` | `/api/orders/<id>/` | Read, update or delete one order |
| `GET` `POST` | `/api/support/chat/<order_id>/` | Conversation history for an order, or send a message and get the agent's reply |
| `GET` | `/api/support/agent-logs/` | Agent activity dashboard (`event_type`, `date`, `conversation_id` filters) |

`/api/support/chat/` without an order ID is a placeholder that returns a fixed message.

## Project layout

```
accounts/          sign-up, sign-in (JWT by email), current user
orders/            products, orders, order items, refund requests, dashboard API
  utils/           status and carrier choices, dashboard builder, order helpers
  management/      seed_demo command
support/           conversations, messages, agent logs
  views.py         support chat and agent-log endpoints
  urls.py          support routes
  dashboard/       agent-log dashboard data
  schema/          OpenAPI schemas for support endpoints
  prompts/         support, manager, and risk system prompts
  utils/           agent runners, tool schemas, dispatch, and lookups
    agent_v2.py    active Claude agents
    agent_tools.py  tool schemas for the Claude agents
    execute_tool.py dispatches Claude tool calls
    tools.py       order, refund, and delivery lookups
  legacy/          v1 OpenRouter agent and its logging helper
ai_employee/       settings, URLs, pagination
frontend/
  src/pages/       Login, Signup, Home (overview), Orders, OrderDetail, AgentLogs
  src/components/  AppLayout, Header, ShippingLabel, DeliveryArt (3D drawings), ChatSupport, AgentLogCharts, ...
  src/index.css    theme tokens for light and dark
  src/App.css      component styles and animations
docker/            backend entrypoint: wait for MySQL, migrate, seed, run
```

## Development

```bash
ruff check .                  # Python lint
cd frontend && npm run lint   # JavaScript lint
cd frontend && npm run build  # production build into frontend/dist
```
