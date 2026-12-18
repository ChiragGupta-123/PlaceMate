import * as React from "react";
import { MAX_EXECUTION_ATTEMPTS, MAX_INFRA_RETRIES } from "@/lib/constants";
import { cn } from "@/lib/utils";

export interface AttemptCounterProps {
  executionAttempts: number;
  infraRetries?: number;
  className?: string;
}

export function AttemptCounter({
  executionAttempts,
  infraRetries = 0,
  className,
}: AttemptCounterProps): React.ReactElement {
  const exhausted = executionAttempts >= MAX_EXECUTION_ATTEMPTS;

  return (
    <div className={cn("flex flex-wrap items-center gap-2 text-xs tabular-nums", className)}>
      <span
        className={cn(
          "inline-flex items-center gap-1 rounded-md border px-2.5 py-1 font-medium",
          exhausted
            ? "border-status-warning/30 bg-status-warning-bg text-status-warning"
            : "border-border bg-surface text-ink",
        )}
      >
        Attempt <strong>{executionAttempts}</strong> of {MAX_EXECUTION_ATTEMPTS}
      </span>

      {infraRetries > 0 ? (
        <span className="inline-flex items-center rounded-md border border-status-warning/30 bg-status-warning-bg px-2.5 py-1 text-status-warning">
          Infra retries: {infraRetries}/{MAX_INFRA_RETRIES}
        </span>
      ) : null}
    </div>
  );
}
