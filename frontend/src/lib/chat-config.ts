import type { SuggestedPrompt } from "@/types/chat";

export const ASSISTANT_NAME = "S_Chat";
export const DEFAULT_MODEL_ID = "s_chat";

export const SUGGESTED_PROMPTS: SuggestedPrompt[] = [
  {
    id: "prompt-api",
    title: "Design a clean REST API",
    subtitle: "Endpoints, validation & error responses",
    prompt:
      "Help me design a clean, well-structured REST API specification with consistent JSON validation and error handling.",
    category: "architecture",
  },
  {
    id: "prompt-react",
    title: "Write a reusable React hook",
    subtitle: "TypeScript cancellation & state management",
    prompt:
      "Write a clean, reusable React TypeScript hook for managing cancellable async requests with AbortController.",
    category: "code",
  },
  {
    id: "prompt-sql",
    title: "Optimize SQL query indexes",
    subtitle: "Composite indexes & pagination patterns",
    prompt:
      "Explain how to choose composite B-tree indexes for paginated conversation lists and chronological message history.",
    category: "data",
  },
  {
    id: "prompt-writing",
    title: "Draft an engineering summary",
    subtitle: "Clear milestones, risks & action items",
    prompt:
      "Help me write a concise, structured technical summary for stakeholders covering milestones, risks, and next steps.",
    category: "writing",
  },
];
