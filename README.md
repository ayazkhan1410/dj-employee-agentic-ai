# AI Employee

**An order management app with an AI customer support agent that actually looks things up.** Customers sign in, see their orders and tracking, and chat with "Benjamin", a support agent that calls real backend tools to check order details, delivery status and refund history. Refund requests get escalated to a second "manager" agent that makes the decision. Every step the agent takes is logged and shown on a live dashboard.

Built with Django REST Framework, React (Vite) and OpenRouter LLMs using OpenAI-style tool calling.

![Order with the support chat open](project-images/07-support-chat.png)

## Screenshots

All screenshots are from the running app with the built-in demo data (`seed_demo`).

| Today dashboard | Orders |
|---|---|
| ![Home](project-images/03-home-dashboard.png) | ![Orders](project-images/04-orders.png) |
| **Order detail** | **Agent logs dashboard** |
| ![Order detail](project-images/05-order-detail.png) | ![Agent logs](project-images/06-agent-logs.png) |
| **Sign in** | **Sign up** |
| ![Login](project-images/01-login.png) | ![Signup](project-images/02-signup.png) |
| **Dark mode** | |
| ![Dark mode](project-images/08-dark-mode.png) | |

> The agent logs dashboard fills up once the support agent has handled chats. Live agent replies need an OpenRouter API key (free models work), see [Configuration](#configuration).

## Features

- **Accounts**: sign up and sign in with JWT (SimpleJWT), per-user data
- **Orders**: list with search, status and carrier filters, sorting and pagination; create orders; change status; order detail with items, carrier and tracking
- **Today dashboard**: open orders, what's on the way, recent deliveries
- **AI support chat per order**: the agent only talks about the order it was opened from and trusts only the server's order and user IDs, never IDs typed by the customer
- **Tool calling**: `get_order_details`, `check_delivery_status`, `get_refund_history`, `escalate_to_manager`, up to 5 tool rounds per reply
- **Two-agent refunds**: the support agent hands refund cases to a manager agent, which reviews refund history and returns a final decision with a reason
- **Agent logs dashboard**: every message, tool call, tool result and final reply is stored, with event mix, weekly activity, most used tools and busiest conversations, with live refresh
- **Editable prompts**: agent behaviour lives in `support/system_prompt.md` and `support/manager_prompt.md`
- **Light and dark mode**
- **Django admin** for users, orders, products, refunds, conversations and logs

## Tech stack

| Layer | Tech |
|---|---|
| Backend | Django 6, Django REST Framework, SimpleJWT |
| Database | MySQL 8 (Docker); SQLite works for quick local runs |
| AI | OpenRouter chat completions with tool calling (any OpenAI-compatible model) |
| Frontend | React + Vite |
| Run | Docker Compose (MySQL + backend + frontend) |

## Quick start (Docker)

```bash
cp .env.example .env
# edit .env: set SECRET_KEY, DB_PASSWORD and LANDING_CHAT_SUPPORT_API_KEY

docker compose up --build
```

| Service   | URL                         |
|-----------|-----------------------------|
| Frontend  | http://localhost:3000       |
| Backend   | http://localhost:9000       |
| Admin     | http://localhost:9000/admin |

Demo data and logins are seeded when the backend starts:

| Email               | Password    |
|---------------------|-------------|
| `admin@example.com` | `1234`      |
| `alice@example.com` | `alice1234` |
| `bob@example.com`   | `bob1234`   |
| `cara@example.com`  | `cara1234`  |

Django admin: username `admin` / password `1234`. Change these before deploying anywhere public.

## Local setup without Docker (SQLite)

```bash
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt     # mysqlclient needs MySQL client headers; skip it if you use SQLite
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

# new terminal
cd frontend
npm ci
npm run dev        # http://localhost:3000
```

To use the Docker MySQL from a local shell instead, keep `DB_HOST=127.0.0.1` and `DB_PORT=3307` (Compose publishes MySQL on host port 3307).

## Configuration

| Variable | Purpose |
|---|---|
| `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS` | Django core settings |
| `DB_ENGINE`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST`, `DB_PORT` | Database |
| `CORS_ALLOWED_ORIGINS` | Frontend origins allowed to call the API |
| `LANDING_CHAT_SUPPORT_API_KEY` | OpenRouter API key for the support and manager agents |
| `LANDING_CHAT_MODELS` | Comma-separated OpenRouter model IDs, the first one is used |
| `OPENROUTER_BASE_URL` | Defaults to `https://openrouter.ai/api/v1` |
| `GEMINI_API_KEY`, `GEMINI_MODEL` | Optional, only for `test_gemini.py` |
| `VITE_API_URL` | Backend URL used by the frontend |

### Getting an OpenRouter key

1. Sign in at [openrouter.ai](https://openrouter.ai) and open **Keys**.
2. Create a key and put it in `.env` as `LANDING_CHAT_SUPPORT_API_KEY`.
3. Models ending in `:free` cost nothing and are fine for development.

Never commit `.env`. If a key is ever exposed, delete it and create a new one.

### Optional: Gemini test script

`test_gemini.py` checks a Google Gemini key. Create a free key in [Google AI Studio](https://aistudio.google.com) (Dashboard → API Keys → Create API key, no billing needed), set `GEMINI_API_KEY` in `.env`, then run `python test_gemini.py`. A `503 UNAVAILABLE` means Google is busy, not that the key is wrong; retry or use a lighter model.

## Project layout

- `accounts/`: signup, login (JWT), current user
- `orders/`: products, orders, refunds, dashboard API, `seed_demo` command
- `support/`: conversations, the agent loop (`agent.py`), tools (`tools.py`), prompts, agent logs and dashboard API
- `frontend/`: React UI (pages in `src/pages`, chat widget in `src/components/ChatSupport.jsx`)
