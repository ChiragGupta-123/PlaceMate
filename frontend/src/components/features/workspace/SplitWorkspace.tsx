"use client";

import * as React from "react";
import { Code2, Send } from "lucide-react";
import { ChatInterface } from "@/components/chat/ChatInterface";
import { LanguageSelect } from "@/components/editor/LanguageSelect";
import { QuestionPanel } from "@/components/interview/QuestionPanel";
import { AttemptCounter } from "@/components/features/workspace/AttemptCounter";
import { ConsoleTabs } from "@/components/features/workspace/ConsoleTabs";
import { LazyMonacoEditor } from "@/components/features/workspace/LazyMonacoEditor";
import { SubmitConfirmDialog } from "@/components/features/workspace/SubmitConfirmDialog";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Tabs, type TabItem } from "@/components/ui/tabs";
import type { ChatMessage, InterviewStateResponse } from "@/lib/types/interview";

export interface SplitWorkspaceProps {
  session: InterviewStateResponse;
  messages: ChatMessage[];
  isStreaming: boolean;
  error: string | null;
  code: string;
  language: string;
  canSubmit: boolean;
  isSubmittingCode: boolean;
  draftSavedAtMs: number | null;
  onCodeChange: (code: string) => void;
  onLanguageChange: (language: string) => void;
  onSendMessage: (message: string) => Promise<void> | void;
  onSubmitCode: (note?: string) => Promise<void> | void;
}

const MIN_LEFT_PCT = 30;
const MAX_LEFT_PCT = 65;

