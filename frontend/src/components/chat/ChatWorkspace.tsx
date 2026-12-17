"use client";

import { AlertCircle, Loader2, RotateCcw } from "lucide-react";
import { useEffect } from "react";
import { ChatComposer } from "@/components/chat/ChatComposer";
import { ChatHeader } from "@/components/chat/ChatHeader";
import { MessageList } from "@/components/chat/MessageList";
import { WelcomeScreen } from "@/components/chat/WelcomeScreen";
import { Sidebar } from "@/components/sidebar/Sidebar";
import { useChatStore } from "@/hooks/useChatStore";

export function ChatWorkspace() {
  const {
    filteredConversations,
    activeConversation,
    activeConversationId,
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
    isGenerating,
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
  } = useChatStore();

  useEffect(() => {
    const handleShortcut = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        createNewChat();
      }
    };
    window.addEventListener("keydown", handleShortcut);
    return () => window.removeEventListener("keydown", handleShortcut);
  }, [createNewChat]);

  const hasMessages =
    Boolean(activeConversation) &&
    (activeConversation?.messages.length ?? 0) > 0;

  return (
    <div className="flex h-dvh w-full overflow-hidden bg-background text-foreground">
      <Sidebar
        conversations={filteredConversations}
        activeConversationId={activeConversationId}
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        isDesktopOpen={isSidebarOpen}
        isMobileOpen={isMobileSidebarOpen}
        onCloseDesktop={() => setIsSidebarOpen(false)}
        onCloseMobile={() => setIsMobileSidebarOpen(false)}
        onNewChat={createNewChat}
        onSelectConversation={selectConversation}
        onDeleteConversation={deleteConversation}
        onRenameConversation={renameConversation}
        onTogglePinConversation={togglePinConversation}
        isLoading={isLoadingConversations}
        error={sidebarError}
        onRetry={retryLoadConversations}
      />

      <main className="flex min-w-0 flex-1 flex-col">
        <ChatHeader
          isDesktopSidebarOpen={isSidebarOpen}
          onOpenDesktopSidebar={() => setIsSidebarOpen(true)}
          onOpenMobileSidebar={() => setIsMobileSidebarOpen(true)}
          onNewChat={createNewChat}
          isBackendOnline={isBackendOnline}
        />

        {hasMessages && activeConversation ? (
          <MessageList
            messages={activeConversation.messages}
            isThinking={isThinking}
            streamingMessageId={streamingMessageId}
            isGenerating={isGenerating}
            onRegenerate={regenerateMessage}
          />
        ) : activeConversationId && isLoadingMessages ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center gap-3 px-4 text-sm text-muted">
            <Loader2 className="h-6 w-6 animate-spin text-accent-cyan" />
            <span>Loading conversation history...</span>
          </div>
        ) : activeConversationId && messagesError ? (
          <div className="flex min-h-0 flex-1 flex-col items-center justify-center px-4">
            <div
              role="alert"
              className="max-w-md rounded-2xl border border-red-500/30 bg-red-500/10 p-5 text-center text-sm text-red-200"
            >
              <AlertCircle className="mx-auto mb-2 h-6 w-6 text-red-400" />
              <p className="font-medium text-red-300">
                Could not load conversation
              </p>
              <p className="mt-1 text-xs text-red-200/90">{messagesError}</p>
              <button
                type="button"
                onClick={retryLoadMessages}
                className="mt-4 inline-flex items-center gap-1.5 rounded-lg bg-red-500/20 px-3 py-1.5 text-xs font-medium text-red-100 transition-colors hover:bg-red-500/30"
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Retry
              </button>
            </div>
          </div>
        ) : (
          <WelcomeScreen onSelectPrompt={sendMessage} />
        )}

        <ChatComposer
          isGenerating={isGenerating}
          onSend={sendMessage}
          onStop={stopGeneration}
        />
      </main>
    </div>
  );
}
