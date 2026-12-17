"use client";

import { ArrowDown } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { MessageBubble } from "@/components/chat/MessageBubble";
import type { Message } from "@/types/chat";

interface MessageListProps {
  messages: Message[];
  isThinking: boolean;
  streamingMessageId: string | null;
  isGenerating: boolean;
  onRegenerate: (messageId: string) => void;
}

export function MessageList({
  messages,
  isThinking,
  streamingMessageId,
  isGenerating,
  onRegenerate,
}: MessageListProps) {
  const scrollContainerRef = useRef<HTMLDivElement>(null);
  const bottomAnchorRef = useRef<HTMLDivElement>(null);
  const [showScrollButton, setShowScrollButton] = useState(false);
  const shouldStickToBottomRef = useRef(true);

  const handleScroll = () => {
    const el = scrollContainerRef.current;
    if (!el) return;
    const distanceFromBottom = el.scrollHeight - el.scrollTop - el.clientHeight;
    const nearBottom = distanceFromBottom < 120;
    shouldStickToBottomRef.current = nearBottom;
    setShowScrollButton(!nearBottom);
  };

  useEffect(() => {
    if (shouldStickToBottomRef.current) {
      bottomAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
    }
  }, [messages, isThinking]);

  const scrollToBottom = () => {
    shouldStickToBottomRef.current = true;
    bottomAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="relative min-h-0 flex-1">
      <div
        ref={scrollContainerRef}
        onScroll={handleScroll}
        className="h-full overflow-y-auto px-4 py-6 sm:px-6"
      >
        <div className="mx-auto flex max-w-3xl flex-col gap-6 pb-8">
          {messages.map((message) => (
            <MessageBubble
              key={message.id}
              message={message}
              isThinking={isThinking && message.id === streamingMessageId}
              isStreaming={message.id === streamingMessageId}
              isGenerating={isGenerating}
              onRegenerate={onRegenerate}
            />
          ))}
          <div ref={bottomAnchorRef} />
        </div>
      </div>

      {showScrollButton && (
        <button
          type="button"
          onClick={scrollToBottom}
          aria-label="Scroll to bottom"
          className="absolute bottom-4 left-1/2 flex h-9 w-9 -translate-x-1/2 items-center justify-center rounded-full border border-border-strong bg-surface-elevated text-foreground shadow-lg transition-all hover:bg-surface-hover"
        >
          <ArrowDown className="h-4 w-4" />
        </button>
      )}
    </div>
  );
}
