"use client";

import { ArrowUp, Loader2, Square } from "lucide-react";
import { type KeyboardEvent, useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";

interface ChatComposerProps {
  isGenerating: boolean;
  onSend: (message: string) => void;
  onStop: () => void;
}

export function ChatComposer({
  isGenerating,
  onSend,
  onStop,
}: ChatComposerProps) {
  const [value, setValue] = useState("");
  const textareaRef = useRef<HTMLTextAreaElement>(null);

  useEffect(() => {
    const el = textareaRef.current;
    if (!el) return;
    el.style.height = "auto";
    el.style.height = `${Math.min(el.scrollHeight, 200)}px`;
  }, [value]);

  const submitMessage = () => {
    const trimmed = value.trim();
    if (!trimmed || isGenerating) return;
    onSend(trimmed);
    setValue("");
    if (textareaRef.current) {
      textareaRef.current.style.height = "auto";
    }
  };

  const handleKeyDown = (e: KeyboardEvent<HTMLTextAreaElement>) => {
    if (e.key === "Enter" && !e.shiftKey && !e.nativeEvent.isComposing) {
      e.preventDefault();
      submitMessage();
    }
  };

  const canSend = value.trim().length > 0 && !isGenerating;

  return (
    <div className="shrink-0 bg-gradient-to-t from-background via-background to-transparent px-3 pt-2 pb-4 sm:px-6 sm:pb-5">
      <div className="mx-auto max-w-3xl">
        <div className="relative flex items-end gap-2 rounded-2xl border border-border-strong bg-surface px-3.5 py-2.5 shadow-lg transition-colors focus-within:border-accent/50 focus-within:ring-1 focus-within:ring-accent/25">
          <textarea
            ref={textareaRef}
            rows={1}
            value={value}
            onChange={(e) => setValue(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Message S_Chat..."
            aria-label="Chat message input"
            className="max-h-[200px] min-h-[28px] flex-1 resize-none bg-transparent py-1 text-[15px] leading-6 text-foreground placeholder:text-subtle focus:outline-none"
          />

          <div className="flex shrink-0 items-center gap-2">
            {isGenerating && (
              <span className="hidden items-center gap-1.5 text-xs text-muted sm:inline-flex">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-accent-cyan" />
                <span>Responding...</span>
              </span>
            )}

            {isGenerating ? (
              <button
                type="button"
                onClick={onStop}
                aria-label="Stop generating"
                title="Stop generating"
                className="flex h-9 items-center gap-1.5 rounded-xl bg-foreground px-3 text-xs font-medium text-background transition-opacity hover:opacity-90"
              >
                <Square className="h-3 w-3 fill-current" />
                <span>Stop</span>
              </button>
            ) : (
              <button
                type="button"
                onClick={submitMessage}
                disabled={!canSend}
                aria-label="Send message"
                title="Send message (Enter)"
                className={cn(
                  "flex h-9 w-9 items-center justify-center rounded-xl transition-all",
                  canSend
                    ? "bg-accent text-white shadow-sm hover:bg-accent-hover active:scale-95"
                    : "cursor-not-allowed bg-surface-elevated text-subtle"
                )}
              >
                <ArrowUp className="h-4 w-4" />
              </button>
            )}
          </div>
        </div>

        <p className="mt-2 text-center text-[11px] text-subtle">
          S_Chat can make mistakes. Please verify important information.
        </p>
      </div>
    </div>
  );
}
