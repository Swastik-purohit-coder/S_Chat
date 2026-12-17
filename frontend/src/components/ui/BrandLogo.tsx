import { useId } from "react";
import { cn } from "@/lib/utils";

interface BrandLogoProps {
  size?: "sm" | "md" | "lg";
  showWordmark?: boolean;
  subtitle?: string;
  className?: string;
}

const SIZE_CLASSES: Record<NonNullable<BrandLogoProps["size"]>, string> = {
  sm: "h-7 w-7 rounded-lg",
  md: "h-8 w-8 rounded-xl",
  lg: "h-12 w-12 rounded-2xl",
};

export function BrandLogo({
  size = "md",
  showWordmark = false,
  subtitle,
  className,
}: BrandLogoProps) {
  const gradientId = useId();

  return (
    <div className={cn("inline-flex items-center gap-2.5", className)}>
      <span
        className={cn(
          "relative flex shrink-0 items-center justify-center border border-white/10 bg-[#12151E] shadow-sm ring-1 ring-indigo-500/20",
          SIZE_CLASSES[size]
        )}
      >
        <svg
          viewBox="0 0 64 64"
          fill="none"
          aria-hidden="true"
          className="h-[72%] w-[72%]"
        >
          <defs>
            <linearGradient
              id={gradientId}
              x1="10"
              y1="10"
              x2="54"
              y2="54"
              gradientUnits="userSpaceOnUse"
            >
              <stop offset="0%" stopColor="#818CF8" />
              <stop offset="100%" stopColor="#22D3EE" />
            </linearGradient>
          </defs>
          <path
            d="M41 18.5C41 15.2 37.3 13 31 13C24.5 13 21 15.9 21 20C21 24.4 25.2 26.2 31.6 27.6C38.2 29 42.8 31.1 42.8 36.8C42.8 42 38 45.2 30.4 45.2C23.8 45.2 19.8 42.7 19 38.6"
            stroke={`url(#${gradientId})`}
            strokeWidth="5.2"
            strokeLinecap="round"
          />
          <path
            d="M20 52H44"
            stroke="#22D3EE"
            strokeWidth="4"
            strokeLinecap="round"
            strokeOpacity="0.9"
          />
          <circle cx="48" cy="15.5" r="3.4" fill="#22D3EE" />
        </svg>
      </span>

      {showWordmark && (
        <div className="flex flex-col text-left">
          <span className="text-sm font-semibold tracking-tight text-foreground">
            S_Chat
          </span>
          {subtitle && (
            <span className="text-[11px] leading-none text-subtle">
              {subtitle}
            </span>
          )}
        </div>
      )}
    </div>
  );
}
