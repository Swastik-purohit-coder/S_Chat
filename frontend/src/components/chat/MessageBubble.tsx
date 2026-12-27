"use client";

import {
  AlertCircle,
  Brain,
  Check,
  ChevronDown,
  Copy,
  RotateCcw,
} from "lucide-react";
import { useState } from "react";
import { MarkdownRenderer } from "@/components/chat/MarkdownRenderer";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { ASSISTANT_NAME } from "@/lib/chat-config";
import { cn, formatRelativeTime } from "@/lib/utils";
import type { Message } from "@/types/chat";

interface MessageBubbleProps {
  message: Message;
  isThinking: boolean;
  isStreaming: boolean;
  isGenerating: boolean;
  onRegenerate: (messageId: string) => void;
}

export function MessageBubble({
  message,
  isThinking,
  isStreaming,
  isGenerating,
  onRegenerate,
}: MessageBubbleProps) {
  const [copied, setCopied] = useState(false);
  const [showThinking, setShowThinking] = useState(false);
  const isUser = message.role === "user";

  const handleCopy = async () => {
    if (!message.content) return;
    try {
      await navigator.clipboard.writeText(message.content);
      setCopied(true);
      window.setTimeout(() => setCopied(false), 1800);
    } catch {
      // Clipboard API unavailable
    }
  };

  if (isUser) {
    return (
      <div className="flex justify-end">
        <div className="group max-w-[85%] sm:max-w-[75%]">
          <div className="rounded-2xl rounded-tr-sm border border-border-strong bg-surface-elevated px-4 py-3 text-[15px] leading-relaxed whitespace-pre-wrap text-foreground shadow-sm">
            {message.content}
          </div>
          <div className="mt-1 flex items-center justify-end gap-2 px-1 opacity-75 transition-opacity sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100">
            <span className="text-[11px] text-subtle">
              {formatRelativeTime(message.createdAt)}
            </span>
            <button
              type="button"
              onClick={handleCopy}
              aria-label="Copy prompt"
              className="rounded p-1 text-subtle transition-colors hover:bg-surface hover:text-foreground"
            >
              {copied ? (
                <Check className="h-3.5 w-3.5 text-accent-cyan" />
              ) : (
                <Copy className="h-3.5 w-3.5" />
              )}
            </button>
          </div>
        </div>
      </div>
    );
  }

  const isError = message.status === "error";
  const isStopped = message.status === "stopped";
  const hasThinking = Boolean(message.thinking?.trim());
  const isActivelyReasoning =
    isStreaming && !message.content && (isThinking || hasThinking);

  return (
    <div className="group flex items-start gap-3 sm:gap-4">
      {isError ? (
        <div className="mt-0.5 flex h-7 w-7 shrink-0 items-center justify-center rounded-lg border border-red-500/40 bg-red-500/15 text-red-400">
          <AlertCircle className="h-4 w-4" />
        </div>
      ) : (
        <BrandLogo size="sm" className="mt-0.5" />
      )}

      <div className="min-w-0 flex-1 space-y-2">
        <div className="flex items-center gap-2">
          <span className="text-xs font-semibold text-foreground">
            {ASSISTANT_NAME}
          </span>
          <span className="text-[11px] text-subtle">
            {formatRelativeTime(message.createdAt)}
          </span>
          {isStopped && (
            <span className="rounded-full border border-amber-500/30 bg-amber-500/10 px-2 py-0.5 text-[10px] font-medium text-amber-300">
              Stopped
            </span>
          )}
          {isError && (
            <span className="rounded-full border border-red-500/30 bg-red-500/10 px-2 py-0.5 text-[10px] font-medium text-red-300">
              Error
            </span>
          )}
        </div>

        {/* Collapsible Thought Process */}
        {hasThinking && (
          <div
            className={cn(
              "rounded-xl border bg-surface/70 transition-colors",
              isActivelyReasoning ? "border-accent/35" : "border-border"
            )}
          >
            <button
              type="button"
              onClick={() => setShowThinking((v) => !v)}
              aria-expanded={showThinking}
              className="flex w-full items-center justify-between px-3 py-2 text-xs text-muted transition-colors hover:text-foreground"
            >
              <span className="flex items-center gap-2">
                <Brain
                  className={cn(
                    "h-3.5 w-3.5",
                    isActivelyReasoning
                      ? "animate-pulse text-accent-cyan"
                      : "text-subtle"
                  )}
                />
                <span>
                  {isActivelyReasoning ? "Thinking..." : "Thought process"}
                </span>
              </span>
              <ChevronDown
                className={cn(
                  "h-3.5 w-3.5 text-subtle transition-transform",
                  showThinking ? "rotate-180" : ""
                )}
              />
            </button>
            {showThinking && (
              <div className="max-h-56 overflow-y-auto border-t border-border px-3 py-2.5 font-mono text-xs leading-relaxed whitespace-pre-wrap text-muted">
                {message.thinking}
              </div>
            )}
          </div>
        )}

        {isThinking && !message.content && !hasThinking ? (
          <div className="flex items-center gap-2 py-2 text-sm text-muted">
            <span className="inline-flex items-center gap-1">
              <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse-dot-1" />
              <span className="h-1.5 w-1.5 rounded-full bg-accent-cyan animate-pulse-dot-2" />
              <span className="h-1.5 w-1.5 rounded-full bg-accent animate-pulse-dot-3" />
            </span>
            <span className="text-xs text-subtle">S_Chat is thinking...</span>
          </div>
        ) : isError ? (
          <div className="space-y-2.5">
            {message.content ? (
              <MarkdownRenderer content={message.content} />
            ) : null}
            <div
              role="alert"
              className="rounded-xl border border-red-500/30 bg-red-500/10 px-4 py-3 text-sm text-red-200"
            >
              <p className="font-medium text-red-300">
                Unable to generate response
              </p>
              <p className="mt-1 text-xs leading-relaxed text-red-200/90">
                {message.errorMessage ||
                  "An unexpected error occurred. Please try again."}
              </p>
            </div>
          </div>
        ) : isStopped && !message.content ? (
          <p className="text-sm text-subtle italic">
            Response stopped before any output was generated.
          </p>
        ) : message.content ? (
          <div className="relative">
            <MarkdownRenderer content={message.content} />
            {isStreaming && (
              <span
                aria-hidden="true"
                className="ml-1 inline-block h-4 w-2 translate-y-0.5 animate-pulse rounded-xs bg-accent-cyan align-baseline"
              />
            )}
          </div>
        ) : null}

        {/* Action Toolbar */}
        {!isStreaming && (message.content || isError || isStopped) && (
          <div
            className={cn(
              "flex items-center gap-1 pt-1 transition-opacity",
              isError || isStopped
                ? "opacity-100"
                : "opacity-100 sm:opacity-0 sm:group-focus-within:opacity-100 sm:group-hover:opacity-100"
            )}
          >
            {message.content && (
              <button
                type="button"
                onClick={handleCopy}
                aria-label="Copy response"
                className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-subtle transition-colors hover:bg-surface hover:text-foreground"
              >
                {copied ? (
                  <>
                    <Check className="h-3.5 w-3.5 text-accent-cyan" />
                    <span className="text-accent-cyan">Copied</span>
                  </>
                ) : (
                  <>
                    <Copy className="h-3.5 w-3.5" />
                    <span>Copy</span>
                  </>
                )}
              </button>
            )}

            <button
              type="button"
              disabled={isGenerating}
              onClick={() => onRegenerate(message.id)}
              aria-label={isError ? "Retry request" : "Regenerate response"}
              className="flex items-center gap-1.5 rounded-lg px-2 py-1 text-xs text-subtle transition-colors hover:bg-surface hover:text-foreground disabled:cursor-not-allowed disabled:opacity-40"
            >
              <RotateCcw className="h-3.5 w-3.5" />
              <span>{isError ? "Retry" : "Regenerate"}</span>
            </button>
          </div>
        )}
      </div>
    </div>
  );
}
