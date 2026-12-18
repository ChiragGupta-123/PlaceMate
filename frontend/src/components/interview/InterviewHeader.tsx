"use client";

import * as React from "react";
import Link from "next/link";
import { Award, Briefcase } from "lucide-react";
import { CountdownTimer } from "@/components/features/workspace/CountdownTimer";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { PhaseIndicator } from "@/components/interview/PhaseIndicator";
import { ScoreIndicator } from "@/components/interview/ScoreIndicator";
import type { InterviewStateResponse } from "@/types/interview";

export interface InterviewHeaderProps {
  session: InterviewStateResponse;
}

export function InterviewHeader({
  session,
}: InterviewHeaderProps): React.ReactElement {
  return (
    <header className="border-b border-border bg-surface px-4 py-3 sm:px-6">
      <div className="mx-auto flex max-w-7xl flex-col gap-3">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div className="flex flex-wrap items-center gap-3">
            <div className="flex items-center gap-2">
              <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-brand-soft text-brand">
                <Briefcase className="h-4 w-4" aria-hidden="true" />
              </div>
              <div>
                <h1 className="text-sm font-semibold text-ink sm:text-base">
                  {session.target_company} — {session.target_role}
                </h1>
                <p className="text-xs text-muted">
                  Candidate: {session.candidate_name}
                </p>
              </div>
            </div>

            <div className="flex items-center gap-1.5">
              <Badge variant="outline" className="capitalize">
                {session.interview_mode.replace("_", " ")}
              </Badge>
              <Badge variant="secondary" className="capitalize">
                {session.difficulty}
              </Badge>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <ScoreIndicator
              currentTurn={session.current_turn}
              totalTurns={session.total_turns}
              executionAttempts={session.execution_attempts}
              infraRetries={session.infra_retries}
            />
            <CountdownTimer
              sessionId={session.session_id}
              mode={session.interview_mode}
              isComplete={session.is_complete}
            />
            {session.is_complete ? (
              <Link href={`/report/${encodeURIComponent(session.session_id)}`}>
                <Button size="sm" variant="default">
                  <Award className="h-4 w-4" />
                  View Scorecard
                </Button>
              </Link>
            ) : null}
          </div>
        </div>

        <PhaseIndicator currentPhase={session.interview_phase} />
      </div>
    </header>
  );
}
