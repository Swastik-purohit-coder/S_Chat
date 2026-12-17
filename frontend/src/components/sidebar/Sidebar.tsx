"use client";

import {
  AlertCircle,
  ChevronUp,
  Loader2,
  LogOut,
  PanelLeftClose,
  Plus,
  RotateCcw,
  Search,
  User as UserIcon,
  X,
} from "lucide-react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useMemo, useRef, useState } from "react";
import { ConversationItem } from "@/components/sidebar/ConversationItem";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { useAuth } from "@/contexts/AuthContext";
import { cn, groupConversationsByDate } from "@/lib/utils";
import type { Conversation } from "@/types/chat";

interface SidebarProps {
  conversations: Conversation[];
  activeConversationId: string | null;
  searchQuery: string;
  onSearchChange: (q: string) => void;
  isDesktopOpen: boolean;
  isMobileOpen: boolean;
  onCloseDesktop: () => void;
  onCloseMobile: () => void;
  onNewChat: () => void;
  onSelectConversation: (id: string) => void;
  onDeleteConversation: (id: string) => void;
  onRenameConversation: (id: string, title: string) => void;
  onTogglePinConversation: (id: string) => void;
  isLoading?: boolean;
  error?: string | null;
  onRetry?: () => void;
}

export function Sidebar({
  conversations,
  activeConversationId,
  searchQuery,
  onSearchChange,
  isDesktopOpen,
  isMobileOpen,
  onCloseDesktop,
  onCloseMobile,
  onNewChat,
  onSelectConversation,
  onDeleteConversation,
  onRenameConversation,
  onTogglePinConversation,
  isLoading = false,
  error = null,
  onRetry,
}: SidebarProps) {
  const [profileMenuOpen, setProfileMenuOpen] = useState(false);
  const profileRef = useRef<HTMLDivElement>(null);
  const { user, logout } = useAuth();
  const router = useRouter();

  const initials = useMemo(() => {
    const name = user?.display_name?.trim() || "U";
    const parts = name.split(/\s+/);
    if (parts.length >= 2) {
      return `${parts[0][0]}${parts[1][0]}`.toUpperCase();
    }
    return name.slice(0, 2).toUpperCase();
  }, [user?.display_name]);

  const handleLogout = async () => {
    setProfileMenuOpen(false);
    await logout();
    router.replace("/login");
  };

  useEffect(() => {
    if (!profileMenuOpen) return;
    const handleOutside = (e: MouseEvent) => {
      if (profileRef.current && !profileRef.current.contains(e.target as Node)) {
        setProfileMenuOpen(false);
      }
    };
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") setProfileMenuOpen(false);
    };
    document.addEventListener("mousedown", handleOutside);
    window.addEventListener("keydown", handleEscape);
    return () => {
      document.removeEventListener("mousedown", handleOutside);
      window.removeEventListener("keydown", handleEscape);
    };
  }, [profileMenuOpen]);

  useEffect(() => {
    if (!isMobileOpen) return;
    const handleEscape = (e: KeyboardEvent) => {
      if (e.key === "Escape") onCloseMobile();
    };
    window.addEventListener("keydown", handleEscape);
    return () => window.removeEventListener("keydown", handleEscape);
  }, [isMobileOpen, onCloseMobile]);

  const groups = useMemo(
    () => groupConversationsByDate(conversations),
    [conversations]
  );

  const sidebarContent = (isMobile: boolean) => (
    <div className="flex h-full w-[272px] flex-col border-r border-border bg-sidebar text-foreground">
      {/* Top Brand + Collapse Row */}
      <div className="flex items-center justify-between px-3.5 pt-3.5 pb-2">
        <button
          type="button"
          onClick={onNewChat}
          className="rounded-lg px-1 py-1 transition-colors hover:bg-surface"
        >
          <BrandLogo size="md" showWordmark subtitle="AI Workspace" />
        </button>

        <button
          type="button"
          onClick={isMobile ? onCloseMobile : onCloseDesktop}
          title={isMobile ? "Close menu" : "Collapse sidebar"}
          aria-label={isMobile ? "Close sidebar" : "Collapse sidebar"}
          className="rounded-lg p-2 text-muted transition-colors hover:bg-surface hover:text-foreground"
        >
          {isMobile ? (
            <X className="h-4 w-4" />
          ) : (
            <PanelLeftClose className="h-4 w-4" />
          )}
        </button>
      </div>

      {/* New Chat Button */}
      <div className="px-3 py-2">
        <button
          type="button"
          onClick={onNewChat}
          className="flex w-full items-center justify-between rounded-xl border border-border-strong bg-surface px-3.5 py-2.5 text-sm font-medium text-foreground shadow-sm transition-all hover:border-accent/40 hover:bg-surface-elevated active:scale-[0.99]"
        >
          <span className="flex items-center gap-2.5">
            <Plus className="h-4 w-4 text-accent-cyan" />
            New Chat
          </span>
          <kbd className="hidden rounded border border-border-strong bg-sidebar px-1.5 py-0.5 font-mono text-[10px] text-subtle sm:inline-block">
            Ctrl+K
          </kbd>
        </button>
      </div>

      {/* Conversation Search */}
      <div className="px-3 pb-2">
        <div className="relative flex items-center">
          <Search className="pointer-events-none absolute left-3 h-3.5 w-3.5 text-subtle" />
          <input
            type="text"
            value={searchQuery}
            onChange={(e) => onSearchChange(e.target.value)}
            placeholder="Search conversations..."
            aria-label="Search conversations"
            className="w-full rounded-lg border border-border bg-surface/60 py-1.5 pr-8 pl-8 text-xs text-foreground placeholder:text-subtle focus:border-accent/50 focus:bg-surface focus:outline-none"
          />
          {searchQuery && (
            <button
              type="button"
              onClick={() => onSearchChange("")}
              aria-label="Clear search"
              className="absolute right-2 rounded p-0.5 text-subtle hover:text-foreground"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          )}
        </div>
      </div>

      {/* Scrollable Recent Chat History */}
      <nav
        aria-label="Recent chat history"
        className="flex-1 space-y-4 overflow-y-auto px-2.5 py-2"
      >
        {error && (
          <div
            role="alert"
            className="mx-1 rounded-xl border border-red-500/30 bg-red-500/10 p-2.5 text-xs text-red-200"
          >
            <div className="flex items-start gap-2">
              <AlertCircle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-red-400" />
              <p className="min-w-0 flex-1 leading-relaxed">{error}</p>
            </div>
            {onRetry && (
              <button
                type="button"
                onClick={onRetry}
                className="mt-2 inline-flex items-center gap-1 rounded-md bg-red-500/20 px-2 py-1 text-[11px] font-medium text-red-200 transition-colors hover:bg-red-500/30"
              >
                <RotateCcw className="h-3 w-3" />
                Retry
              </button>
            )}
          </div>
        )}

        {isLoading && groups.length === 0 ? (
          <div className="flex items-center justify-center gap-2 px-3 py-8 text-xs text-subtle">
            <Loader2 className="h-3.5 w-3.5 animate-spin text-accent-cyan" />
            <span>Loading conversations...</span>
          </div>
        ) : groups.length === 0 ? (
          <div className="px-3 py-8 text-center text-xs text-subtle">
            {searchQuery
              ? "No conversations match your search."
              : "No recent chats yet."}
          </div>
        ) : (
          groups.map((group) => (
            <div key={group.label} className="space-y-1">
              <h2 className="px-2.5 text-[11px] font-medium tracking-wider text-subtle uppercase">
                {group.label}
              </h2>
              <div className="space-y-0.5">
                {group.items.map((conv) => (
                  <ConversationItem
                    key={conv.id}
                    conversation={conv}
                    isActive={conv.id === activeConversationId}
                    onSelect={onSelectConversation}
                    onDelete={onDeleteConversation}
                    onRename={onRenameConversation}
                    onTogglePin={onTogglePinConversation}
                  />
                ))}
              </div>
            </div>
          ))
        )}
      </nav>

      {/* User Profile Footer */}
      <div ref={profileRef} className="relative border-t border-border p-3">
        {profileMenuOpen && (
          <div className="absolute right-3 bottom-full left-3 z-30 mb-2 rounded-xl border border-border-strong bg-surface-elevated p-2 shadow-xl">
            <div className="border-b border-border px-2.5 py-2">
              <p className="truncate text-xs font-medium text-foreground">
                {user?.email ?? ""}
              </p>
              <p className="text-[11px] text-subtle">Signed in to S_Chat</p>
            </div>
            <Link
              href="/profile"
              onClick={() => {
                setProfileMenuOpen(false);
                if (isMobile) onCloseMobile();
              }}
              className="mt-1 flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-muted transition-colors hover:bg-surface-hover hover:text-foreground"
            >
              <UserIcon className="h-3.5 w-3.5" />
              Profile settings
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="mt-0.5 flex w-full items-center gap-2 rounded-lg px-2.5 py-1.5 text-left text-xs text-red-300 transition-colors hover:bg-red-500/15"
            >
              <LogOut className="h-3.5 w-3.5" />
              Log out
            </button>
          </div>
        )}

        <button
          type="button"
          onClick={() => setProfileMenuOpen((v) => !v)}
          aria-expanded={profileMenuOpen}
          className="flex w-full items-center gap-3 rounded-xl px-2 py-2 text-left transition-colors hover:bg-surface"
        >
          <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-indigo-500 to-cyan-500 text-xs font-semibold text-white">
            {initials}
          </span>
          <div className="min-w-0 flex-1">
            <p className="truncate text-sm font-medium text-foreground">
              {user?.display_name ?? "User"}
            </p>
            <p className="truncate text-[11px] text-subtle">
              {user?.plan ?? "Free"}
            </p>
          </div>
          <ChevronUp
            className={cn(
              "h-4 w-4 shrink-0 text-subtle transition-transform",
              profileMenuOpen ? "rotate-180" : ""
            )}
          />
        </button>
      </div>
    </div>
  );

  return (
    <>
      {/* Desktop Collapsible Sidebar (lg+ so tablets get generous chat width) */}
      <aside
        className={cn(
          "hidden h-full shrink-0 overflow-hidden transition-[width] duration-200 ease-out lg:block",
          isDesktopOpen ? "w-[272px]" : "w-0"
        )}
      >
        {sidebarContent(false)}
      </aside>

      {/* Mobile & Tablet Slide-Over Drawer */}
      <div
        className={cn(
          "fixed inset-0 z-50 lg:hidden",
          isMobileOpen ? "pointer-events-auto" : "pointer-events-none"
        )}
        aria-hidden={!isMobileOpen}
      >
        <div
          onClick={onCloseMobile}
          className={cn(
            "absolute inset-0 bg-black/75 backdrop-blur-xs transition-opacity duration-200",
            isMobileOpen ? "opacity-100" : "opacity-0"
          )}
        />
        <aside
          className={cn(
            "relative h-full w-[272px] transition-transform duration-200 ease-out",
            isMobileOpen ? "translate-x-0" : "-translate-x-full"
          )}
        >
          {sidebarContent(true)}
        </aside>
      </div>
    </>
  );
}
