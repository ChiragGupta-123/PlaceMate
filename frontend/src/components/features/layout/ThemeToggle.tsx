"use client";

import * as React from "react";
import { Monitor, Moon, Sun } from "lucide-react";
import { useTheme } from "@/hooks/useTheme";
import { cn } from "@/lib/utils";

const LABELS = {
  light: "Light",
  dark: "Dark",
  system: "System",
} as const;

const NEXT_LABELS = {
  light: "Dark",
  dark: "System",
  system: "Light",
} as const;

export function ThemeToggle({
  className,
}: {
  className?: string;
}): React.ReactElement {
  const { mounted, theme, cycleTheme } = useTheme();

  if (!mounted) {
    return (
      <span
        aria-hidden="true"
        data-testid="theme-toggle-placeholder"
        className={cn(
          "inline-flex h-9 w-[92px] items-center justify-center rounded-lg border border-border bg-subtle",
          className,
        )}
      />
    );
  }

  const Icon = theme === "light" ? Sun : theme === "dark" ? Moon : Monitor;

  return (
    <button
      type="button"
      onClick={cycleTheme}
      aria-label={`Theme: ${LABELS[theme]}. Switch to ${NEXT_LABELS[theme]}`}
      className={cn(
        "inline-flex h-9 min-w-[92px] items-center justify-center gap-1.5 rounded-lg border border-border bg-surface px-3 text-xs font-medium text-ink transition-colors hover:bg-subtle focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-canvas",
        className,
      )}
    >
      <Icon className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
      <span>{LABELS[theme]}</span>
    </button>
  );
}
