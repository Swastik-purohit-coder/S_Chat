<div align="center">

# S_Chat

**A full-stack, multi-user AI chat platform with real-time SSE streaming, Neon PostgreSQL persistence, and an API-ready FastAPI backend.**

[![Next.js](https://img.shields.io/badge/Next.js-15-0B0D12?style=flat-square&logo=nextdotjs)](https://nextjs.org/)
[![React](https://img.shields.io/badge/React-19-0B0D12?style=flat-square&logo=react)](https://react.dev/)
[![Tailwind CSS](https://img.shields.io/badge/Tailwind_CSS-v4-0B0D12?style=flat-square&logo=tailwindcss)](https://tailwindcss.com/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-0B0D12?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Neon-PostgreSQL-0B0D12?style=flat-square&logo=postgresql)](https://neon.tech/)
[![Ollama](https://img.shields.io/badge/AI-Ollama-0B0D12?style=flat-square)](https://ollama.com/)

</div>

---

## Overview

**S_Chat** combines a responsive dark-mode Next.js workspace with a layered FastAPI backend (`Routes → Middleware → Controllers → Services → Models → Database`), **Neon Serverless PostgreSQL** persistence via SQLAlchemy + Alembic (`pg8000`), and local **Ollama** inference.

### Key Capabilities
- **Real-Time Streaming**: Token-by-token Server-Sent Events (`text/event-stream`) with live reasoning collapse, stop generation, copy, and non-duplicating regenerate.
- **Multi-User Authentication**: Argon2 password hashing, short-lived JWT access tokens (kept in memory), and `HttpOnly` rotating refresh cookies backed by Neon PostgreSQL.
- **Persistent Conversations**: Per-user conversation history, auto-generated titles, search, pin/unpin, rename, delete, and full browser-refresh recovery.
- **Markdown & Syntax Highlighting**: GitHub Flavored Markdown tables, blockquotes, and fenced code blocks with one-click copy.
- **Website-Ready Backend API**: Clean REST + SSE endpoints you can point any external website or client to by swapping a single `API_BASE_URL` after deployment.

---

## Project Structure

```text
ai-chat-platform/
├── backend/
│   ├── alembic/                 # Versioned Neon PostgreSQL migrations
│   ├── app/
│   │   ├── core/                # Config, SQLAlchemy + pg8000 engine, Argon2/JWT security, exceptions
│   │   ├── middleware/          # Request ID, rate limiting, global error handler
│   │   ├── models/              # User, RefreshToken, Conversation, Message ORM models
│   │   ├── schemas/             # Pydantic request/response DTOs
│   │   ├── services/            # Auth, conversation, chat persistence, Ollama async client
│   │   ├── controllers/         # Request orchestration & ownership checks
│   │   ├── routes/              # /api/v1/auth, /api/v1/conversations, /api/v1/chat
│   │   └── main.py              # FastAPI app, lifespan warm-up, CORS, health checks
│   ├── .env.example
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── app/                 # Next.js 15 App Router (/, /login, /register, /profile, /api/auth/*)
    │   ├── components/          # Sidebar, chat thread, Markdown renderer, AuthShell, BrandLogo
    │   ├── contexts/            # AuthContext (session restore & token refresh)
    │   ├── hooks/               # useChatStore (Neon-synced chat state & SSE consumer)
    │   └── lib/                 # Centralized auth-api.ts, chat-api.ts, chat-config.ts
    ├── .env.example
    └── package.json
```

---

## Quick Start (Local Development)

### 1. Backend Setup (FastAPI + Neon + Ollama)

Ensure [Ollama](https://ollama.com/) is running locally (`http://127.0.0.1:11434`) with your configured model pulled (for example, `ollama pull qwen3:4b`).

```powershell
cd backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
```

Create `backend/.env` from `backend/.env.example` and set your values:

```env
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen3:4b
FRONTEND_URL=http://localhost:3000
JWT_SECRET_KEY=your-long-random-secret-key
DATABASE_URL=postgresql://USER:PASSWORD@your-neon-pooler-host.neon.tech/neondb?sslmode=require
```

Run migrations and start FastAPI:

```powershell
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

### 2. Frontend Setup (Next.js 15)

Create `frontend/.env.local` from `frontend/.env.example`:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8001
```

Install dependencies and start the dev server:

```powershell
cd frontend
npm install
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).

---

## Production Deployment

**Frontend**
- URL: https://s-chat-iota.vercel.app
- Hosting: Vercel

**Backend (Auth & Conversation Management)**
- URL: https://s-chat-3ijy.vercel.app
- Hosting: Vercel
- Framework: FastAPI (`app.main:app`)

**EC2 AI Inference Backend (Streaming & Long Generations)**
- URL: https://ip-172-31-32-183.tail02d093.ts.net
- Hosting: AWS EC2 (`127.0.0.1:8080` behind Tailscale Funnel -> local Ollama `127.0.0.1:11434`)
- Entrypoint: `app.ec2_chat_app:app`

**Backend Health Endpoints**
- https://s-chat-3ijy.vercel.app/health
- https://s-chat-3ijy.vercel.app/health/ready
- https://ip-172-31-32-183.tail02d093.ts.net/health
- https://ip-172-31-32-183.tail02d093.ts.net/health/ready

**Production Environment Configuration**

Frontend Vercel environment variables:
- `NEXT_PUBLIC_API_URL=https://s-chat-3ijy.vercel.app` (Auth & Conversations)
- `NEXT_PUBLIC_CHAT_API_URL=https://ip-172-31-32-183.tail02d093.ts.net` (Direct EC2 SSE Chat Streaming — bypasses Vercel's 60-second limit)

> **Note:** Updating `.env.example` or local `.env` files does not update Vercel automatically. Configure both `NEXT_PUBLIC_API_URL` and `NEXT_PUBLIC_CHAT_API_URL` in the Vercel Dashboard for the frontend project and redeploy.

Backend Vercel & EC2 environment variables (names only; configure values securely and never commit secrets):
- `ENVIRONMENT`
- `DATABASE_URL`
- `JWT_SECRET_KEY`
- `FRONTEND_URL`
- `CORS_ORIGINS`
- `COOKIE_SECURE`
- `COOKIE_SAMESITE`
- `OLLAMA_BASE_URL` (`http://127.0.0.1:11434` on EC2)
- `OLLAMA_API_KEY`
- `OLLAMA_MODEL`
- `OLLAMA_THINK`
- `OLLAMA_THINK_PARAM_MODE`
- `OLLAMA_WARMUP_ON_STARTUP`
- `OLLAMA_TIMEOUT_SECONDS`
- `OLLAMA_NUM_CTX`
- `OLLAMA_NUM_PREDICT`
- `OLLAMA_GREETING_NUM_PREDICT`

> **Architecture Note:** Chat inference (`/api/v1/chat/*`) is disabled on Vercel (`410 Gone`) and runs exclusively on the EC2 FastAPI service (`app.ec2_chat_app:app`) bound to `127.0.0.1:8080` behind Tailscale Funnel, while Ollama remains bound strictly to `127.0.0.1:11434` on EC2.

---

## Backend API Base URL & Deployment Configuration

To connect **S_Chat** or **any external website** to this backend after deploying, replace the base URL below with your deployed backend domain:

| Environment | `API_BASE_URL` | Interactive Docs (Swagger) |
| :--- | :--- | :--- |
| **Local Development** | `http://127.0.0.1:8001` | `http://127.0.0.1:8001/docs` |
| **Production (Vercel)** | `https://s-chat-3ijy.vercel.app` | `https://s-chat-3ijy.vercel.app/docs` |

### Updating Allowed Website Origins (CORS)

1. **For your own frontend**: Set `FRONTEND_URL=https://s-chat-iota.vercel.app` on the backend and `NEXT_PUBLIC_API_URL=https://s-chat-3ijy.vercel.app` on the frontend in Vercel Dashboard.
2. **To allow external websites (another site using this backend as a chatbot)**: Add your website's origin(s) to the `CORS_ORIGINS` environment variable on the backend Vercel project (comma-separated, no trailing slash — e.g. `https://s-chat-iota.vercel.app,https://your-other-site.com`) and redeploy.  
   *(Note: Keep explicit origins rather than `"*"` when `allow_credentials=True` is enabled so cookies and `Authorization` headers work cleanly across browsers.)*
3. **Production HTTPS Cookies**: Set `COOKIE_SECURE=true` in production (and `COOKIE_SAMESITE=none` only if an external browser site calls `/api/v1/auth/refresh` cross-site with cookies instead of using a server-side proxy).

---

## Backend API Reference

Replace `{{API_BASE_URL}}` with `http://127.0.0.1:8001` locally or your deployed URL (e.g. `https://api.your-domain.com`).

### Health & Status
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `{{API_BASE_URL}}/health` | Public | Backend liveness check |
| `GET` | `{{API_BASE_URL}}/health/ready` | Public | Verifies Neon PostgreSQL (`SELECT 1`) |

### Authentication (`/api/v1/auth`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `{{API_BASE_URL}}/api/v1/auth/register` | Public | Create user account; returns `access_token` + `HttpOnly` refresh cookie |
| `POST` | `{{API_BASE_URL}}/api/v1/auth/login` | Public | Authenticate user; returns `access_token` + `HttpOnly` refresh cookie |
| `POST` | `{{API_BASE_URL}}/api/v1/auth/refresh` | Cookie / Body | Rotate refresh token and issue a fresh `access_token` |
| `POST` | `{{API_BASE_URL}}/api/v1/auth/logout` | Cookie / Body | Revoke active refresh session |
| `GET` | `{{API_BASE_URL}}/api/v1/auth/me` | Bearer JWT | Get current authenticated user profile |
| `PATCH` | `{{API_BASE_URL}}/api/v1/auth/me` | Bearer JWT | Update display name or user preferences |

### Conversations (`/api/v1/conversations`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `GET` | `{{API_BASE_URL}}/api/v1/conversations/` | Bearer JWT | List/search authenticated user's conversations (`?search=&limit=&offset=`) |
| `POST` | `{{API_BASE_URL}}/api/v1/conversations/` | Bearer JWT | Create a new conversation |
| `GET` | `{{API_BASE_URL}}/api/v1/conversations/{id}` | Bearer JWT | Fetch owned conversation metadata + ordered messages |
| `PATCH` | `{{API_BASE_URL}}/api/v1/conversations/{id}` | Bearer JWT | Rename, pin, archive, or update system prompt |
| `DELETE` | `{{API_BASE_URL}}/api/v1/conversations/{id}` | Bearer JWT | Delete conversation and cascade messages |

### Chat & Streaming (`/api/v1/chat`)
| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `{{API_BASE_URL}}/api/v1/chat/` | Bearer JWT | Single JSON response (`{ "success": true, "reply": "...", "conversation_id": "..." }`) |
| `POST` | `{{API_BASE_URL}}/api/v1/chat/stream` | Bearer JWT | Real-time SSE stream (`meta`, `thinking`, `delta`, `done`, `error`) |
| `POST` | `{{API_BASE_URL}}/api/v1/chat/regenerate` | Bearer JWT | Stream a regenerated assistant reply without duplicating the user turn |

---

## Integrating This Backend Into Any Website (Chatbot Process)

If you want to embed **S_Chat** as a chatbot inside **another website or project**, use the deployed backend base URL **`https://s-chat-3ijy.vercel.app`** (or `http://127.0.0.1:8001` during local development) and follow this process:

### Which Backend Endpoints to Use

| Step | Purpose | Endpoint |
| :--- | :--- | :--- |
| **1. Allow Website (CORS)** | Whitelist your other website's origin | Add origin to `CORS_ORIGINS` in Backend Vercel Env Vars (skip if calling from a backend server) |
| **2. Authenticate** | Register or log in to obtain `access_token` | `POST https://s-chat-3ijy.vercel.app/api/v1/auth/register` or `POST https://s-chat-3ijy.vercel.app/api/v1/auth/login` |
| **3. Send Message (Standard JSON)** | Simplest chatbot request/response | `POST https://s-chat-3ijy.vercel.app/api/v1/chat/` |
| **3. Send Message (Streaming SSE)** | Real-time token-by-token typing response | `POST https://s-chat-3ijy.vercel.app/api/v1/chat/stream` |
| **4. Continue Thread** | Reuse the returned `conversation_id` on next message | Pass `"conversation_id": "<uuid>"` in the `/api/v1/chat/` or `/api/v1/chat/stream` body |
| **5. Load / Manage History** | Fetch past chats or regenerate last reply | `GET /api/v1/conversations/`, `GET /api/v1/conversations/{id}`, `POST /api/v1/chat/regenerate` |

> **Prerequisites for Production:**
> - Browser clients must be listed in `CORS_ORIGINS` on the backend Vercel project (`https://s-chat-3ijy.vercel.app`).
> - Live AI responses require `OLLAMA_BASE_URL` on the backend Vercel project to point to a reachable, authenticated HTTPS Ollama server.

### 1. Authenticate & Get an Access Token (Browser `fetch`)

```js
// Use your deployed backend URL (or "http://127.0.0.1:8001" locally)
const API_BASE_URL = "https://s-chat-3ijy.vercel.app";

async function loginToSChat(email, password) {
  const res = await fetch(`${API_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    credentials: "include",
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) throw new Error(`Login failed: ${res.status}`);
  const data = await res.json();
  return data.access_token; // Store in memory on your client
}
```

### 2. Standard JSON Chat Request (`POST /api/v1/chat/`)

```js
const API_BASE_URL = "https://s-chat-3ijy.vercel.app";

async function sendChatMessage(accessToken, message, conversationId = null) {
  const res = await fetch(`${API_BASE_URL}/api/v1/chat/`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({
      message,
      ...(conversationId ? { conversation_id: conversationId } : {}),
    }),
  });

  if (!res.ok) {
    const err = await res.json().catch(() => ({}));
    throw new Error(err.detail || `HTTP ${res.status}`);
  }

  // Returns { success: true, reply: "...", conversation_id: "...", user_message_id: "...", assistant_message_id: "..." }
  return await res.json();
}
```

### 3. Streaming Chat Request (`POST /api/v1/chat/stream` via SSE)

```js
const API_BASE_URL = "https://s-chat-3ijy.vercel.app";

async function streamChatMessage(accessToken, message, conversationId, onDelta) {
  const res = await fetch(`${API_BASE_URL}/api/v1/chat/stream`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Accept: "text/event-stream",
      Authorization: `Bearer ${accessToken}`,
    },
    body: JSON.stringify({
      message,
      ...(conversationId ? { conversation_id: conversationId } : {}),
    }),
  });

  if (!res.ok || !res.body) throw new Error(`HTTP ${res.status}`);

  const reader = res.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";

  while (true) {
    const { value, done } = await reader.read();
    if (done) break;

    buffer += decoder.decode(value, { stream: true });
    const frames = buffer.split(/\r?\n\r?\n/);
    buffer = frames.pop() ?? "";

    for (const frame of frames) {
      let eventName = "message";
      let dataLine = "";
      for (const line of frame.split(/\r?\n/)) {
        if (line.startsWith("event:")) eventName = line.slice(6).trim();
        if (line.startsWith("data:")) dataLine += line.slice(5).trimStart();
      }
      if (!dataLine) continue;
      const payload = JSON.parse(dataLine);
      if (eventName === "delta") onDelta(payload.delta);
      if (eventName === "error") throw new Error(payload.message);
    }
  }
}
```

### 4. Quick cURL Test

```bash
# 1. Login and copy access_token
curl -X POST https://s-chat-3ijy.vercel.app/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPassword123"}'

# 2. Send a chat message
curl -X POST https://s-chat-3ijy.vercel.app/api/v1/chat/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -d '{"message":"Hello S_Chat!"}'
```
