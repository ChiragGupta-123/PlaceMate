"use client";

import * as React from "react";
import { Clock } from "lucide-react";
import { useCountdownTimer } from "@/hooks/useCountdownTimer";
import { cn } from "@/lib/utils";

export interface CountdownTimerProps {
  sessionId: string;
  mode: string;
  isComplete: boolean;
  className?: string;
}

export function CountdownTimer({
  sessionId,
  mode,
  isComplete,
  className,
}: CountdownTimerProps): React.ReactElement {
  const { formattedTime, isLow, isExpired } = useCountdownTimer(
    sessionId,
    mode,
    isComplete,
  );

  return (
    <div
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg border px-3 py-1.5 font-mono text-xs tabular-nums",
        isExpired
          ? "border-status-danger/30 bg-status-danger-bg text-status-danger"
          : isLow
            ? "border-status-warning/30 bg-status-warning-bg text-status-warning"
            : "border-border bg-surface text-ink",
        className,
      )}
      aria-label={`Advisory countdown timer: ${formattedTime} remaining`}
      title="Advisory client-side pacing countdown (turn limits are managed server-side)"
    >
      <Clock
        className={cn(
          "h-3.5 w-3.5",
          isExpired
            ? "text-status-danger"
            : isLow
              ? "text-status-warning"
              : "text-brand",
        )}
        aria-hidden="true"
      />
      <span>{formattedTime}</span>
      <span className="hidden text-[10px] font-sans uppercase tracking-wide text-muted sm:inline">
        {isComplete ? "Done" : isExpired ? "Overtime" : "Advisory"}
      </span>
    </div>
  );
}
