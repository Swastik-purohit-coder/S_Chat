"use client";

import { useCallback, useEffect, useMemo, useRef, useState } from "react";
import { useAuth } from "@/contexts/AuthContext";
import {
  ChatApiError,
  deleteConversationApi,
  fetchConversationDetail,
  fetchConversations,
  regenerateChatMessage,
  streamChatMessage,
  updateConversation,
} from "@/lib/chat-api";
import { DEFAULT_MODEL_ID } from "@/lib/chat-config";
import { createId, deriveConversationTitle } from "@/lib/utils";
import type { Conversation, Message } from "@/types/chat";

const ACTIVE_SESSION_KEY = "schat.activeConversationId";

function readInitialConversationId(): string | null {
  if (typeof window === "undefined") return null;
  const params = new URLSearchParams(window.location.search);
  const fromUrl = params.get("c");
  if (fromUrl && fromUrl.trim()) return fromUrl.trim();
  try {
    return window.sessionStorage.getItem(ACTIVE_SESSION_KEY);
  } catch {
    return null;
  }
}

function syncActiveIdToBrowser(conversationId: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (conversationId) {
      window.sessionStorage.setItem(ACTIVE_SESSION_KEY, conversationId);
    } else {
      window.sessionStorage.removeItem(ACTIVE_SESSION_KEY);
    }
  } catch {
    // Ignore sessionStorage errors
  }

  const url = new URL(window.location.href);
  if (conversationId) {
    url.searchParams.set("c", conversationId);
  } else {
    url.searchParams.delete("c");
  }
  window.history.replaceState({}, "", url.toString());
}

