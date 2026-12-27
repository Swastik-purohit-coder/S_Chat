import { getAccessToken, refreshAccessToken } from "@/lib/auth-api";
import type {
  Conversation,
  Message,
  MessageRole,
  MessageStatus,
} from "@/types/chat";

const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_URL?.trim() || "http://127.0.0.1:8001"
).replace(/\/+$/, "");

function resolveChatApiBaseUrl(apiBaseUrl: string): string | null {
  const explicitChatUrl = process.env.NEXT_PUBLIC_CHAT_API_URL
    ?.trim()
    .replace(/\/+$/, "");
  if (explicitChatUrl) {
    return explicitChatUrl;
  }

  // Allow sharing API_BASE_URL only for local single-server development.
  // Production deployments must specify NEXT_PUBLIC_CHAT_API_URL so chat
  // inference never silently falls back to Vercel's 60s serverless limit.
  try {
    const parsed = new URL(apiBaseUrl);
    if (
      parsed.hostname === "localhost" ||
      parsed.hostname === "127.0.0.1" ||
      parsed.hostname === "::1"
    ) {
      return apiBaseUrl;
    }
  } catch {
    // Unparseable base URL
  }

  return null;
}

const CHAT_API_BASE_URL = resolveChatApiBaseUrl(API_BASE_URL);

export const IS_CHAT_ENDPOINT_CONFIGURED = CHAT_API_BASE_URL !== null;
export const CHAT_API_ENDPOINT = CHAT_API_BASE_URL
  ? `${CHAT_API_BASE_URL}/api/v1/chat/`
  : "";
export const CHAT_STREAM_ENDPOINT = CHAT_API_BASE_URL
  ? `${CHAT_API_BASE_URL}/api/v1/chat/stream`
  : "";
export const CHAT_REGENERATE_ENDPOINT = CHAT_API_BASE_URL
  ? `${CHAT_API_BASE_URL}/api/v1/chat/regenerate`
  : "";
export const CONVERSATIONS_ENDPOINT = `${API_BASE_URL}/api/v1/conversations/`;

export type ChatErrorKind =
  | "network"
  | "http"
  | "provider"
  | "empty_response"
  | "aborted";

export interface ChatHistoryItem {
  role: "user" | "assistant";
  content: string;
}

export class ChatApiError extends Error {
  readonly kind: ChatErrorKind;
  readonly status?: number;

  constructor(message: string, kind: ChatErrorKind, status?: number) {
    super(message);
    this.name = "ChatApiError";
    this.kind = kind;
    this.status = status;
  }
}

interface BackendErrorPayload {
  detail?: string;
  error?: {
    code?: string;
    message?: string;
  };
}

interface BackendMessageDto {
  id: string;
  conversation_id: string;
  sequence_num: number;
  role: string;
  content: string;
  thinking_content?: string | null;
  model?: string | null;
  status: string;
  error_message?: string | null;
  created_at: string;
}

interface BackendConversationSummaryDto {
  id: string;
  title: string;
  model: string;
  system_prompt?: string | null;
  is_pinned: boolean;
  is_archived: boolean;
  created_at: string;
  updated_at: string;
}

interface BackendConversationDetailDto extends BackendConversationSummaryDto {
  messages: BackendMessageDto[];
  total_messages: number;
}

interface BackendPaginatedConversationsDto {
  items: BackendConversationSummaryDto[];
  total: number;
  limit: number;
  offset: number;
}

export interface StreamMetaEvent {
  model?: string;
  conversationId?: string;
  userMessageId?: string;
  assistantMessageId?: string;
  title?: string;
}

export interface StreamDoneEvent {
  conversationId?: string;
  messageId?: string;
  promptTokens?: number;
  completionTokens?: number;
}

export interface StreamChatOptions {
  signal?: AbortSignal;
  conversationId?: string | null;
  history?: ChatHistoryItem[];
  onMeta?: (meta: StreamMetaEvent) => void;
  onThinking?: (delta: string) => void;
  onDelta?: (delta: string) => void;
  onDone?: (done: StreamDoneEvent) => void;
}

