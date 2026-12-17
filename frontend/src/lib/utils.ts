import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";
import type { Conversation } from "@/types/chat";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function createId(prefix = "id"): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return `${prefix}_${crypto.randomUUID()}`;
  }
  return `${prefix}_${Date.now()}_${Math.random().toString(36).slice(2, 9)}`;
}

export function deriveConversationTitle(prompt: string): string {
  const cleaned = prompt.replace(/\s+/g, " ").trim();
  if (!cleaned) return "New Chat";
  return cleaned.length > 44 ? `${cleaned.slice(0, 44).trimEnd()}...` : cleaned;
}

export type ConversationGroupLabel =
  | "Pinned"
  | "Today"
  | "Yesterday"
  | "Previous 7 Days"
  | "Older";

export interface ConversationGroup {
  label: ConversationGroupLabel;
  items: Conversation[];
}

export function groupConversationsByDate(
  conversations: Conversation[],
  now = new Date()
): ConversationGroup[] {
  const startOfToday = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  const startOfYesterday = new Date(startOfToday);
  startOfYesterday.setDate(startOfYesterday.getDate() - 1);
  const startOfWeek = new Date(startOfToday);
  startOfWeek.setDate(startOfWeek.getDate() - 7);

  const buckets: Record<ConversationGroupLabel, Conversation[]> = {
    Pinned: [],
    Today: [],
    Yesterday: [],
    "Previous 7 Days": [],
    Older: [],
  };

  const sorted = [...conversations].sort(
    (a, b) => new Date(b.updatedAt).getTime() - new Date(a.updatedAt).getTime()
  );

  for (const conv of sorted) {
    if (conv.isPinned) {
      buckets.Pinned.push(conv);
      continue;
    }
    const updated = new Date(conv.updatedAt);
    if (updated >= startOfToday) {
      buckets.Today.push(conv);
    } else if (updated >= startOfYesterday) {
      buckets.Yesterday.push(conv);
    } else if (updated >= startOfWeek) {
      buckets["Previous 7 Days"].push(conv);
    } else {
      buckets.Older.push(conv);
    }
  }

  const order: ConversationGroupLabel[] = [
    "Pinned",
    "Today",
    "Yesterday",
    "Previous 7 Days",
    "Older",
  ];

  return order
    .filter((label) => buckets[label].length > 0)
    .map((label) => ({ label, items: buckets[label] }));
}

export function formatRelativeTime(isoDate: string): string {
  const date = new Date(isoDate);
  return date.toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" });
}
