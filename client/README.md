# VitaLink Frontend

This folder contains the Vite frontend for VitaLink. It is a lightweight operator and customer simulator used to exercise the backend APIs during local development.

## What the frontend includes

- An `Operations` screen for internal staff
- A `Customer` screen for simulating customer conversations
- Local session storage for staff login tokens
- Local customer state so test profiles, timelines, and channel activity persist in the browser
- Forms for creating users, creating conversations, sending operator messages, and simulating customer messages
- Dashboard metric loading for authorized roles

## Screens

### Operations

The operations view is intended for authenticated internal users:

- `admin`: can create users, operate conversations, and view dashboard data
- `analyst`: can view users and dashboard data
- `operator`: can create conversations and send operational messages

This screen talks to protected backend endpoints and uses the JWT returned by `POST /auth/login`.

### Customer

The customer view does not require login. It posts directly to `POST /public/customer/messages` and is meant to demonstrate how VitaLink preserves context when the same `customer_id` switches between `sms`, `whatsapp`, and `voice`.

## Local development

1. Install dependencies:

```bash
npm install
```

2. Copy the environment file:

```bash
cp .env.example .env
```

3. Start the dev server:

```bash
npm run dev
```

4. Open:

`http://127.0.0.1:5173`

## Environment variable

- `VITE_API_BASE_URL`: backend base URL for API requests

Default local value:

```bash
VITE_API_BASE_URL=http://127.0.0.1:8000
```

## Project files

- `src/main.js`: application logic, API calls, state management, and view rendering
- `src/styles.css`: frontend styling
- `vite.config.js`: Vite configuration

## Backend dependency

The frontend expects the VitaLink backend to be running and reachable at `VITE_API_BASE_URL`. Without the backend, login, dashboard, customer messaging, and conversation actions will fail.