export function SplitWorkspace({
  session,
  messages,
  isStreaming,
  error,
  code,
  language,
  canSubmit,
  isSubmittingCode,
  draftSavedAtMs,
  onCodeChange,
  onLanguageChange,
  onSendMessage,
  onSubmitCode,
}: SplitWorkspaceProps): React.ReactElement {
  const containerRef = React.useRef<HTMLDivElement | null>(null);
  const [leftWidthPct, setLeftWidthPct] = React.useState(44);
  const [isDragging, setIsDragging] = React.useState(false);
  const [activeLeftTab, setActiveLeftTab] = React.useState<string>(
    session.problem ? "problem" : "conversation",
  );
  const [confirmOpen, setConfirmOpen] = React.useState(false);
  const [note, setNote] = React.useState("");

  React.useEffect(() => {
    if (session.problem && session.interview_phase === "coding") {
      setActiveLeftTab("problem");
    }
  }, [session.problem, session.interview_phase]);

  React.useEffect(() => {
    if (!isDragging) {
      return;
    }
    const handlePointerMove = (event: PointerEvent) => {
      const box = containerRef.current?.getBoundingClientRect();
      if (!box || box.width <= 0) {
        return;
      }
      const next = ((event.clientX - box.left) / box.width) * 100;
      setLeftWidthPct(Math.max(MIN_LEFT_PCT, Math.min(MAX_LEFT_PCT, Math.round(next))));
    };
    const handlePointerUp = () => {
      setIsDragging(false);
    };
    window.addEventListener("pointermove", handlePointerMove);
    window.addEventListener("pointerup", handlePointerUp);
    return () => {
      window.removeEventListener("pointermove", handlePointerMove);
      window.removeEventListener("pointerup", handlePointerUp);
    };
  }, [isDragging]);

  const handleDividerKeyDown = (event: React.KeyboardEvent<HTMLButtonElement>) => {
    if (event.key === "ArrowLeft") {
      event.preventDefault();
      setLeftWidthPct((prev) => Math.max(MIN_LEFT_PCT, prev - 4));
    } else if (event.key === "ArrowRight") {
      event.preventDefault();
      setLeftWidthPct((prev) => Math.min(MAX_LEFT_PCT, prev + 4));
    }
  };

  const requestSubmit = React.useCallback(() => {
    if (!canSubmit || !code.trim()) {
      return;
    }
    setConfirmOpen(true);
  }, [canSubmit, code]);

  const handleConfirmedSubmit = async () => {
    const explanation = note.trim();
    setNote("");
    await onSubmitCode(explanation || undefined);
  };

  const leftItems: TabItem[] = [
    {
      id: "problem",
      label: "Problem & Prompt",
      content: (
        <QuestionPanel
          question={session.current_question}
          questionType={session.current_question_type}
          problem={session.problem}
        />
      ),
    },
    {
      id: "conversation",
      label: "Conversation",
      badge:
        messages.length > 0 ? (
          <Badge variant="secondary" className="px-1.5 py-0 text-[10px]">
            {messages.length}
          </Badge>
        ) : null,
      content: (
        <ChatInterface
          messages={messages}
          isStreaming={isStreaming}
          isComplete={session.is_complete}
          error={error}
          onSendMessage={onSendMessage}
        />
      ),
    },
  ];

  return (
    <div
      ref={containerRef}
      className="flex flex-1 flex-col gap-4 lg:flex-row lg:gap-0"
    >
      {/* Left Pane: Problem Statement & Conversation */}
      <section
        aria-label="Prompt and conversation pane"
        style={{ "--left-pane-width": `${leftWidthPct}%` } as React.CSSProperties}
        className="w-full rounded-xl border border-border bg-surface p-3 shadow-sm lg:w-[var(--left-pane-width)]"
      >
        <Tabs
          ariaLabel="Interview context tabs"
          items={leftItems}
          value={activeLeftTab}
          onValueChange={setActiveLeftTab}
        />
      </section>

      {/* Accessible Horizontal Split Divider (Desktop only) */}
      <div className="hidden items-stretch justify-center px-1.5 lg:flex">
        <button
          type="button"
          role="separator"
          aria-orientation="vertical"
          aria-label="Resize workspace panes"
          aria-valuemin={MIN_LEFT_PCT}
          aria-valuemax={MAX_LEFT_PCT}
          aria-valuenow={leftWidthPct}
          onPointerDown={() => setIsDragging(true)}
          onKeyDown={handleDividerKeyDown}
          className="w-2 cursor-col-resize rounded-full bg-border-subtle transition-colors hover:bg-brand focus-visible:bg-brand focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          title="Drag or press Left/Right arrow keys to resize panes"
        />
      </div>

      {/* Right Pane: Code Editor & Execution Console */}
      <section
        aria-label="Code editor and console pane"
        className="flex min-w-0 flex-1 flex-col gap-4"
      >
        <div className="flex flex-col gap-3 rounded-xl border border-border bg-surface p-4 shadow-sm">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="flex flex-wrap items-center gap-2">
              <Code2 className="h-4 w-4 text-brand" aria-hidden="true" />
              <span className="text-sm font-semibold text-ink">Code Editor</span>
              <AttemptCounter
                executionAttempts={session.execution_attempts}
                infraRetries={session.infra_retries}
              />
              {draftSavedAtMs ? (
                <span className="text-[11px] text-muted" aria-live="polite">
                  Draft saved
                </span>
              ) : null}
            </div>

            <div className="flex flex-wrap items-center gap-2">
              <LanguageSelect
                value={language}
                disabled={isSubmittingCode}
                onChange={onLanguageChange}
              />
              <Button
                size="sm"
                variant="default"
                disabled={!canSubmit || !code.trim()}
                onClick={requestSubmit}
                aria-label="Submit code"
              >
                <Send className="h-3.5 w-3.5" aria-hidden="true" />
                {isSubmittingCode ? "Submitting..." : "Submit Code"}
              </Button>
            </div>
          </div>

          {!canSubmit && !session.is_complete ? (
            <p className="rounded-md border border-border-subtle bg-subtle px-3 py-1.5 text-xs text-muted">
              Code submission activates once the interview reaches a coding or follow-up turn.
              You can draft code anytime — drafts autosave locally.
            </p>
          ) : null}

          <LazyMonacoEditor
            value={code}
            language={language}
            readOnly={session.is_complete || isSubmittingCode}
            onChange={onCodeChange}
            onRequestSubmit={requestSubmit}
          />

          <div className="flex flex-wrap items-center justify-between gap-2">
            <input
              type="text"
              aria-label="Optional complexity note with submission"
              value={note}
              onChange={(e) => setNote(e.target.value)}
              disabled={!canSubmit || isSubmittingCode}
              placeholder="Optional note or complexity summary sent with submission..."
              className="min-w-[220px] flex-1 rounded-lg border border-border bg-canvas px-3 py-1.5 text-xs text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
            />
            <span className="text-[11px] text-muted">
              Shortcut: <kbd className="rounded border border-border px-1 py-0.5">Ctrl+Enter</kbd> to submit
            </span>
          </div>
        </div>

        <ConsoleTabs
          result={session.execution_result}
          executionAttempts={session.execution_attempts}
          infraRetries={session.infra_retries}
        />
      </section>

      <SubmitConfirmDialog
        open={confirmOpen}
        onOpenChange={setConfirmOpen}
        executionAttempts={session.execution_attempts}
        language={language}
        isSubmitting={isSubmittingCode}
        onConfirm={handleConfirmedSubmit}
      />
    </div>
  );
}
