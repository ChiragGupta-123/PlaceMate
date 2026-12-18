"use client";

import * as React from "react";
import Link from "next/link";
import { useQueries } from "@tanstack/react-query";
import { ArrowRight, Award, BarChart3, Play, Trash2 } from "lucide-react";
import { LazyScoreTrendChart } from "@/components/features/dashboard/LazyScoreTrendChart";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { EmptyState } from "@/components/ui/empty-state";
import { getInterview, getReport } from "@/lib/api";
import { VERDICT_LABELS } from "@/lib/constants";
import {
  readSessionHistory,
  removeStoredKey,
  STORAGE_KEYS,
  upsertSessionHistory,
} from "@/lib/storage/safeStorage";
import type { StoredSessionSummary } from "@/lib/types/storage";

function getVerdictVariant(verdict?: string): BadgeVariant {
  if (verdict === "strong_hire" || verdict === "hire") {
    return "success";
  }
  if (verdict === "lean_no_hire") {
    return "warning";
  }
  if (verdict === "no_hire") {
    return "destructive";
  }
  return "secondary";
}

export function DashboardView(): React.ReactElement {
  const [sessions, setSessions] = React.useState<StoredSessionSummary[]>([]);
  const [hydrated, setHydrated] = React.useState(false);

  React.useEffect(() => {
    setSessions(readSessionHistory());
    setHydrated(true);
  }, []);

  // Hydrate latest state/report via existing GET endpoints cleanly (G1, max 10 recent)
  const syncQueries = useQueries({
    queries: sessions.slice(0, 10).map((item) => ({
      queryKey: ["dashboard-session", item.sessionId],
      queryFn: async (): Promise<StoredSessionSummary> => {
        try {
          const state = await getInterview(item.sessionId);
          let totalScore = item.totalScore;
          let verdict = item.verdict;

          if (state.is_complete && typeof totalScore !== "number") {
            try {
              const report = await getReport(item.sessionId);
              totalScore = report.total_score;
              verdict = report.verdict;
            } catch {
              // Report may not be ready yet; keep existing cached state.
            }
          }

          const updated: StoredSessionSummary = {
            ...item,
            candidateName: state.candidate_name,
            targetCompany: state.target_company,
            targetRole: state.target_role,
            mode: state.interview_mode,
            difficulty: state.difficulty,
            isComplete: state.is_complete,
            totalScore,
            verdict,
            updatedAt: new Date().toISOString(),
          };
          upsertSessionHistory(updated);
          return updated;
        } catch {
          // Offline or expired server session: gracefully retain local summary.
          return item;
        }
      },
      staleTime: 30_000,
      retry: false,
    })),
  });

  const mergedSessions = React.useMemo(() => {
    const queryMap = new Map<string, StoredSessionSummary>();
    for (const q of syncQueries) {
      if (q.data) {
        queryMap.set(q.data.sessionId, q.data);
      }
    }
    return sessions.map((item) => queryMap.get(item.sessionId) ?? item);
  }, [sessions, syncQueries]);

  const completedCount = mergedSessions.filter((s) => s.isComplete).length;
  const scoredList = mergedSessions.filter(
    (s) => typeof s.totalScore === "number",
  );
  const avgScore =
    scoredList.length > 0
      ? Math.round(
          scoredList.reduce((acc, s) => acc + (s.totalScore ?? 0), 0) /
            scoredList.length,
        )
      : null;

  const handleClearHistory = () => {
    removeStoredKey(STORAGE_KEYS.history);
    setSessions([]);
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold tracking-tight text-ink sm:text-3xl">
            Interview Dashboard
          </h1>
          <p className="text-sm text-muted">
            Session history cached in your browser and synced against the API when available.
          </p>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          {mergedSessions.length > 0 ? (
            <Button variant="outline" size="sm" onClick={handleClearHistory}>
              <Trash2 className="h-3.5 w-3.5" aria-hidden="true" />
              Clear History
            </Button>
          ) : null}
          <Link href="/setup">
            <Button>
              Start Interview
              <ArrowRight className="h-4 w-4" aria-hidden="true" />
            </Button>
          </Link>
        </div>
      </div>

      <div className="grid gap-4 sm:grid-cols-3">
        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted">
              Saved Sessions
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums text-ink">
              {mergedSessions.length}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted">
              Completed
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums text-ink">
              {completedCount}
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardHeader className="pb-2">
            <CardTitle className="text-xs font-medium uppercase tracking-wider text-muted">
              Average Score
            </CardTitle>
          </CardHeader>
          <CardContent>
            <p className="text-2xl font-bold tabular-nums text-ink">
              {avgScore === null ? "—" : `${avgScore}/100`}
            </p>
          </CardContent>
        </Card>
      </div>

      {!hydrated || mergedSessions.length === 0 ? (
        <EmptyState
          icon={<BarChart3 className="h-5 w-5" aria-hidden="true" />}
          title="No interviews recorded yet"
          description="Start your first mock interview to see session progress, resume active rounds, and chart your scores over time."
          action={
            <Link href="/setup">
              <Button>
                Start First Interview
                <ArrowRight className="h-4 w-4" aria-hidden="true" />
              </Button>
            </Link>
          }
        />
      ) : (
        <>
          <LazyScoreTrendChart sessions={mergedSessions} />

          <Card>
            <CardHeader>
              <CardTitle>Past &amp; Active Sessions</CardTitle>
            </CardHeader>
            <CardContent className="space-y-3">
              {mergedSessions.map((item) => {
                const verdictText = item.verdict
                  ? (VERDICT_LABELS[item.verdict] ?? item.verdict)
                  : item.isComplete
                    ? "Complete"
                    : "In Progress";

                return (
                  <div
                    key={item.sessionId}
                    className="flex flex-wrap items-center justify-between gap-3 rounded-lg border border-border bg-canvas p-3.5"
                  >
                    <div className="space-y-1">
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-semibold text-ink">
                          {item.targetCompany} — {item.targetRole}
                        </span>
                        <Badge variant="outline" className="capitalize">
                          {item.mode.replace("_", " ")}
                        </Badge>
                        <Badge variant="secondary" className="capitalize">
                          {item.difficulty}
                        </Badge>
                      </div>
                      <p className="text-xs text-muted">
                        Candidate: {item.candidateName} · Session{" "}
                        <code>{item.sessionId.slice(0, 8)}</code>
                      </p>
                    </div>

                    <div className="flex flex-wrap items-center gap-2">
                      {typeof item.totalScore === "number" ? (
                        <span className="font-mono text-sm font-bold tabular-nums text-ink">
                          {Math.round(item.totalScore)}/100
                        </span>
                      ) : null}
                      <Badge variant={getVerdictVariant(item.verdict)}>
                        {verdictText}
                      </Badge>

                      {item.isComplete ? (
                        <Link
                          href={`/report/${encodeURIComponent(item.sessionId)}`}
                        >
                          <Button size="sm" variant="outline">
                            <Award className="h-3.5 w-3.5" aria-hidden="true" />
                            Scorecard
                          </Button>
                        </Link>
                      ) : (
                        <Link
                          href={`/interview/${encodeURIComponent(item.sessionId)}`}
                        >
                          <Button size="sm">
                            <Play className="h-3.5 w-3.5" aria-hidden="true" />
                            Resume
                          </Button>
                        </Link>
                      )}
                    </div>
                  </div>
                );
              })}
            </CardContent>
          </Card>
        </>
      )}
    </div>
  );
}
