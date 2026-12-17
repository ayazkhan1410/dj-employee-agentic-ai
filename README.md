# Brightcart

Brightcart is a learning project for building an AI customer support team with Django REST Framework, React 19 and Claude. Customers track orders and chat with Benjamin about a specific order. For refunds, **Support gathers the facts, the Manager decides, and Risk advises when a pattern needs review.**

[Follow a refund through the agents](#how-a-refund-request-works) · [Run locally](#local-setup-without-docker-sqlite) · [Try the API](#api)

![Overview: the active order as a shipping label, next to its support chat](project-images/02-overview.jpg)

## Screenshots

From the running app. The first six use the built-in demo data (`seed_demo`); the agent logs and conversation screenshots use a test account with one real refund chat and one delivery question.

| Overview | Orders |
|---|---|
| ![Overview](project-images/02-overview.jpg) | ![Orders, each status with its drawing](project-images/03-orders.jpg) |
| **Order detail** | **Agent logs** |
| ![Order detail](project-images/04-order-detail.jpg) | ![Agent logs: token usage, tokens by agent and a searchable conversation list](project-images/05-agent-logs.jpg) |
| **Dark theme** | **Sign in** |
| ![Dark theme](project-images/06-dark-theme.jpg) | ![Sign in](project-images/01-sign-in.jpg) |
| **Conversation detail** | **On a phone** |
| ![Conversation detail: timeline of agent events, with tokens per conversation](project-images/08-conversation-detail.jpg) | <img src="project-images/07-mobile.jpg" alt="Overview on a phone" width="200"> |

## Features

**For customers**

- Sign up and sign in with email and password (JWT, refreshed automatically)
- Overview: order count, what is on the road, the most relevant order as a shipping label with a barcode drawn from its tracking number, and the last 5 orders
- Orders: search by tracking, address or phone; filter by status and carrier; sort by date, total or status; pages of 5; create, re-status and delete orders
- Order detail: shipping label with delivery steps, details, line items and order total
- Support chat on every order: the earlier conversation is restored when you come back

**For whoever runs support**

- Agent logs: token usage over the last 7 days and per agent, plus a searchable conversation list (filter by text, order and dates; sort by date or tokens) that loads more as you scroll
- Conversation detail: a timeline of every agent event, the messages and a token breakdown, each loading as you scroll; the Activity feed tab filters the latest events, with optional 12-second refresh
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

## How a refund request works

An authenticated customer sends a message to `POST /api/support/chat/<order_id>/`.
[The Django view](support/views.py) verifies that the customer owns the order, saves the
message and calls `support_agent_v2` with the conversation, order and user IDs.

The diagram follows a new refund request. Claude chooses tools based on the conversation,
the tool results and each agent's instructions. Django executes the requested functions.

```mermaid
sequenceDiagram
    participant C as Customer
    participant S as Support
    participant D as Django tools
    participant M as Manager
    participant R as Risk
    C->>S: Request a refund for this order
    S->>D: get_order_details(order_id)
    D-->>S: Order status, items and amount
    S->>D: get_refund_history(user_id)
    D-->>S: Prior requests and outcomes
    alt Pending or processing
        S-->>C: Explain how to cancel the order
    else Order eligible for manager review
        S->>M: escalate_to_manager(case_summary)
        opt Suspicious pattern across orders
            M->>R: escalate_to_risk()
            R->>D: get_user_refund_risk(user_id)
            D-->>R: Counts, recent requests and reasons
            R-->>M: Risk level, evidence and recommendation
        end
        M-->>S: Approve, deny or request further review
        S-->>C: Explain the decision and next steps
    end
```

The Manager applies the demo policy's seven-day window from delivery. A first-time request
can go straight to a decision. If a pattern warrants a risk check and the analyst cannot
return a verdict, the Manager is instructed to request further review.

**What gets saved?** Django stores the customer's message and Support's final reply.
An approval in chat is a simulated decision. The chat endpoint does not create or update
a `RefundRequest`, send money or queue a human review.

### Two examples from live Claude tests

Both cases used synthetic customers and temporary databases. The results illustrate
how the model chose tools in those runs. A clean history alone never guarantees approval.

| Customer and order | Manager's action | Result |
|---|---|---|
| First order, no previous refund requests. Customer reported a cracked earcup the day after delivery and could return the unused headphones in their original packaging. | Reviewed the case directly. No Risk call. | Approved a full refund including shipping. |
| Four similar damage claims on four of five orders in 90 days. Three requests were denied and one was approved. | Consulted Risk, which identified the repeated claims and returned HIGH. | Denied the new request based on the pattern. |

To try the first case in [Swagger UI](http://localhost:9000/api/docs/), sign in as a test
customer with no refund history, choose a delivered headphones order and send this body
to the order chat endpoint. Each live chat can make several billable model calls.

```json
{
  "message": "My Wireless Headphones arrived yesterday. When I opened the box, the left earcup was cracked. I haven't used them and still have the original packaging. I can return them. Could I get a full refund?"
}
```

### Where to follow the code

| Start here | What to look for |
|---|---|
| [Agent loops](support/utils/agent_v2.py) | `support_agent_v2`, `manager_support_agent_v2` and `risk_support_agent_v2` each send tool results back to Claude until it replies or reaches the round limit. |
| [Tool definitions](support/utils/agent_tools.py) | Each role gets its own list of tools and input schemas. |
| [Tool dispatcher](support/utils/execute_tool.py) | Claude chooses a tool. Each agent calls `execute_tool(block.name, block.input)` directly. The application supplies the signed-in customer ID for refunds and escalations. |
| [Database lookups](support/utils/tools.py) | The risk profile counts requests by status and within 90 days. The percentage counts distinct orders with any request, including rejected and pending requests. |
| [Support](support/prompts/system_prompt.md), [Manager](support/prompts/manager_prompt.md) and [Risk](support/prompts/risk_prompt.md) | The prompts define the customer-facing reply, refund policy and risk criteria. Restart the backend after editing them. |

### Inspect a conversation

Open [Agent logs](http://localhost:3000/agent-logs) and select a conversation to see
the event timeline, customer messages and token usage by Support, Manager and Risk.
The **Activity feed** tab shows the latest 40 matching events. Click **Paused** to
enable 12-second refresh while the tab is visible. Reading logs never calls Claude.

The Claude agents save one `token_usage` event per recorded API response, including
intermediate tool rounds. A dash means no usage was recorded. Older conversations
may have messages and tool events without token counts. The counts are not billing estimates.

Customers see their own conversations and event metadata. Raw log text requires
staff status and `support.view_agentlog`. Staff also need `support.view_conversation`
and `support.view_message` to browse other customers' conversations.

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Python, Django 6.1, Django REST Framework, SimpleJWT, django-cors-headers |
| Database | MySQL 8.4 in Docker; SQLite for quick local runs |
| AI | Claude Haiku through the Anthropic SDK, with OpenRouter or OpenAI Chat Completions for v1 |
| Frontend | React 19, React Router 7, Vite 8, plain CSS with theme tokens, Archivo from Google Fonts |
| Tooling | Ruff (Python), oxlint (JavaScript) |
| Run | Docker Compose: MySQL, backend and frontend |

## Quick start with Docker

```bash
cp .env.example .env
```

Set `SECRET_KEY`, `DB_PASSWORD` and `ANTHROPIC_API_KEY` in `.env` for the default Claude setup.

```bash
docker compose up --build
```

| Service | URL |
|---|---|
| App | http://localhost:3000 |
| API | http://localhost:9000 |
| Django admin | http://localhost:9000/admin/ |
| Database health | http://localhost:9000/health/ |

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

## Monitoring, login protection and history

All four integrations are included in `requirements.txt`. To update an existing virtual environment, run the following from the project root.

```bash
python -m pip install -r requirements.txt
python manage.py migrate --noinput
python manage.py check
```

For Docker, rebuild the backend with `docker compose build backend`. On the next container creation, the entrypoint applies migrations and runs the demo seed command. **The seed command resets demo passwords.** Use the Docker quick start only for development. Remove the demo seed step before deploying to a shared environment.

| Integration | How to use it |
|---|---|
| [django-axes 9.1.0](https://django-axes.readthedocs.io/en/stable/2_installation.html) | Admin login and `POST /api/auth/login/` return HTTP 429 after five failed attempts for the same identifier and IP. The cooldown is 15 minutes. Review **Login security → Access attempts**. |
| [django-health-check 4.8.0](https://codingjoe.dev/django-health-check/install/) | [Open the database check](http://localhost:9000/health/) or run `python manage.py health_check health_check --no-http`. This release works in both the Python 3.12 Docker backend and the local Python 3.14 environment. |
| [django-simple-history 3.13.0](https://django-simple-history.readthedocs.io/en/latest/admin.html) | Open **Orders → select an order → History** for read-only revisions. Existing orders get a baseline snapshot. Admin and API edits, bulk status changes, archiving and restoring an order are tracked. |
| [django-silk 5.6.0](https://pypi.org/project/django-silk/) | Local SQL profiling is off by default. With both `DEBUG=True` and `ENABLE_SILK=True`, migrate and sign in as a superuser. Visit the order list and open **SQL profiler** at `/silk/`. |

Use the [step-by-step verification guide](docs/admin-packages.md) for test accounts, lockout recovery, token-protected health checks, revision comparisons and local profiling. After an upgrade, staff with sessions created by the old authentication backend may need to sign in again.

## Configuration

| Variable | Purpose |
|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `TIME_ZONE` | Django core settings (`TIME_ZONE` defaults to `Asia/Karachi`) |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT`, `MYSQL_ROOT_PASSWORD` | Database |
| `CORS_ALLOWED_ORIGINS` | Extra frontend origins allowed to call the API |
| `JWT_ACCESS_DAYS`, `JWT_REFRESH_DAYS` | Token lifetimes, 1 and 7 days by default |
| `HEALTH_CHECK_AUTH_TOKEN` | Optional private bearer token for `/health/`. Set this or restrict network access outside local development. |
| `ENABLE_SILK` | Defaults to `False`. Local profiling also requires `DEBUG=True`. |
| `PAGE_SIZE` | Default page size for order lists |
| `ANTHROPIC_API_KEY` | Required: the active support agent (v2) reads it when the app starts |
| `CLAUDE_MODEL_HAIKU`, `CLAUDE_MODEL_SONNET` | Claude model IDs, default `claude-haiku-5-5` and `claude-sonnet-5-5` |
| `LANDING_CHAT_SUPPORT_API_KEY`, `LANDING_CHAT_MODELS`, `OPENROUTER_BASE_URL` | OpenRouter key, models and URL for the v1 agent |
| `OPENAI_MODEL`, `OPENAI_API_KEY` | Set both to use OpenAI directly in v1. Leave `OPENAI_MODEL` empty for OpenRouter. |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional, only for `test_gemini.py` |
| `VITE_API_URL` | API URL the frontend calls; defaults to the page's host on port 9000 |

Get an Anthropic key from the [Claude Console](https://console.anthropic.com) under API keys. For the OpenRouter option in v1, create a key at [OpenRouter](https://openrouter.ai). Never commit `.env`, and replace any key that has been exposed.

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
| `GET` | `/api/support/conversations/` | Filter by title (`search`), `order_id`, `date_from` and `date_to`. Sort by `created_at`, `last_message_at`, `order_id` or `total_tokens`. |
| `GET` | `/api/support/conversations/<id>/` | Messages, log timeline and usage. Filter logs by `agent` or `event_type`. Sort both lists by `created_at` or `-created_at`. |

Use `ordering=-total_tokens` for highest usage first. Creation dates are inclusive
in the server's local time zone. Use `page` on the list or independent `message_page`
and `log_page` on detail. Pages start at 1 and `page_size` defaults to 10 (maximum 50).
Conversation totals include every page, even when filtering the timeline.


`/api/support/chat/` without an order ID is a placeholder that returns a fixed message.

## Super Admin

Open [Brightcart Admin](http://localhost:9000/admin/) with a staff account. The sun
and moon buttons on the sign-in page and in the header switch between light and
dark themes. The default is light. The browser saves the choice for the admin
and shares it across open tabs on the same site.

Use `Ctrl+K` or `⌘K` to jump to a page or search a record type. To read a saved chat,
open **Support → Conversations** and select the conversation. Staff with message
access can read the latest 50 messages in chronological order and follow
**Manage messages** for the complete history.

### Working with records

- Select a bar in **Overview** to open orders for that day or status. The weekly order count includes cancellations. The dollar total excludes them.
- On a list, combine search and filters with **Date range**. Both endpoints are inclusive in the project time zone. Users use their join date. Groups have no date field.
- Use **Columns** to choose fields. The first column stays visible so you can open the record. **Saved filters** stores a named search. Reusing its name updates it.
- **Export** downloads every matching row in CSV, Excel or PDF. For a subset, select rows and use the action menu. Each model has an explicit export field list, independent of hidden columns. Anyone with model view permission can export those fields. Handle downloads as customer data.
- Select orders, choose **Update order status**, click **Go**, review the selection and confirm a status. This updates records and logs changes without sending customer notifications.
- Open **Users → View profile** for a customer's orders, refunds and conversations. Sections require their respective model permissions.
- Open a record and select **Bookmark**. **My workspace** holds your bookmarks, saved filters and 20 latest views. Column preferences are private too.
- Admin deletions for commerce and support records move active descendants to **Recycle bin** together. Restore requires change and delete permissions for the affected models. Restore a deleted parent before restoring a separately deleted child. There is no automatic purge. Account and group deletion are disabled here. Deactivate users to retain their history.
- The recycle bin covers admin deletes only. Existing API deletes and direct ORM deletes can still permanently remove records, including related rows. Archive data is hidden from normal queries via the default manager. Use `all_objects` only for maintenance.
- Superusers can filter **Admin activity** by admin or record, sign-ins and sign-outs, exports and record changes. Session tracking starts when this feature is deployed and covers Django admin sign-in and sign-out.

The [super_admin](super_admin/) app customizes Django's built-in admin. Django discovers
its [admin package](super_admin/admin/__init__.py) at startup. Each module registers
the existing models for one area of the business. The models, migrations and
permissions stay with their original apps, so existing admin links still work.

For the overview, [the template tags](super_admin/templatetags/desk.py) pass the
staff member's permitted models to [the dashboard queries](super_admin/dashboard.py).
For record pages, edit the relevant file in `super_admin/admin/` to change columns,
filters or forms. Keep `super_admin` before `django.contrib.admin` in `INSTALLED_APPS`
so Django finds the custom templates first.

## Project layout

```
accounts/          sign-up, sign-in (JWT by email), current user
orders/            products, orders, order items, refund requests, dashboard API
  utils/           status and carrier choices, dashboard builder, order helpers
  management/      seed_demo command
support/           conversations, messages, agent logs
  views.py         support chat and agent-log endpoints
  urls.py          support routes
  serializers.py   chat messages, filters and pagination validation
  dashboard/
    queries.py     conversation access, log retrieval and token aggregation
    activity.py    date ranges, chart data and response formatting
  schema/          OpenAPI schemas for support endpoints
  prompts/         support, manager, and risk system prompts
  utils/           agent runners, tool schemas, dispatch, and lookups
    agent_v2.py    active Claude agents
    agent_tools.py  tool schemas for the Claude agents
    execute_tool.py dispatches Claude tool calls
    tools.py       order, refund, and delivery lookups
  legacy/          v1 OpenRouter and OpenAI agents with support logging
super_admin/       Django staff interface at /admin/
  admin/           Django model registrations
    accounts.py    users and access levels
    orders.py      catalog, orders, items and refunds
    support.py     conversations, messages and agent logs
  dashboard.py     overview charts, counts and recent records
  lists.py         date filtering, saved filters and columns
  exports.py       export fields and file writers
  status.py        order status action
  recycle.py       archive batches and restore checks
  models.py        personal settings, visits and recycle batches
  activity.py      staff session and export logging
  urls.py          staff-only routes
  views.py         workspace, customer profile, activity and recycle bin
  display.py       shared columns, badges and formatting
  templatetags/    navigation and template helpers
  templates/admin/ page layouts and conversation transcript
  static/super_admin/ stylesheet, keyboard shortcuts and icons
  tests.py         admin pages, filtering and access checks
ai_employee/       settings, URLs, pagination
frontend/
  src/pages/       Login, Signup, Home (overview), Orders, OrderDetail, AgentLogs
  src/components/  AppLayout, Header, ShippingLabel, DeliveryArt (3D drawings), ChatSupport, AgentLogCharts, ...
  src/index.css    theme tokens for light and dark
  src/App.css      component styles and animations
docker/            backend entrypoint: wait for MySQL, migrate, seed, run
```

## Development

Run the admin, support and API tests offline from the project root with the virtual environment active.
These tests use a temporary database and mock provider responses.

```bash
DB_ENGINE=django.db.backends.sqlite3 DB_NAME=:memory: ANTHROPIC_API_KEY=offline-test python manage.py test super_admin support.tests ai_employee.tests ai_employee.test_integrations
```

To exercise Silk too, prefix that test command with `DEBUG=True ENABLE_SILK=True`. Keep the explicit test labels because the standalone provider scripts in the project root can make paid API calls.

```bash
ruff check .                  # Python lint
cd frontend && npm run lint   # JavaScript lint
cd frontend && npm run build  # production build into frontend/dist
```
