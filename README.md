<div align="center">

# S_Chat

**A multi-user AI chat platform with real-time Server-Sent Events (SSE) streaming, Neon PostgreSQL persistence, and a split Vercel + EC2 FastAPI architecture.**

[![Live App](https://img.shields.io/badge/Live_App-s--chat--iota.vercel.app-0B0D12?style=flat-square)](https://s-chat-iota.vercel.app)
[![Next.js](https://img.shields.io/badge/Next.js-15-0B0D12?style=flat-square&logo=nextdotjs)](https://nextjs.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Python-0B0D12?style=flat-square&logo=fastapi)](https://fastapi.tiangolo.com/)
[![PostgreSQL](https://img.shields.io/badge/Neon-PostgreSQL-0B0D12?style=flat-square&logo=postgresql)](https://neon.tech/)
[![Ollama](https://img.shields.io/badge/AI-Ollama_Qwen3_4B-0B0D12?style=flat-square)](https://ollama.com/)

</div>

---

## Overview

**S_Chat** is a production-oriented AI chat web application built with Next.js 15, Python FastAPI, Neon Serverless PostgreSQL, and self-hosted Ollama (`qwen3:4b`) inference.

- **Web Application:** [https://s-chat-iota.vercel.app](https://s-chat-iota.vercel.app)
- **Authentication & History API:** [https://s-chat-3ijy.vercel.app](https://s-chat-3ijy.vercel.app)
- **AI Chat & Streaming API:** [https://ip-172-31-32-183.tail02d093.ts.net](https://ip-172-31-32-183.tail02d093.ts.net)

### Key Features

- **Real-Time Streaming:** Progressive token delivery via SSE (`text/event-stream`) with stream interruption handling, stop generation, copy, and non-duplicating regeneration.
- **Unbounded Inference Duration:** Chat inference and streaming run directly on AWS EC2 (`127.0.0.1:8080` behind Tailscale Funnel -> local Ollama `127.0.0.1:11434`), eliminating Vercel's 60-second serverless execution limit for long explanations and code generation.
- **Multi-User Authentication & Isolation:** Argon2 password hashing, short-lived Bearer JWT access tokens, rotating `HttpOnly` refresh cookies, and strict per-user ownership checks in Neon PostgreSQL.
- **Markdown & Code Rendering:** GitHub Flavored Markdown formatting with syntax-highlighted code blocks.

---

## Architecture & Service Endpoints

| Component | Base URL | Hosting / Entrypoint | Purpose |
| :--- | :--- | :--- | :--- |
| **Frontend UI** | `https://s-chat-iota.vercel.app` | Vercel (`Next.js 15`) | Chat workspace, auth UI, conversation sidebar |
| **Core Backend** | `https://s-chat-3ijy.vercel.app` | Vercel (`app.main:app`) | User auth, JWT/refresh sessions, conversation CRUD |
| **Inference Backend** | `https://ip-172-31-32-183.tail02d093.ts.net` | AWS EC2 via Tailscale Funnel (`app.ec2_chat_app:app`) | Chat completions, SSE streaming, regeneration |
| **Database** | Managed Cloud | Neon Serverless PostgreSQL | Users, refresh tokens, conversations, messages |

### Health Endpoints

- Core API liveness & DB check: `https://s-chat-3ijy.vercel.app/health` · `https://s-chat-3ijy.vercel.app/health/ready`
- Inference API liveness, DB & Ollama check: `https://ip-172-31-32-183.tail02d093.ts.net/health` · `https://ip-172-31-32-183.tail02d093.ts.net/health/ready`

---

## Integrating This Backend Into Your Chatbot

To connect an external website, app, or custom chatbot widget to the S_Chat backend:

1. **Authenticate** against `https://s-chat-3ijy.vercel.app` to obtain a Bearer `access_token`.
2. **Send chat messages** to the EC2 inference endpoint `https://ip-172-31-32-183.tail02d093.ts.net`:
   - `POST https://ip-172-31-32-183.tail02d093.ts.net/api/v1/chat/` for a standard JSON response.
   - `POST https://ip-172-31-32-183.tail02d093.ts.net/api/v1/chat/stream` for real-time SSE token streaming.
3. **Preserve context** across turns by passing the returned `conversation_id` in subsequent chat requests.
4. **CORS requirement:** If calling directly from browser JavaScript on another domain, add that domain's origin (e.g. `https://your-site.com`) to `CORS_ORIGINS` on both the Vercel and EC2 backend configurations. Server-side requests require no CORS changes.

### JavaScript Integration Example

```js
const AUTH_BASE_URL = "https://s-chat-3ijy.vercel.app";
const CHAT_BASE_URL = "https://ip-172-31-32-183.tail02d093.ts.net";

// 1. Authenticate and retrieve an access token
async function authenticate(email, password) {
  const res = await fetch(`${AUTH_BASE_URL}/api/v1/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });

  if (!res.ok) throw new Error(`Authentication failed: HTTP ${res.status}`);
  const data = await res.json();
  return data.access_token;
}

// 2. Option A — Standard JSON chatbot reply
async function sendChatMessage(accessToken, message, conversationId = null) {
  const res = await fetch(`${CHAT_BASE_URL}/api/v1/chat/`, {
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
    throw new Error(err.detail || `Chat request failed: HTTP ${res.status}`);
  }

  // Returns { success, reply, conversation_id, user_message_id, assistant_message_id }
  return await res.json();
}

// 3. Option B — Real-time SSE streaming chatbot reply
async function streamChatMessage(accessToken, message, conversationId, onDelta) {
  const res = await fetch(`${CHAT_BASE_URL}/api/v1/chat/stream`, {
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

  if (!res.ok || !res.body) throw new Error(`Stream failed: HTTP ${res.status}`);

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
        if (!line || line.startsWith(":")) continue; // Skip SSE heartbeats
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

### Quick cURL Verification

```bash
# 1. Log in and copy access_token
curl -X POST https://s-chat-3ijy.vercel.app/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{"email":"you@example.com","password":"YourPassword123"}'

# 2. Send a chatbot message
curl -X POST https://ip-172-31-32-183.tail02d093.ts.net/api/v1/chat/ \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer YOUR_ACCESS_TOKEN" \
  -d '{"message":"Hello S_Chat!"}'
```

---

## API Reference

### Authentication & Conversations (`https://s-chat-3ijy.vercel.app`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/auth/register` | Public | Register user account; returns `access_token` |
| `POST` | `/api/v1/auth/login` | Public | Authenticate user; returns `access_token` |
| `POST` | `/api/v1/auth/refresh` | Cookie / Body | Refresh access token |
| `POST` | `/api/v1/auth/logout` | Cookie / Body | Revoke refresh session |
| `GET` / `PATCH` | `/api/v1/auth/me` | Bearer JWT | Read or update current user profile |
| `GET` / `POST` | `/api/v1/conversations/` | Bearer JWT | List/search or create conversations |
| `GET` / `PATCH` / `DELETE` | `/api/v1/conversations/{id}` | Bearer JWT | Fetch messages, rename/pin, or delete a conversation |

### AI Chat & Streaming (`https://ip-172-31-32-183.tail02d093.ts.net`)

| Method | Endpoint | Auth | Description |
| :--- | :--- | :--- | :--- |
| `POST` | `/api/v1/chat/` | Bearer JWT | Synchronous JSON response with persisted conversation/message IDs |
| `POST` | `/api/v1/chat/stream` | Bearer JWT | Incremental SSE stream (`meta`, `delta`, `done`, `error`) |
| `POST` | `/api/v1/chat/regenerate` | Bearer JWT | Regenerate the latest assistant reply without duplicating the user turn |

---

## Repository Structure

```text
ai-chat-platform/
├── backend/
│   ├── alembic/                 # PostgreSQL schema migrations
│   ├── app/
│   │   ├── core/                # Configuration, database engine, JWT/Argon2 security, exceptions
│   │   ├── middleware/          # ASGI request ID and rate limiting
│   │   ├── models/              # User, RefreshToken, Conversation, Message models
│   │   ├── schemas/             # Pydantic validation schemas
│   │   ├── services/            # Auth, conversation, chat orchestration, Ollama async client
│   │   ├── controllers/         # HTTP request controllers & SSE streaming
│   │   ├── routes/              # API routers (/auth, /conversations, /chat)
│   │   ├── main.py              # Core FastAPI entrypoint (Vercel)
│   │   └── ec2_chat_app.py      # Dedicated streaming inference entrypoint (EC2)
│   ├── .env.example
│   └── requirements.txt
└── frontend/
    ├── src/
    │   ├── app/                 # Next.js 15 App Router pages & /api/auth proxy
    │   ├── components/          # Chat workspace, sidebar, Markdown renderer, auth UI
    │   ├── contexts/            # Auth session context
    │   ├── hooks/               # Chat store & SSE state management
    │   └── lib/                 # API clients (auth-api.ts, chat-api.ts)
    ├── .env.example
    └── package.json
```

---

## Local Development

### Prerequisites

- Node.js 20+, Python 3.12+, a Neon PostgreSQL database, and [Ollama](https://ollama.com/) (`ollama pull qwen3:4b`).

### 1. Backend

```powershell
cd backend
.\venv\Scripts\python.exe -m pip install -r requirements.txt
# Copy backend/.env.example to backend/.env and configure DATABASE_URL and JWT_SECRET_KEY
.\venv\Scripts\python.exe -m alembic upgrade head
.\venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8001
```

### 2. Frontend

```powershell
cd frontend
npm install
# Set NEXT_PUBLIC_API_URL=http://127.0.0.1:8001 in frontend/.env.local
npm run dev
```

Open [http://localhost:3000](http://localhost:3000).
