"use client";

import * as React from "react";
import { Gauge, ShieldCheck, Terminal } from "lucide-react";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Tabs, type TabItem } from "@/components/ui/tabs";
import { sanitizePlainText } from "@/lib/sanitize";
import type { ExecutionPublicSummary } from "@/lib/types/code";

export interface ConsoleTabsProps {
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

function getHiddenSummaryText(result: ExecutionPublicSummary | null): {
  variant: BadgeVariant;
  label: string;
  detail: string;
} {
  if (!result) {
    return {
      variant: "outline",
      label: "Pending",
      detail:
        "Submit your solution to see aggregate pass/fail verification. Individual hidden test cases and inputs are never exposed.",
    };
  }
  if (result.status === "not_evaluated" || result.status === "infra_error") {
    return {
      variant: "warning",
      label: "Not Evaluated",
      detail:
        "Sandbox infrastructure was unavailable during this attempt. Hidden test evaluation was skipped without penalty.",
    };
  }
  if (result.status === "passed" && result.passed_count >= result.total_count) {
    return {
      variant: "success",
      label: "All Passed",
      detail: `Aggregate check passed (${result.passed_count}/${result.total_count} total tests passed, including hidden cases).`,
    };
  }
  return {
    variant: "destructive",
    label: "Failed",
    detail: `Aggregate suite completed with ${result.passed_count}/${result.total_count} total tests passing. Review edge cases and retry if attempts remain.`,
  };
}

export function ConsoleTabs({
  result,
  executionAttempts,
  infraRetries,
}: ConsoleTabsProps): React.ReactElement {
  const hiddenSummary = getHiddenSummaryText(result);

  const items: TabItem[] = [
    {
      id: "summary",
      label: "Test Summary",
      badge: result ? (
        <Badge variant={getStatusVariant(result.status)} className="uppercase">
          {result.status.replace(/_/g, " ")}
        </Badge>
      ) : null,
      content: !result ? (
        <p className="font-mono text-xs text-muted">
          No submission run yet. Press Submit Code (Ctrl+Enter) to evaluate against
          the sandbox suite.
        </p>
      ) : (
        <div className="space-y-3 text-xs">
          <div className="flex flex-wrap items-center gap-4 font-mono tabular-nums text-ink">
            <span>
              Aggregate Passed:{" "}
              <strong>
                {result.passed_count}/{result.total_count}
              </strong>
            </span>
            <span>
              Attempt: <strong>{executionAttempts}</strong>
            </span>
            {infraRetries > 0 ? (
              <span className="text-status-warning">
                Infra retries: {infraRetries}
              </span>
            ) : null}
          </div>

          {result.status === "not_evaluated" ? (
            <Alert variant="warning">
              <AlertTitle>Not scored (technical problem)</AlertTitle>
              <AlertDescription>
                Sandbox execution could not complete due to repeated infrastructure
                errors. You will not be penalized.
              </AlertDescription>
            </Alert>
          ) : null}

          {result.message ? (
            <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded-lg border border-border bg-canvas p-3 font-mono text-xs text-ink">
              {sanitizePlainText(result.message)}
            </pre>
          ) : null}

          {result.error ? (
            <pre className="max-h-36 overflow-auto whitespace-pre-wrap rounded-lg border border-status-danger/30 bg-status-danger-bg p-3 font-mono text-xs text-status-danger">
              {sanitizePlainText(result.error)}
            </pre>
          ) : null}
        </div>
      ),
    },
    {
      id: "hidden",
      label: "Hidden Suite",
      badge: (
        <Badge variant={hiddenSummary.variant}>{hiddenSummary.label}</Badge>
      ),
      content: (
        <div className="space-y-2 rounded-lg border border-border bg-canvas p-3.5 text-xs">
          <div className="flex items-center gap-2 font-semibold text-ink">
            <ShieldCheck className="h-4 w-4 text-brand" aria-hidden="true" />
            <span>Private Test Suite Status: {hiddenSummary.label}</span>
          </div>
          <p className="leading-relaxed text-muted">{hiddenSummary.detail}</p>
        </div>
      ),
    },
    {
      id: "performance",
      label: "Performance",
      content: !result ? (
        <p className="font-mono text-xs text-muted">
          Runtime and memory telemetry appear here after submitting code.
        </p>
      ) : (
        <div className="grid gap-3 sm:grid-cols-3">
          <div className="rounded-lg border border-border bg-canvas p-3">
            <div className="flex items-center gap-1.5 text-xs text-muted">
              <Gauge className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
              <span>Complexity Target</span>
            </div>
            <p className="mt-1 text-sm font-semibold text-ink">
              {result.perf_ok === null
                ? "Not evaluated"
                : result.perf_ok
                  ? "Optimal"
                  : "Suboptimal"}
            </p>
          </div>
          <div className="rounded-lg border border-border bg-canvas p-3">
            <div className="text-xs text-muted">CPU Time</div>
            <p className="mt-1 font-mono text-sm font-semibold tabular-nums text-ink">
              {result.cpu_time_ms.toFixed(1)} ms
            </p>
          </div>
          <div className="rounded-lg border border-border bg-canvas p-3">
            <div className="text-xs text-muted">Memory</div>
            <p className="mt-1 font-mono text-sm font-semibold tabular-nums text-ink">
              {Math.round(result.memory_kb)} KB
            </p>
          </div>
        </div>
      ),
    },
  ];

  return (
    <section
      aria-label="Execution console"
      className="rounded-xl border border-border bg-surface p-3.5 shadow-sm"
    >
      <div className="mb-1 flex items-center justify-between gap-2 px-1">
        <div className="flex items-center gap-2 text-xs font-semibold text-ink">
          <Terminal className="h-3.5 w-3.5 text-brand" aria-hidden="true" />
          <span>Execution Console</span>
        </div>
      </div>

      <Tabs ariaLabel="Console output views" items={items} defaultValue="summary" />
    </section>
  );
}