export function useChatStore() {
  const { user } = useAuth();
  const userId = user?.id ?? null;

  const [conversations, setConversations] = useState<Conversation[]>([]);
  const [activeConversationId, setActiveConversationId] = useState<string | null>(
    null
  );
  const [selectedModel, setSelectedModel] = useState<string>(DEFAULT_MODEL_ID);
  const [searchQuery, setSearchQuery] = useState("");
  const [isSidebarOpen, setIsSidebarOpen] = useState(true);
  const [isMobileSidebarOpen, setIsMobileSidebarOpen] = useState(false);

  const [isLoadingConversations, setIsLoadingConversations] = useState(true);
  const [sidebarError, setSidebarError] = useState<string | null>(null);
  const [isLoadingMessages, setIsLoadingMessages] = useState(false);
  const [messagesError, setMessagesError] = useState<string | null>(null);
  const [isBackendOnline, setIsBackendOnline] = useState<boolean | null>(null);

  const [isThinking, setIsThinking] = useState(false);
  const [streamingMessageId, setStreamingMessageId] = useState<string | null>(
    null
  );

  const streamAbortRef = useRef<AbortController | null>(null);
  const detailAbortRef = useRef<AbortController | null>(null);
  const initialLoadDoneRef = useRef(false);

  const loadConversationMessages = useCallback(
    async (conversationId: string, signal?: AbortSignal) => {
      setIsLoadingMessages(true);
      setMessagesError(null);
      try {
        const detail = await fetchConversationDetail(conversationId, signal);
        setConversations((prev) => {
          const exists = prev.some((c) => c.id === detail.id);
          if (!exists) return [detail, ...prev];
          return prev.map((c) => (c.id === detail.id ? detail : c));
        });
        if (detail.model) {
          setSelectedModel(detail.model);
        }
        setIsBackendOnline(true);
      } catch (error) {
        if (error instanceof ChatApiError && error.kind === "aborted") {
          return;
        }
        if (error instanceof ChatApiError && error.status === 404) {
          setActiveConversationId(null);
          syncActiveIdToBrowser(null);
          setConversations((prev) =>
            prev.filter((c) => c.id !== conversationId)
          );
          return;
        }
        if (error instanceof ChatApiError && error.kind === "network") {
          setIsBackendOnline(false);
        }
        setMessagesError(
          error instanceof Error
            ? error.message
            : "Failed to load conversation history."
        );
      } finally {
        if (!signal?.aborted) {
          setIsLoadingMessages(false);
        }
      }
    },
    []
  );

  const loadConversations = useCallback(
    async (search?: string, signal?: AbortSignal, restoreActive = false) => {
      setIsLoadingConversations(true);
      setSidebarError(null);
      try {
        const { items } = await fetchConversations({
          search,
          limit: 50,
          signal,
        });
        setConversations((prev) => {
          // Preserve already-loaded messages on matching items while updating metadata
          const messageMap = new Map(prev.map((c) => [c.id, c.messages]));
          return items.map((item) => ({
            ...item,
            messages: messageMap.get(item.id) ?? [],
          }));
        });
        setIsBackendOnline(true);

        if (restoreActive) {
          const savedId = readInitialConversationId();
          if (savedId && items.some((c) => c.id === savedId)) {
            setActiveConversationId(savedId);
            void loadConversationMessages(savedId, signal);
          } else if (savedId) {
            syncActiveIdToBrowser(null);
          }
        }
      } catch (error) {
        if (error instanceof ChatApiError && error.kind === "aborted") {
          return;
        }
        if (error instanceof ChatApiError && error.kind === "network") {
          setIsBackendOnline(false);
        }
        setSidebarError(
          error instanceof Error
            ? error.message
            : "Failed to load conversations from backend."
        );
      } finally {
        if (!signal?.aborted) {
          setIsLoadingConversations(false);
        }
      }
    },
    [loadConversationMessages]
  );

  // Load user's conversations on login/mount, and clear all state on logout or user switch
  useEffect(() => {
    streamAbortRef.current?.abort();
    detailAbortRef.current?.abort();
    initialLoadDoneRef.current = false;

    if (!userId) {
      setConversations([]);
      setActiveConversationId(null);
      setSearchQuery("");
      setSidebarError(null);
      setMessagesError(null);
      setIsLoadingConversations(false);
      setIsLoadingMessages(false);
      setIsThinking(false);
      setStreamingMessageId(null);
      syncActiveIdToBrowser(null);
      return;
    }

    setConversations([]);
    setActiveConversationId(null);
    setSearchQuery("");

    const controller = new AbortController();
    void loadConversations(undefined, controller.signal, true).then(() => {
      if (!controller.signal.aborted) {
        initialLoadDoneRef.current = true;
      }
    });
    return () => controller.abort();
  }, [userId, loadConversations]);

  // Debounced backend search
  useEffect(() => {
    if (!userId || !initialLoadDoneRef.current) return;
    const controller = new AbortController();
    const timer = window.setTimeout(() => {
      void loadConversations(searchQuery, controller.signal, false);
    }, 250);

    return () => {
      window.clearTimeout(timer);
      controller.abort();
    };
  }, [userId, searchQuery, loadConversations]);

  const stopGeneration = useCallback(() => {
    if (streamAbortRef.current) {
      streamAbortRef.current.abort();
      streamAbortRef.current = null;
    }

    if (streamingMessageId) {
      setConversations((prev) =>
        prev.map((conv) => ({
          ...conv,
          messages: conv.messages.map((msg) =>
            msg.id === streamingMessageId && msg.status === "streaming"
              ? { ...msg, status: "stopped" }
              : msg
          ),
        }))
      );
    }

    setIsThinking(false);
    setStreamingMessageId(null);
  }, [streamingMessageId]);

  useEffect(() => {
    return () => {
      streamAbortRef.current?.abort();
      detailAbortRef.current?.abort();
    };
  }, []);

  const activeConversation = useMemo(
    () =>
      conversations.find((conv) => conv.id === activeConversationId) ?? null,
    [conversations, activeConversationId]
  );

  const filteredConversations = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    if (!q) return conversations;
    return conversations.filter(
      (conv) =>
        conv.title.toLowerCase().includes(q) ||
        conv.messages.some((m) => m.content.toLowerCase().includes(q))
    );
  }, [conversations, searchQuery]);

  const runStreamTurn = useCallback(
    async (
      initialConversationId: string,
      initialUserMessageId: string,
      initialAssistantMessageId: string,
      mode: "chat" | "regenerate",
      prompt: string,
      isNewConversation: boolean
    ) => {
      streamAbortRef.current?.abort();
      const controller = new AbortController();
      streamAbortRef.current = controller;

      let currentConvId = initialConversationId;
      let currentUserMsgId = initialUserMessageId;
      let currentAssistantMsgId = initialAssistantMessageId;
      let firstTokenSeen = false;

      setIsThinking(true);
      setStreamingMessageId(currentAssistantMsgId);

      const updateTargetMessage = (updater: (msg: Message) => Message) => {
        setConversations((prev) =>
          prev.map((conv) => {
            if (conv.id !== currentConvId) return conv;
            return {
              ...conv,
              updatedAt: new Date().toISOString(),
              messages: conv.messages.map((msg) =>
                msg.id === currentAssistantMsgId ? updater(msg) : msg
              ),
            };
          })
        );
      };

      const streamCallbacks = {
        signal: controller.signal,
        onMeta: (meta: {
          conversationId?: string;
          userMessageId?: string;
          assistantMessageId?: string;
          title?: string;
        }) => {
          const nextConvId = meta.conversationId ?? currentConvId;
          const nextUserMsgId = meta.userMessageId ?? currentUserMsgId;
          const nextAssistantMsgId =
            meta.assistantMessageId ?? currentAssistantMsgId;

          const prevConvId = currentConvId;
          const prevUserMsgId = currentUserMsgId;
          const prevAssistantMsgId = currentAssistantMsgId;

          currentConvId = nextConvId;
          currentUserMsgId = nextUserMsgId;
          currentAssistantMsgId = nextAssistantMsgId;

          setConversations((prev) =>
            prev.map((conv) => {
              if (conv.id !== prevConvId) return conv;
              return {
                ...conv,
                id: nextConvId,
                title: meta.title ?? conv.title,
                messages: conv.messages.map((m) => {
                  if (m.id === prevUserMsgId) {
                    return { ...m, id: nextUserMsgId };
                  }
                  if (m.id === prevAssistantMsgId) {
                    return { ...m, id: nextAssistantMsgId };
                  }
                  return m;
                }),
              };
            })
          );

          setStreamingMessageId(nextAssistantMsgId);
          setActiveConversationId((active) =>
            active === prevConvId ? nextConvId : active
          );
          syncActiveIdToBrowser(nextConvId);
          setIsBackendOnline(true);
        },
        onThinking: (delta: string) => {
          if (!firstTokenSeen) {
            firstTokenSeen = true;
            setIsThinking(false);
          }
          updateTargetMessage((msg) => ({
            ...msg,
            thinking: `${msg.thinking ?? ""}${delta}`,
          }));
        },
        onDelta: (delta: string) => {
          if (!firstTokenSeen) {
            firstTokenSeen = true;
            setIsThinking(false);
          }
          updateTargetMessage((msg) => ({
            ...msg,
            content: `${msg.content}${delta}`,
          }));
        },
      };

      try {
        const finalReply =
          mode === "regenerate"
            ? await regenerateChatMessage(
                currentConvId,
                currentAssistantMsgId,
                streamCallbacks
              )
            : await streamChatMessage(prompt, {
                ...streamCallbacks,
                conversationId: isNewConversation ? null : currentConvId,
              });

        updateTargetMessage((msg) => ({
          ...msg,
          content: msg.content || finalReply,
          status: "completed",
          errorMessage: undefined,
        }));
        setIsBackendOnline(true);
      } catch (error) {
        if (error instanceof ChatApiError && error.kind === "aborted") {
          updateTargetMessage((msg) => ({
            ...msg,
            status: "stopped",
          }));
          return;
        }

        if (error instanceof ChatApiError && error.kind === "network") {
          setIsBackendOnline(false);
        }

        const errorText =
          error instanceof Error
            ? error.message
            : "An unexpected error occurred while contacting S_Chat.";

        updateTargetMessage((msg) => ({
          ...msg,
          status: "error",
          errorMessage: errorText,
        }));
      } finally {
        if (streamAbortRef.current === controller) {
          streamAbortRef.current = null;
          setIsThinking(false);
          setStreamingMessageId(null);
        }
      }
    },
    []
  );

  const createNewChat = useCallback(() => {
    stopGeneration();
    detailAbortRef.current?.abort();
    setMessagesError(null);
    setIsLoadingMessages(false);
    setActiveConversationId(null);
    syncActiveIdToBrowser(null);
    setIsMobileSidebarOpen(false);
  }, [stopGeneration]);

  const selectConversation = useCallback(
    (conversationId: string) => {
      if (conversationId !== activeConversationId) {
        stopGeneration();
        detailAbortRef.current?.abort();
        const controller = new AbortController();
        detailAbortRef.current = controller;

        setActiveConversationId(conversationId);
        syncActiveIdToBrowser(conversationId);
        void loadConversationMessages(conversationId, controller.signal);
      }
      setIsMobileSidebarOpen(false);
    },
    [activeConversationId, loadConversationMessages, stopGeneration]
  );

  const sendMessage = useCallback(
    (rawPrompt: string) => {
      const prompt = rawPrompt.trim();
      if (!prompt || isThinking || streamingMessageId !== null) return;

      setMessagesError(null);
      const nowIso = new Date().toISOString();
      const tempUserMsgId = createId("msg");
      const tempAssistantMsgId = createId("msg");

      const userMessage: Message = {
        id: tempUserMsgId,
        role: "user",
        content: prompt,
        createdAt: nowIso,
        status: "completed",
      };

      const assistantPlaceholder: Message = {
        id: tempAssistantMsgId,
        role: "assistant",
        content: "",
        thinking: "",
        createdAt: nowIso,
        model: selectedModel,
        status: "streaming",
      };

      const isNewConversation = activeConversationId === null;
      const targetConvId = activeConversationId ?? createId("conv");

      if (isNewConversation) {
        const newConversation: Conversation = {
          id: targetConvId,
          title: deriveConversationTitle(prompt),
          model: selectedModel,
          createdAt: nowIso,
          updatedAt: nowIso,
          messages: [userMessage, assistantPlaceholder],
        };
        setConversations((prev) => [newConversation, ...prev]);
        setActiveConversationId(targetConvId);
      } else {
        setConversations((prev) =>
          prev.map((conv) => {
            if (conv.id !== targetConvId) return conv;
            const shouldRename =
              conv.messages.length === 0 || conv.title === "New Chat";
            return {
              ...conv,
              title: shouldRename ? deriveConversationTitle(prompt) : conv.title,
              model: selectedModel,
              updatedAt: nowIso,
              messages: [...conv.messages, userMessage, assistantPlaceholder],
            };
          })
        );
      }

      void runStreamTurn(
        targetConvId,
        tempUserMsgId,
        tempAssistantMsgId,
        "chat",
        prompt,
        isNewConversation
      );
    },
    [
      activeConversationId,
      isThinking,
      runStreamTurn,
      selectedModel,
      streamingMessageId,
    ]
  );

  const regenerateMessage = useCallback(
    (assistantMessageId: string) => {
      if (!activeConversation || isThinking || streamingMessageId !== null) {
        return;
      }

      const msgIndex = activeConversation.messages.findIndex(
        (m) => m.id === assistantMessageId
      );
      if (msgIndex === -1) return;

      let precedingUserId = "";
      for (let i = msgIndex - 1; i >= 0; i -= 1) {
        if (activeConversation.messages[i].role === "user") {
          precedingUserId = activeConversation.messages[i].id;
          break;
        }
      }
      if (!precedingUserId) return;

      const convId = activeConversation.id;
      const nowIso = new Date().toISOString();

      setConversations((prev) =>
        prev.map((conv) => {
          if (conv.id !== convId) return conv;
          return {
            ...conv,
            updatedAt: nowIso,
            messages: conv.messages.map((m) =>
              m.id === assistantMessageId
                ? {
                    ...m,
                    content: "",
                    thinking: "",
                    model: selectedModel,
                    status: "streaming",
                    errorMessage: undefined,
                    createdAt: nowIso,
                  }
                : m
            ),
          };
        })
      );

      void runStreamTurn(
        convId,
        precedingUserId,
        assistantMessageId,
        "regenerate",
        "",
        false
      );
    },
    [
      activeConversation,
      isThinking,
      runStreamTurn,
      selectedModel,
      streamingMessageId,
    ]
  );

  const deleteConversation = useCallback(
    async (conversationId: string) => {
      setSidebarError(null);
      const previous = conversations;
      const wasActive = conversationId === activeConversationId;

      if (wasActive) {
        stopGeneration();
        setActiveConversationId(null);
        syncActiveIdToBrowser(null);
      }
      setConversations((prev) => prev.filter((c) => c.id !== conversationId));

      try {
        await deleteConversationApi(conversationId);
        setIsBackendOnline(true);
      } catch (error) {
        setConversations(previous);
        if (wasActive) {
          setActiveConversationId(conversationId);
          syncActiveIdToBrowser(conversationId);
        }
        setSidebarError(
          error instanceof Error
            ? error.message
            : "Failed to delete conversation."
        );
      }
    },
    [activeConversationId, conversations, stopGeneration]
  );

  const renameConversation = useCallback(
    async (conversationId: string, newTitle: string) => {
      const trimmed = newTitle.trim();
      if (!trimmed) return;

      setSidebarError(null);
      const prevTitle =
        conversations.find((c) => c.id === conversationId)?.title ?? "";

      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === conversationId ? { ...conv, title: trimmed } : conv
        )
      );

      try {
        const updated = await updateConversation(conversationId, {
          title: trimmed,
        });
        setConversations((prev) =>
          prev.map((conv) =>
            conv.id === conversationId
              ? { ...conv, title: updated.title, updatedAt: updated.updatedAt }
              : conv
          )
        );
        setIsBackendOnline(true);
      } catch (error) {
        setConversations((prev) =>
          prev.map((conv) =>
            conv.id === conversationId ? { ...conv, title: prevTitle } : conv
          )
        );
        setSidebarError(
          error instanceof Error
            ? error.message
            : "Failed to rename conversation."
        );
      }
    },
    [conversations]
  );

  const togglePinConversation = useCallback(
    async (conversationId: string) => {
      const target = conversations.find((c) => c.id === conversationId);
      if (!target) return;

      setSidebarError(null);
      const nextPinned = !target.isPinned;

      setConversations((prev) =>
        prev.map((conv) =>
          conv.id === conversationId ? { ...conv, isPinned: nextPinned } : conv
        )
      );

      try {
        const updated = await updateConversation(conversationId, {
          is_pinned: nextPinned,
        });
        setConversations((prev) =>
          prev.map((conv) =>
            conv.id === conversationId
              ? {
                  ...conv,
                  isPinned: updated.isPinned,
                  updatedAt: updated.updatedAt,
                }
              : conv
          )
        );
        setIsBackendOnline(true);
      } catch (error) {
        setConversations((prev) =>
          prev.map((conv) =>
            conv.id === conversationId
              ? { ...conv, isPinned: !nextPinned }
              : conv
          )
        );
        setSidebarError(
          error instanceof Error ? error.message : "Failed to update pin state."
        );
      }
    },
    [conversations]
  );

  const retryLoadConversations = useCallback(() => {
    void loadConversations(searchQuery, undefined, activeConversationId === null);
  }, [activeConversationId, loadConversations, searchQuery]);

  const retryLoadMessages = useCallback(() => {
    if (activeConversationId) {
      void loadConversationMessages(activeConversationId);
    }
  }, [activeConversationId, loadConversationMessages]);

  return {
    conversations,
    filteredConversations,
    activeConversation,
    activeConversationId,
    selectedModel,
    setSelectedModel,
    searchQuery,
    setSearchQuery,
    isSidebarOpen,
    setIsSidebarOpen,
    isMobileSidebarOpen,
    setIsMobileSidebarOpen,
    isLoadingConversations,
    sidebarError,
    isLoadingMessages,
    messagesError,
    isBackendOnline,
    isThinking,
    isGenerating: isThinking || streamingMessageId !== null,
    streamingMessageId,
    createNewChat,
    selectConversation,
    sendMessage,
    regenerateMessage,
    stopGeneration,
    deleteConversation,
    renameConversation,
    togglePinConversation,
    retryLoadConversations,
    retryLoadMessages,
  };
}
