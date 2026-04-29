# VitaLink

VitaLink is an AI-assisted customer support platform for handling conversations across `sms`, `whatsapp`, and `voice`. The backend exposes APIs for internal operators and a public customer messaging flow, keeps message history tied to a shared `customer_id`, and can continue the same customer issue across channels instead of starting over each time.

## What VitaLink does

- Accepts inbound customer messages from SMS, WhatsApp, and voice-style events
- Creates and reuses conversations per customer and channel
- Pulls prior customer history so replies can preserve context across channels
- Flags likely human handoff requests when messages include escalation signals such as complaints, refunds, or explicit requests for an agent
- Stores users, conversations, messages, and audit logs in PostgreSQL
- Provides role-based access for `admin`, `analyst`, and `operator`
- Exposes dashboard summary metrics for conversations, escalations, daily messages, and channel breakdown
- Uses Azure OpenAI through Semantic Kernel when configured, with a deterministic demo reply fallback when Azure credentials are missing

## Backend structure

- `app/api/routes.py`: auth, customer messaging, conversation, webhook, user, and dashboard endpoints
- `app/services/conversation_service.py`: conversation creation, message handling, memory lookup, handoff detection
- `app/services/semantic_kernel_service.py`: Azure OpenAI + Semantic Kernel response generation
- `app/services/auth_service.py`: login and JWT issuance
- `app/repositories/postgres_repository.py`: PostgreSQL persistence layer
- `app/templates/dashboard.html`: server-rendered admin dashboard shell
- `client/`: Vite frontend for operations and customer simulation

## Main flows

### Customer flow

Customers can send messages to `POST /public/customer/messages` with a `customer_id`, channel, and message content. VitaLink will create or reuse the relevant conversation, load recent customer history across prior interactions, generate a reply, and return the updated conversation plus the message result.

### Operations flow

Internal staff authenticate with `POST /auth/login`, receive a JWT, and then use protected endpoints to create users, create conversations, send messages, post simulated voice events, and view dashboard metrics.

## API highlights

- `POST /auth/login`
- `GET /health`
- `POST /public/customer/messages`
- `POST /api/users`
- `GET /api/users`
- `POST /api/conversations`
- `POST /api/conversations/{conversation_id}/messages`
- `POST /api/webhooks/voice/events`
- `GET /api/dashboard/summary`

## Local setup

### Backend

1. Create and activate a virtual environment.
2. Install dependencies:

```bash
pip install -r requirements.txt
```

3. Copy the environment template:

```bash
cp .env.example .env
```

4. Set at minimum:

- `POSTGRES_DB_URL` or `DATABASE_URL`
- `JWT_SECRET_KEY`

Optional Azure AI settings:

- `AZURE_OPENAI_ENDPOINT`
- `AZURE_OPENAI_API_KEY`
- `AZURE_OPENAI_CHAT_DEPLOYMENT`

5. Start the API:

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000
```

6. Create the first admin user:

```bash
python -m app.bootstrap_admin --email admin@example.com --full-name "Platform Admin"
```

Backend URLs:

- API: `http://127.0.0.1:8000`
- Dashboard: `http://127.0.0.1:8000/dashboard`

### Frontend

See [`client/README.md`](client/README.md) for frontend-specific details.

Quick start:

```bash
cd client
npm install
cp .env.example .env
npm run dev
```

Default frontend URL: `http://127.0.0.1:5173`

## Environment notes

- The backend requires a real `JWT_SECRET_KEY`; placeholder values are rejected at startup.
- CORS defaults already allow the local Vite development URLs.
- If Azure OpenAI settings are not provided, VitaLink still runs in demo mode and returns a predictable fallback response.

## Testing

There is a backend test module in `tests/test_auth_flow.py` covering login, role enforcement, operator access, and customer context preservation across channels.
