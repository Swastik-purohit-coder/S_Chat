"use client";

import {
  ArrowUpRight,
  Code2,
  Database,
  FileText,
  Layers,
} from "lucide-react";
import { BrandLogo } from "@/components/ui/BrandLogo";
import { SUGGESTED_PROMPTS } from "@/lib/chat-config";
import type { SuggestedPrompt } from "@/types/chat";

interface WelcomeScreenProps {
  onSelectPrompt: (prompt: string) => void;
}

const CATEGORY_ICON: Record<SuggestedPrompt["category"], typeof Code2> = {
  code: Code2,
  architecture: Layers,
  data: Database,
  writing: FileText,
};

export function WelcomeScreen({ onSelectPrompt }: WelcomeScreenProps) {
  return (
    <div className="flex min-h-0 flex-1 flex-col items-center justify-center overflow-y-auto px-4 py-8 sm:px-6">
      <div className="w-full max-w-2xl space-y-8">
        {/* Hero */}
        <div className="flex flex-col items-center text-center">
          <div className="relative mb-5">
            <div
              aria-hidden="true"
              className="absolute -inset-3 rounded-full bg-gradient-to-tr from-accent/25 to-accent-cyan/20 blur-xl"
            />
            <BrandLogo size="lg" className="relative" />
          </div>
          <h1 className="text-2xl font-semibold tracking-tight text-foreground sm:text-3xl">
            How can I help today?
          </h1>
          <p className="mt-2 max-w-md text-sm leading-relaxed text-muted">
            Your private AI workspace for writing, coding, and problem-solving.
          </p>
        </div>

        {/* Suggested Prompt Cards */}
        <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
          {SUGGESTED_PROMPTS.map((item) => {
            const Icon = CATEGORY_ICON[item.category];
            return (
              <button
                key={item.id}
                type="button"
                onClick={() => onSelectPrompt(item.prompt)}
                className="group flex flex-col justify-between rounded-2xl border border-border bg-surface/80 p-4 text-left transition-all hover:border-accent/40 hover:bg-surface-elevated active:scale-[0.99]"
              >
                <div className="flex items-start justify-between gap-3">
                  <span className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg border border-border-strong bg-surface-elevated text-indigo-400 transition-colors group-hover:border-accent/30 group-hover:text-accent-cyan">
                    <Icon className="h-4 w-4" />
                  </span>
                  <ArrowUpRight className="h-4 w-4 shrink-0 text-subtle transition-transform group-hover:translate-x-0.5 group-hover:-translate-y-0.5 group-hover:text-foreground" />
                </div>
                <div className="mt-3">
                  <p className="text-sm font-medium text-foreground">
                    {item.title}
                  </p>
                  <p className="mt-0.5 text-xs text-subtle">{item.subtitle}</p>
                </div>
              </button>
            );
          })}
        </div>
      </div>
    </div>
  );
}
