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

## Backend API Base URL & Deployment Configuration

To connect **S_Chat** or **any external website** to this backend after deploying, replace the base URL below with your deployed backend domain:

| Environment | `API_BASE_URL` | Interactive Docs (Swagger) |
| :--- | :--- | :--- |
| **Local Development** | `http://127.0.0.1:8001` | `http://127.0.0.1:8001/docs` |
| **After Deployment (Example)** | `https://api.your-domain.com` | `https://api.your-domain.com/docs` |

### Updating Allowed Website Origins (CORS)

1. **For your own frontend**: Set `FRONTEND_URL` in `backend/.env` to your deployed website URL (e.g. `https://your-website.com`) and set `NEXT_PUBLIC_API_URL` in `frontend/.env.local` to your deployed backend URL.
2. **To allow multiple external websites**: Update `allowed_origins` in [backend/app/main.py](file:///c:/PROJECTS/ai-chat-platform/backend/app/main.py) to include every allowed website origin (for example `["https://site-a.com", "https://site-b.com"]`).  
   *(Note: Keep explicit origins rather than `"*"` when `allow_credentials=True` is enabled so cookies and `Authorization` headers work cleanly across browsers.)*
3. **Production HTTPS Cookies**: Set `COOKIE_SECURE=true` in `backend/.env` when serving over HTTPS (and `COOKIE_SAMESITE=none` if the external site calls `/api/v1/auth/refresh` cross-site with credentials).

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

## Integrating This Backend Into Any Website

Change **only `API_BASE_URL`** in the snippets below after deploying your FastAPI backend.

### 1. Authenticate & Get an Access Token (Browser `fetch`)

```js
// Change this to your deployed backend URL (e.g. "https://api.your-domain.com")
const API_BASE_URL = "http://127.0.0.1:8001";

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
const API_BASE_URL = "http://127.0.0.1:8001";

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
const API_BASE_URL = "http://127.0.0.1:8001";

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
curl -X POST http://127.0.0.1:8001/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPassword123"}'

# 2. Send a chat message
curl -X POST http://127.0.0.1:8001/api/v1/chat/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -d '{"message":"Hello S_Chat!"}'
```
