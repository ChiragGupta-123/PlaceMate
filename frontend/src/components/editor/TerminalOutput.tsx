import * as React from "react";
import { Terminal } from "lucide-react";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import type { ExecutionPublicSummary } from "@/types/code";

export interface TerminalOutputProps {
  result: ExecutionPublicSummary | null;
  executionAttempts: number;
  infraRetries: number;
}

function getStatusVariant(status: string): BadgeVariant {
  if (status === "passed") {
    return "success";
  }
  if (status === "infra_error" || status === "not_evaluated") {
    return "warning";
  }
  return "destructive";
}

export function TerminalOutput({
  result,
  executionAttempts,
  infraRetries,
}: TerminalOutputProps): React.ReactElement {
  return (
    <div className="rounded-xl border border-border bg-canvas p-3.5">
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-xs font-semibold text-ink">
          <Terminal className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
          <span>Execution Output</span>
        </div>

        <div className="flex flex-wrap items-center gap-2 text-xs">
          {result ? (
            <Badge variant={getStatusVariant(result.status)} className="uppercase">
              {result.status.replace(/_/g, " ")}
            </Badge>
          ) : (
            <Badge variant="outline">Ready</Badge>
          )}
          <span className="tabular-nums text-muted">
            Attempts: <strong className="text-ink">{executionAttempts}</strong>
          </span>
          {infraRetries > 0 ? (
            <span className="tabular-nums text-status-warning">
              Infra retries: {infraRetries}
            </span>
          ) : null}
        </div>
      </div>

      {!result ? (
        <p className="font-mono text-xs text-muted">
          Submit your solution to evaluate against sandbox test cases.
        </p>
      ) : (
        <div className="space-y-2 font-mono text-xs">
          <div className="flex flex-wrap gap-4 tabular-nums text-ink">
            <span>
              Tests:{" "}
              <strong>
                {result.passed_count}/{result.total_count}
              </strong>
            </span>
            {result.perf_ok !== null ? (
              <span>
                Performance:{" "}
                <strong
                  className={
                    result.perf_ok ? "text-status-success" : "text-status-warning"
                  }
                >
                  {result.perf_ok ? "OK" : "Suboptimal"}
                </strong>
              </span>
            ) : null}
            {result.cpu_time_ms !== null ? (
              <span>Time: {result.cpu_time_ms.toFixed(1)} ms</span>
            ) : null}
            {result.memory_kb !== null ? (
              <span>Memory: {result.memory_kb} KB</span>
            ) : null}
          </div>

          {result.status === "not_evaluated" ? (
            <p className="rounded border border-status-warning/30 bg-status-warning-bg p-2 text-status-warning">
              Sandbox was temporarily unavailable. Your code is saved and not penalized.
            </p>
          ) : null}

          {result.message ? (
            <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded border border-border bg-surface p-2.5 text-ink">
              {result.message}
            </pre>
          ) : null}

          {result.error ? (
            <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded border border-status-danger/30 bg-status-danger-bg p-2.5 text-status-danger">
              {result.error}
            </pre>
          ) : null}
        </div>
      )}
    </div>
  );
}
