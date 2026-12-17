export type MessageRole = "user" | "assistant";

export type MessageStatus = "streaming" | "completed" | "stopped" | "error";

export interface Message {
  id: string;
  role: MessageRole;
  content: string;
  thinking?: string;
  createdAt: string;
  model?: string;
  status?: MessageStatus;
  errorMessage?: string;
}

export interface Conversation {
  id: string;
  title: string;
  model: string;
  isPinned?: boolean;
  createdAt: string;
  updatedAt: string;
  messages: Message[];
}

export interface ModelOption {
  id: string;
  name: string;
  badge: string;
  description: string;
}

export interface SuggestedPrompt {
  id: string;
  title: string;
  subtitle: string;
  prompt: string;
  category: "code" | "architecture" | "data" | "writing";
}

export interface UserProfile {
  name: string;
  email: string;
  plan: string;
  initials: string;
}
