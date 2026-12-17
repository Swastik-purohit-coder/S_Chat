"use client";

import { AlertTriangle, Menu, PanelLeftOpen, SquarePen } from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";

interface ChatHeaderProps {
  isDesktopSidebarOpen: boolean;
  onOpenDesktopSidebar: () => void;
  onOpenMobileSidebar: () => void;
  onNewChat: () => void;
  isBackendOnline?: boolean | null;
}

export function ChatHeader({
  isDesktopSidebarOpen,
  onOpenDesktopSidebar,
  onOpenMobileSidebar,
  onNewChat,
  isBackendOnline = null,
}: ChatHeaderProps) {
  return (
    <header className="flex h-14 shrink-0 items-center justify-between border-b border-border bg-background/85 px-3 backdrop-blur-md sm:px-5">
      <div className="flex min-w-0 items-center gap-2">
        {/* Mobile & Tablet Drawer Toggle */}
        <button
          type="button"
          onClick={onOpenMobileSidebar}
          aria-label="Open navigation menu"
          className="rounded-lg p-2 text-muted transition-colors hover:bg-surface hover:text-foreground lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>

        {/* Desktop Sidebar Expand + Quick New Chat when collapsed */}
        {!isDesktopSidebarOpen && (
          <div className="hidden items-center gap-1 lg:flex">
            <button
              type="button"
              onClick={onOpenDesktopSidebar}
              title="Expand sidebar"
              aria-label="Expand sidebar"
              className="rounded-lg p-2 text-muted transition-colors hover:bg-surface hover:text-foreground"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
            <button
              type="button"
              onClick={onNewChat}
              title="New chat"
              aria-label="New chat"
              className="rounded-lg p-2 text-muted transition-colors hover:bg-surface hover:text-foreground"
            >
              <SquarePen className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Clean Product Identity (no model/runtime jargon) */}
        <div className="flex items-center gap-2.5">
          <BrandLogo
            size="sm"
            className={isDesktopSidebarOpen ? "lg:hidden" : undefined}
          />
          <span className="text-sm font-semibold tracking-tight text-foreground">
            S_Chat
          </span>
        </div>
      </div>

      {/* Surface only actionable offline state; zero noisy stack badges */}
      <div className="flex items-center gap-2">
        {isBackendOnline === false && (
          <span
            role="status"
            className="inline-flex items-center gap-1.5 rounded-full border border-red-500/30 bg-red-500/10 px-2.5 py-1 text-[11px] font-medium text-red-300"
          >
            <AlertTriangle className="h-3 w-3" />
            Connection lost
          </span>
        )}
      </div>
    </header>
  );
}