function mapMessageDto(dto: BackendMessageDto): Message {
  const role: MessageRole = dto.role === "user" ? "user" : "assistant";
  const status: MessageStatus =
    dto.status === "streaming" ||
    dto.status === "stopped" ||
    dto.status === "error"
      ? dto.status
      : "completed";

  return {
    id: dto.id,
    role,
    content: dto.content ?? "",
    thinking: dto.thinking_content ?? undefined,
    createdAt: dto.created_at,
    model: dto.model ?? undefined,
    status,
    errorMessage: dto.error_message ?? undefined,
  };
}

function mapConversationSummaryDto(
  dto: BackendConversationSummaryDto,
  messages: Message[] = []
): Conversation {
  return {
    id: dto.id,
    title: dto.title,
    model: dto.model,
    isPinned: dto.is_pinned,
    createdAt: dto.created_at,
    updatedAt: dto.updated_at,
    messages,
  };
}

async function parseErrorResponse(response: Response): Promise<ChatApiError> {
  let detail = `Request failed with HTTP ${response.status}.`;
  try {
    const payload = (await response.json()) as BackendErrorPayload;
    if (typeof payload?.detail === "string" && payload.detail.trim()) {
      detail = payload.detail.trim();
    } else if (
      typeof payload?.error?.message === "string" &&
      payload.error.message.trim()
    ) {
      detail = payload.error.message.trim();
    }
  } catch {
    // Ignore non-JSON body
  }

  const kind: ChatErrorKind =
    response.status === 502 ||
    response.status === 503 ||
    response.status === 504 ||
    response.status === 429
      ? "provider"
      : "http";
  return new ChatApiError(detail, kind, response.status);
}

