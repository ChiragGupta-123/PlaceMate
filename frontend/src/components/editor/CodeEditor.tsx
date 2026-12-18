"use client";

import * as React from "react";
import { Code } from "lucide-react";
import { LanguageSelect } from "@/components/editor/LanguageSelect";
import { RunButton } from "@/components/editor/RunButton";
import { TerminalOutput } from "@/components/editor/TerminalOutput";
import type { ExecutionPublicSummary } from "@/types/code";

export interface CodeEditorProps {
  code: string;
  language: string;
  canRun: boolean;
  isRunning: boolean;
  executionResult: ExecutionPublicSummary | null;
  executionAttempts: number;
  infraRetries: number;
  onCodeChange: (code: string) => void;
  onLanguageChange: (language: string) => void;
  onRunCode: (note?: string) => Promise<void> | void;
}

export function CodeEditor({
  code,
  language,
  canRun,
  isRunning,
  executionResult,
  executionAttempts,
  infraRetries,
  onCodeChange,
  onLanguageChange,
  onRunCode,
}: CodeEditorProps): React.ReactElement {
  const [note, setNote] = React.useState("");

  const handleTabIndent = (event: React.KeyboardEvent<HTMLTextAreaElement>) => {
    if (event.key !== "Tab") {
      return;
    }
    event.preventDefault();
    const target = event.currentTarget;
    const start = target.selectionStart;
    const end = target.selectionEnd;
    const indent = "    ";
    const nextValue = `${code.slice(0, start)}${indent}${code.slice(end)}`;
    onCodeChange(nextValue);

    window.requestAnimationFrame(() => {
      target.selectionStart = target.selectionEnd = start + indent.length;
    });
  };

  const handleRun = async () => {
    if (!canRun || !code.trim()) {
      return;
    }
    const explanation = note.trim();
    setNote("");
    await onRunCode(explanation || undefined);
  };

  return (
    <div className="flex h-full flex-col gap-3 rounded-xl border border-border bg-surface p-4 shadow-sm">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 text-sm font-semibold text-ink">
          <Code className="h-4 w-4 text-brand" aria-hidden="true" />
          <span>Solution Workspace</span>
        </div>

        <div className="flex items-center gap-2">
          <LanguageSelect
            value={language}
            disabled={isRunning}
            onChange={onLanguageChange}
          />
          <RunButton
            disabled={!canRun || !code.trim()}
            isRunning={isRunning}
            onClick={() => {
              void handleRun();
            }}
          />
        </div>
      </div>

      <textarea
        aria-label="Code editor"
        spellCheck={false}
        value={code}
        onChange={(e) => onCodeChange(e.target.value)}
        onKeyDown={handleTabIndent}
        placeholder="Write your solution here..."
        className="min-h-[280px] flex-1 resize-y rounded-lg border border-border bg-canvas p-3.5 font-mono text-sm leading-6 text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring"
      />

      <input
        type="text"
        aria-label="Optional note or complexity summary"
        value={note}
        onChange={(e) => setNote(e.target.value)}
        placeholder="Optional note or complexity summary sent with submission..."
        disabled={!canRun || isRunning}
        className="rounded-lg border border-border bg-canvas px-3 py-2 text-xs text-ink placeholder:text-muted focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring disabled:opacity-60"
      />

      <TerminalOutput
        result={executionResult}
        executionAttempts={executionAttempts}
        infraRetries={infraRetries}
      />
    </div>
  );
}
