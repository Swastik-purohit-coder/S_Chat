"use client";

import {
  Check,
  MessageSquare,
  MoreHorizontal,
  Pencil,
  Pin,
  Trash2,
  X,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { cn } from "@/lib/utils";
import type { Conversation } from "@/types/chat";

interface ConversationItemProps {
  conversation: Conversation;
  isActive: boolean;
  onSelect: (id: string) => void;
  onDelete: (id: string) => void;
  onRename: (id: string, title: string) => void;
  onTogglePin: (id: string) => void;
}

export function ConversationItem({
  conversation,
  isActive,
  onSelect,
  onDelete,
  onRename,
  onTogglePin,
}: ConversationItemProps) {
  const [isEditing, setIsEditing] = useState(false);
  const [menuOpen, setMenuOpen] = useState(false);
  const [draftTitle, setDraftTitle] = useState(conversation.title);
  const inputRef = useRef<HTMLInputElement>(null);
  const menuRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    if (isEditing) {
      inputRef.current?.focus();
      inputRef.current?.select();
    }
  }, [isEditing]);

  useEffect(() => {
    if (!menuOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (menuRef.current && !menuRef.current.contains(e.target as Node)) {
        setMenuOpen(false);
      }
    };
    const handleKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setMenuOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleKey);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleKey);
    };
  }, [menuOpen]);

  const commitRename = () => {
    const trimmed = draftTitle.trim();
    if (trimmed && trimmed !== conversation.title) {
      onRename(conversation.id, trimmed);
    } else {
      setDraftTitle(conversation.title);
    }
    setIsEditing(false);
  };

  const cancelRename = () => {
    setDraftTitle(conversation.title);
    setIsEditing(false);
  };

  if (isEditing) {
    return (
      <div className="flex items-center gap-1.5 rounded-lg bg-surface-elevated px-2.5 py-1.5 ring-1 ring-accent/50">
        <input
          ref={inputRef}
          value={draftTitle}
          onChange={(e) => setDraftTitle(e.target.value)}
          onKeyDown={(e) => {
            if (e.key === "Enter") commitRename();
            if (e.key === "Escape") cancelRename();
          }}
          aria-label="Rename conversation"
          className="min-w-0 flex-1 bg-transparent text-sm text-foreground outline-none"
        />
        <button
          type="button"
          onClick={commitRename}
          aria-label="Save title"
          className="rounded p-1 text-accent-cyan hover:bg-surface-hover"
        >
          <Check className="h-3.5 w-3.5" />
        </button>
        <button
          type="button"
          onClick={cancelRename}
          aria-label="Cancel rename"
          className="rounded p-1 text-muted hover:bg-surface-hover hover:text-foreground"
        >
          <X className="h-3.5 w-3.5" />
        </button>
      </div>
    );
  }

  return (
    <div
      ref={menuRef}
      className={cn(
        "group relative flex items-center gap-1.5 rounded-lg px-2.5 py-2 text-sm transition-colors",
        isActive
          ? "bg-surface-elevated text-foreground ring-1 ring-white/5"
          : "text-muted hover:bg-surface/80 hover:text-foreground"
      )}
    >
      <button
        type="button"
        onClick={() => onSelect(conversation.id)}
        className="flex min-w-0 flex-1 items-center gap-2.5 text-left outline-none"
      >
        <MessageSquare
          className={cn(
            "h-4 w-4 shrink-0",
            isActive ? "text-accent-cyan" : "text-subtle group-hover:text-muted"
          )}
        />
        <span className="truncate font-normal">{conversation.title}</span>
      </button>

      {conversation.isPinned && (
        <Pin
          aria-label="Pinned"
          className="h-3 w-3 shrink-0 text-indigo-400"
        />
      )}

      <button
        type="button"
        onClick={(e) => {
          e.stopPropagation();
          setMenuOpen((v) => !v);
        }}
        aria-label="Conversation actions"
        aria-expanded={menuOpen}
        className={cn(
          "shrink-0 rounded-md p-1 text-subtle transition-opacity hover:bg-surface-hover hover:text-foreground",
          isActive || menuOpen
            ? "opacity-100"
            : "opacity-75 lg:opacity-0 lg:group-focus-within:opacity-100 lg:group-hover:opacity-100"
        )}
      >
        <MoreHorizontal className="h-4 w-4" />
      </button>

      {menuOpen && (
        <div className="absolute top-full right-1 z-30 mt-1 w-36 rounded-xl border border-border-strong bg-surface-elevated p-1 shadow-xl">
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setMenuOpen(false);
              onTogglePin(conversation.id);
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-foreground"
          >
            <Pin className="h-3.5 w-3.5" />
            <span>{conversation.isPinned ? "Unpin" : "Pin"}</span>
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setMenuOpen(false);
              setDraftTitle(conversation.title);
              setIsEditing(true);
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-foreground"
          >
            <Pencil className="h-3.5 w-3.5" />
            <span>Rename</span>
          </button>
          <button
            type="button"
            onClick={(e) => {
              e.stopPropagation();
              setMenuOpen(false);
              onDelete(conversation.id);
            }}
            className="flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-red-300 transition-colors hover:bg-red-500/15"
          >
            <Trash2 className="h-3.5 w-3.5" />
            <span>Delete</span>
          </button>
        </div>
      )}
    </div>
  );
}