async function requestJson<T>(
  url: string,
  init: RequestInit = {},
  allowRefresh = true
): Promise<T> {
  const buildHeaders = (token: string | null) => {
    const h = new Headers(init.headers);
    if (token) {
      h.set("Authorization", `Bearer ${token}`);
    }
    return h;
  };

  let response: Response;
  try {
    response = await fetch(url, {
      ...init,
      headers: buildHeaders(getAccessToken()),
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ChatApiError("Request cancelled.", "aborted");
    }
    throw new ChatApiError(
      "Unable to reach the S_Chat service. Please check your connection and try again.",
      "network"
    );
  }

  if (response.status === 401 && allowRefresh) {
    const refreshed = await refreshAccessToken();
    if (refreshed?.access_token) {
      return requestJson<T>(url, init, false);
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  try {
    return (await response.json()) as T;
  } catch {
    throw new ChatApiError(
      "Backend returned an invalid JSON response.",
      "http",
      response.status
    );
  }
}

export async function fetchConversations(
  options: { search?: string; limit?: number; offset?: number; signal?: AbortSignal } = {}
): Promise<{ items: Conversation[]; total: number }> {
  const params = new URLSearchParams();
  if (options.search?.trim()) {
    params.set("search", options.search.trim());
  }
  if (options.limit !== undefined) {
    params.set("limit", String(options.limit));
  }
  if (options.offset !== undefined) {
    params.set("offset", String(options.offset));
  }

  const qs = params.toString();
  const url = qs ? `${CONVERSATIONS_ENDPOINT}?${qs}` : CONVERSATIONS_ENDPOINT;
  const data = await requestJson<BackendPaginatedConversationsDto>(url, {
    method: "GET",
    signal: options.signal,
  });

  return {
    items: data.items.map((item) => mapConversationSummaryDto(item)),
    total: data.total,
  };
}

export async function createConversation(
  payload: { title?: string; model?: string; system_prompt?: string } = {}
): Promise<Conversation> {
  const data = await requestJson<BackendConversationSummaryDto>(
    CONVERSATIONS_ENDPOINT,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return mapConversationSummaryDto(data);
}

export async function fetchConversationDetail(
  conversationId: string,
  signal?: AbortSignal
): Promise<Conversation> {
  const data = await requestJson<BackendConversationDetailDto>(
    `${CONVERSATIONS_ENDPOINT}${encodeURIComponent(conversationId)}`,
    {
      method: "GET",
      signal,
    }
  );
  return mapConversationSummaryDto(data, data.messages.map(mapMessageDto));
}

export async function updateConversation(
  conversationId: string,
  payload: { title?: string; is_pinned?: boolean; is_archived?: boolean }
): Promise<Conversation> {
  const data = await requestJson<BackendConversationSummaryDto>(
    `${CONVERSATIONS_ENDPOINT}${encodeURIComponent(conversationId)}`,
    {
      method: "PATCH",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    }
  );
  return mapConversationSummaryDto(data);
}

export async function deleteConversationApi(
  conversationId: string
): Promise<void> {
  await requestJson<{ success: boolean }>(
    `${CONVERSATIONS_ENDPOINT}${encodeURIComponent(conversationId)}`,
    { method: "DELETE" }
  );
}

function parseSseFrame(
  rawFrame: string
): { event: string; data: Record<string, unknown> } | null {
  const lines = rawFrame.split(/\r?\n/);
  let eventName = "message";
  const dataLines: string[] = [];

  for (const line of lines) {
    if (!line || line.startsWith(":")) continue;
    if (line.startsWith("event:")) {
      eventName = line.slice(6).trim();
    } else if (line.startsWith("data:")) {
      dataLines.push(line.slice(5).trimStart());
    }
  }

  if (dataLines.length === 0) return null;

  try {
    const parsed = JSON.parse(dataLines.join("\n")) as Record<string, unknown>;
    return { event: eventName, data: parsed };
  } catch {
    return null;
  }
}

async function consumeSseStream(
  url: string,
  body: Record<string, unknown>,
  options: Pick<
    StreamChatOptions,
    "signal" | "onMeta" | "onThinking" | "onDelta" | "onDone"
  >,
  allowRefresh = true
): Promise<string> {
  if (!url) {
    throw new ChatApiError(
      "AI inference endpoint (NEXT_PUBLIC_CHAT_API_URL) is not configured. Production chat must target the EC2 inference service.",
      "provider",
      503
    );
  }

  const { signal, onMeta, onThinking, onDelta, onDone } = options;
  let response: Response;

  const token = getAccessToken();
  try {
    response = await fetch(url, {
      method: "POST",
      headers: {
        "Content-Type": "application/json",
        Accept: "text/event-stream",
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify(body),
      signal,
    });
  } catch (error) {
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ChatApiError("Request cancelled by user.", "aborted");
    }
    throw new ChatApiError(
      "Unable to reach the S_Chat AI inference server. Please verify the EC2 endpoint is online and try again.",
      "network"
    );
  }

  if (response.status === 401 && allowRefresh) {
    const refreshed = await refreshAccessToken();
    if (refreshed?.access_token) {
      return consumeSseStream(url, body, options, false);
    }
  }

  if (!response.ok) {
    throw await parseErrorResponse(response);
  }

  if (!response.body) {
    throw new ChatApiError(
      "Streaming response body is unavailable.",
      "http",
      response.status
    );
  }

  const reader = response.body.getReader();
  const decoder = new TextDecoder();
  let buffer = "";
  let fullContent = "";
  let sawDone = false;

  const handleParsedEvent = (
    parsed: { event: string; data: Record<string, unknown> } | null
  ) => {
    if (!parsed) return;

    if (parsed.event === "meta") {
      onMeta?.({
        model:
          typeof parsed.data.model === "string" ? parsed.data.model : undefined,
        conversationId:
          typeof parsed.data.conversation_id === "string"
            ? parsed.data.conversation_id
            : undefined,
        userMessageId:
          typeof parsed.data.user_message_id === "string"
            ? parsed.data.user_message_id
            : undefined,
        assistantMessageId:
          typeof parsed.data.assistant_message_id === "string"
            ? parsed.data.assistant_message_id
            : undefined,
        title:
          typeof parsed.data.title === "string" ? parsed.data.title : undefined,
      });
    } else if (parsed.event === "thinking") {
      const delta = parsed.data.delta;
      if (typeof delta === "string" && delta.length > 0) {
        onThinking?.(delta);
      }
    } else if (parsed.event === "delta") {
      const delta = parsed.data.delta;
      if (typeof delta === "string" && delta.length > 0) {
        fullContent += delta;
        onDelta?.(delta);
      }
    } else if (parsed.event === "done") {
      sawDone = true;
      onDone?.({
        conversationId:
          typeof parsed.data.conversation_id === "string"
            ? parsed.data.conversation_id
            : undefined,
        messageId:
          typeof parsed.data.message_id === "string"
            ? parsed.data.message_id
            : undefined,
        promptTokens:
          typeof parsed.data.prompt_tokens === "number"
            ? parsed.data.prompt_tokens
            : undefined,
        completionTokens:
          typeof parsed.data.completion_tokens === "number"
            ? parsed.data.completion_tokens
            : undefined,
      });
    } else if (parsed.event === "error") {
      const errMsg =
        typeof parsed.data.message === "string" && parsed.data.message.trim()
          ? parsed.data.message.trim()
          : "AI provider failed while streaming.";
      const status =
        typeof parsed.data.status_code === "number"
          ? parsed.data.status_code
          : 502;
      throw new ChatApiError(errMsg, "provider", status);
    }
  };

  try {
    while (true) {
      const { value, done } = await reader.read();
      if (done) break;

      buffer += decoder.decode(value, { stream: true });
      const frames = buffer.split(/\r?\n\r?\n/);
      buffer = frames.pop() ?? "";

      for (const frame of frames) {
        handleParsedEvent(parseSseFrame(frame));
      }
    }

    const tail = buffer + decoder.decode();
    if (tail.trim()) {
      for (const frame of tail.split(/\r?\n\r?\n/)) {
        handleParsedEvent(parseSseFrame(frame));
      }
    }
  } catch (error) {
    if (error instanceof ChatApiError) {
      throw error;
    }
    if (error instanceof DOMException && error.name === "AbortError") {
      throw new ChatApiError("Request cancelled by user.", "aborted");
    }
    throw new ChatApiError(
      "Connection interrupted while streaming AI response.",
      "network"
    );
  }

  if (!sawDone) {
    if (!fullContent.trim()) {
      throw new ChatApiError(
        "AI stream ended before completion. The request may have timed out or been interrupted.",
        "provider",
        504
      );
    }
    throw new ChatApiError(
      "AI response stream was interrupted before completion. Click Retry or Regenerate to try again.",
      "network"
    );
  }

  if (!fullContent.trim()) {
    throw new ChatApiError(
      "AI provider returned an empty response.",
      "empty_response"
    );
  }

  return fullContent;
}

export async function streamChatMessage(
  message: string,
  options: StreamChatOptions = {}
): Promise<string> {
  const body: Record<string, unknown> = {
    message,
    history: options.history ?? [],
  };
  if (options.conversationId) {
    body.conversation_id = options.conversationId;
  }
  return consumeSseStream(CHAT_STREAM_ENDPOINT, body, options);
}

export async function regenerateChatMessage(
  conversationId: string,
  messageId: string | undefined,
  options: Omit<StreamChatOptions, "conversationId" | "history"> = {}
): Promise<string> {
  const body: Record<string, unknown> = {
    conversation_id: conversationId,
  };
  if (messageId) {
    body.message_id = messageId;
  }
  return consumeSseStream(CHAT_REGENERATE_ENDPOINT, body, options);
}
