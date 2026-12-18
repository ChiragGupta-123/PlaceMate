"use client";

import * as React from "react";
import Link from "next/link";
import { Award, ArrowLeft } from "lucide-react";
import { SplitWorkspace } from "@/components/features/workspace/SplitWorkspace";
import { InterviewHeader } from "@/components/interview/InterviewHeader";
import { Button } from "@/components/ui/button";
import { ErrorState } from "@/components/ui/error-state";
import { LoadingState } from "@/components/ui/loading-state";
import { useCodeRunner } from "@/hooks/useCodeRunner";
import { useInterview } from "@/hooks/useInterview";

export interface InterviewSessionPageProps {
  params: {
    sessionId: string;
  };
}

export default function InterviewSessionPage({
  params,
}: InterviewSessionPageProps): React.ReactElement {
  const { sessionId } = params;
  const { state, loadSession, sendAnswer } = useInterview();
  const {
    code,
    language,
    isSubmittingCode,
    canSubmit,
    draftSavedAtMs,
    setCode,
    setLanguage,
    runCode,
  } = useCodeRunner();

  React.useEffect(() => {
    if (state.session?.session_id !== sessionId) {
      void loadSession(sessionId);
    }
  }, [sessionId, state.session?.session_id, loadSession]);

  const session =
    state.session?.session_id === sessionId ? state.session : null;

  if (state.isLoading && !session) {
    return (
      <div className="mx-auto flex min-h-[60vh] max-w-lg items-center justify-center px-4">
        <LoadingState
          className="w-full"
          title="Loading interview workspace..."
          description="Fetching session state from the backend."
        />
      </div>
    );
  }

  if (!session) {
    return (
      <main className="mx-auto flex min-h-[60vh] max-w-xl items-center justify-center px-4">
        <ErrorState
          className="w-full"
          title="Interview Session Unavailable"
          message={state.error || "Could not load this interview session."}
          onRetry={() => {
            void loadSession(sessionId);
          }}
          action={
            <Link href="/">
              <Button variant="outline" size="sm">
                <ArrowLeft className="h-4 w-4" aria-hidden="true" />
                Back to Setup
              </Button>
            </Link>
          }
        />
      </main>
    );
  }

  return (
    <div className="flex flex-col bg-canvas">
      <InterviewHeader session={session} />

      <main className="mx-auto flex w-full max-w-7xl flex-1 flex-col gap-4 p-4 sm:p-6">
        {session.is_complete ? (
          <div className="flex flex-wrap items-center justify-between gap-3 rounded-xl border border-status-success/30 bg-status-success-bg px-4 py-3">
            <p className="text-sm font-medium text-status-success">
              Interview complete. Your evaluation scorecard is ready.
            </p>
            <Link href={`/report/${encodeURIComponent(session.session_id)}`}>
              <Button size="sm">
                <Award className="h-4 w-4" aria-hidden="true" />
                Open Scorecard
              </Button>
            </Link>
          </div>
        ) : null}

        <SplitWorkspace
          session={session}
          messages={state.messages}
          isStreaming={state.isStreaming}
          error={state.error}
          code={code}
          language={language}
          canSubmit={canSubmit}
          isSubmittingCode={isSubmittingCode}
          draftSavedAtMs={draftSavedAtMs}
          onCodeChange={setCode}
          onLanguageChange={setLanguage}
          onSendMessage={async (message) => {
            await sendAnswer(session.session_id, message);
          }}
          onSubmitCode={async (note) => {
            await runCode(session.session_id, note);
          }}
        />
      </main>
    </div>
  );
}
