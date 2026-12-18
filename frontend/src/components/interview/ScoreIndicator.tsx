import * as React from "react";
import { MAX_EXECUTION_ATTEMPTS, MAX_INFRA_RETRIES } from "@/lib/constants";
import { cn } from "@/lib/utils";

export interface ScoreIndicatorProps {
  currentTurn: number;
  totalTurns: number;
  executionAttempts: number;
  infraRetries: number;
  className?: string;
}

export function ScoreIndicator({
  currentTurn,
  totalTurns,
  executionAttempts,
  infraRetries,
  className,
}: ScoreIndicatorProps): React.ReactElement {
  return (
    <div className={cn("flex flex-wrap items-center gap-2 text-xs tabular-nums text-muted", className)}>
      <span className="rounded-md border border-border bg-surface px-2.5 py-1">
        Turn{" "}
        <strong className="font-semibold text-ink">
          {Math.min(currentTurn, Math.max(totalTurns, currentTurn))}
        </strong>
        /{totalTurns}
      </span>
      <span className="rounded-md border border-border bg-surface px-2.5 py-1">
        Attempt{" "}
        <strong className="font-semibold text-ink">{executionAttempts}</strong> of{" "}
        {MAX_EXECUTION_ATTEMPTS}
      </span>
      {infraRetries > 0 ? (
        <span className="rounded-md border border-status-warning/30 bg-status-warning-bg px-2.5 py-1 text-status-warning">
          Retries {infraRetries}/{MAX_INFRA_RETRIES}
        </span>
      ) : null}
    </div>
  );
}
