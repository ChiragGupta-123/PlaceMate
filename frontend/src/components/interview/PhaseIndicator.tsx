import * as React from "react";
import { INTERVIEW_PHASES } from "@/lib/constants";
import { cn } from "@/lib/utils";

export interface PhaseIndicatorProps {
  currentPhase: string;
  className?: string;
}

export function PhaseIndicator({
  currentPhase,
  className,
}: PhaseIndicatorProps): React.ReactElement {
  const currentIndex = INTERVIEW_PHASES.findIndex((p) => p.key === currentPhase);

  return (
    <nav aria-label="Interview phases" className={cn("flex flex-wrap gap-1.5", className)}>
      {INTERVIEW_PHASES.map((phase, idx) => {
        const isActive = phase.key === currentPhase;
        const isDone = currentIndex > -1 && idx < currentIndex;

        return (
          <span
            key={phase.key}
            className={cn(
              "inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium transition-colors",
              isActive && "border-brand/50 bg-brand-soft text-brand",
              isDone && "border-status-success/30 bg-status-success-bg text-status-success",
              !isActive && !isDone && "border-border-subtle bg-subtle text-muted",
            )}
          >
            {phase.label}
          </span>
        );
      })}
    </nav>
  );
}
