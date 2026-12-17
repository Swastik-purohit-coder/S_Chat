import type { ReactNode } from "react";
import { BrandLogo } from "@/components/ui/BrandLogo";

interface AuthShellProps {
  title: string;
  subtitle: string;
  children: ReactNode;
  footer: ReactNode;
}

export function AuthShell({
  title,
  subtitle,
  children,
  footer,
}: AuthShellProps) {
  return (
    <div className="relative flex min-h-dvh w-full items-center justify-center overflow-hidden bg-background px-4 py-10 text-foreground">
      {/* Subtle ambient Midnight Ink + Indigo/Cyan glow */}
      <div
        aria-hidden="true"
        className="pointer-events-none absolute top-[-120px] left-1/2 h-[360px] w-[540px] -translate-x-1/2 rounded-full bg-gradient-to-tr from-accent/15 via-indigo-500/10 to-accent-cyan/10 blur-3xl"
      />

      <div className="relative w-full max-w-md space-y-6 rounded-2xl border border-border-strong bg-surface/95 p-6 shadow-2xl backdrop-blur-sm sm:p-8">
        <div className="flex flex-col items-center text-center">
          <BrandLogo size="lg" className="mb-4" />
          <h1 className="text-xl font-semibold tracking-tight text-foreground">
            {title}
          </h1>
          <p className="mt-1.5 text-sm text-muted">{subtitle}</p>
        </div>

        {children}

        <div className="pt-1 text-center text-xs text-muted">{footer}</div>
      </div>
    </div>
  );
}
