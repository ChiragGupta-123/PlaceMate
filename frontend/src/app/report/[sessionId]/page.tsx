"use client";

import * as React from "react";
import Link from "next/link";
import { ArrowLeft, RotateCcw } from "lucide-react";
import { Scorecard } from "@/components/report/Scorecard";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";
import { useInterview } from "@/hooks/useInterview";

export interface ReportPageProps {
  params: {
    sessionId: string;
  };
}

export default function ReportPage({
  params,
}: ReportPageProps): React.ReactElement {
  const { sessionId } = params;
  const { state, loadReport, resetSession } = useInterview();

  React.useEffect(() => {
    if (state.report?.session_id !== sessionId) {
      void loadReport(sessionId);
    }
  }, [sessionId, state.report?.session_id, loadReport]);

  const report = state.report?.session_id === sessionId ? state.report : null;

  return (
    <main className="mx-auto min-h-screen max-w-5xl px-4 py-8 sm:px-6">
      <div className="no-print mb-6 flex flex-wrap items-center justify-between gap-3">
        <Link href={`/interview/${encodeURIComponent(sessionId)}`}>
          <Button variant="outline" size="sm">
            <ArrowLeft className="h-4 w-4" aria-hidden="true" />
            Back to Session
          </Button>
        </Link>

        <div className="flex items-center gap-2">
          <Link href="/dashboard">
            <Button variant="ghost" size="sm">
              Dashboard
            </Button>
          </Link>
          <Link href="/setup" onClick={() => resetSession()}>
            <Button variant="secondary" size="sm">
              <RotateCcw className="h-4 w-4" aria-hidden="true" />
              New Interview
            </Button>
          </Link>
        </div>
      </div>

      {state.isLoading && !report ? (
        <LoadingState
          className="my-12"
          title="Loading scorecard report..."
          description="Retrieving finalized rubric evaluation."
        />
      ) : report ? (
        <Scorecard report={report} />
      ) : (
        <ErrorState
          title="Scorecard Unavailable"
          message={
            state.error || "No report is available yet for this session."
          }
          onRetry={() => {
            void loadReport(sessionId);
          }}
          action={
            <Link href={`/interview/${encodeURIComponent(sessionId)}`}>
              <Button variant="default" size="sm">
                Return to Interview
              </Button>
            </Link>
          }
        />
      )}
    </main>
  );
}
