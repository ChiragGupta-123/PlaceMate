"use client";

import * as React from "react";
import { Clock } from "lucide-react";
import { useInterviewTimer } from "@/hooks/useInterviewTimer";
import { cn } from "@/lib/utils";

export interface TimerProps {
  active: boolean;
  className?: string;
}

export function Timer({ active, className }: TimerProps): React.ReactElement {
  const { formattedTime } = useInterviewTimer(active);

  return (
    <div
      className={cn(
        "inline-flex items-center gap-1.5 rounded-lg border border-border bg-surface px-3 py-1.5 font-mono text-xs tabular-nums text-ink",
        className,
      )}
      aria-label="Interview timer"
    >
      <Clock className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
      <span>{formattedTime}</span>
    </div>
  );
}
