"use client";

import { useCallback, useEffect, useRef, useState } from "react";
import { useInterviewStream } from "@/hooks/useInterviewStream";
import { readCodeDraft, writeCodeDraft } from "@/lib/storage/safeStorage";
import { useInterviewStore } from "@/store/interviewStore";
import type { ExecutionPublicSummary } from "@/types/code";

export interface UseCodeRunnerResult {
  code: string;
  language: string;
  isSubmittingCode: boolean;
  executionResult: ExecutionPublicSummary | null;
  executionAttempts: number;
  infraRetries: number;
  canSubmit: boolean;
  draftSavedAtMs: number | null;
  setCode: (code: string) => void;
  setLanguage: (language: string) => void;
  runCode: (sessionId: string, answer?: string) => Promise<void>;
}

export function useCodeRunner(): UseCodeRunnerResult {
  const { state, dispatch } = useInterviewStore();
  const { runCodeStream } = useInterviewStream();
  const [draftSavedAtMs, setDraftSavedAtMs] = useState<number | null>(null);
  const restoredSessionRef = useRef<string | null>(null);

  const sessionId = state.session?.session_id ?? null;

  useEffect(() => {
    if (!sessionId || restoredSessionRef.current === sessionId) {
      return;
    }
    restoredSessionRef.current = sessionId;
    const saved = readCodeDraft(sessionId);
    if (saved && saved.code.trim()) {
      dispatch({
        type: "RESTORE_DRAFT",
        payload: { code: saved.code, language: saved.language },
      });
      setDraftSavedAtMs(saved.updatedAtMs);
    }
  }, [sessionId, dispatch]);

  const setCode = useCallback(
    (code: string) => {
      dispatch({ type: "SET_CODE", payload: code });
    },
    [dispatch],
  );

  const setLanguage = useCallback(
    (language: string) => {
      dispatch({ type: "SET_LANGUAGE", payload: language });
    },
    [dispatch],
  );

  useEffect(() => {
    if (!sessionId || restoredSessionRef.current !== sessionId) {
      return;
    }
    const nowMs = Date.now();
    if (
      writeCodeDraft({
        sessionId,
        language: state.language,
        code: state.code,
        updatedAtMs: nowMs,
      })
    ) {
      setDraftSavedAtMs(nowMs);
    }
  }, [sessionId, state.code, state.language]);

  const runCode = useCallback(
    async (sid: string, answer?: string): Promise<void> => {
      await runCodeStream(sid, {
        code: state.code,
        language: state.language,
        answer: answer?.trim() || undefined,
      });
    },
    [runCodeStream, state.code, state.language],
  );

  const session = state.session;
  const acceptsCode = Boolean(
    session &&
      (session.interview_phase === "coding" ||
        session.current_question_type === "coding" ||
        session.current_question_type === "follow_up"),
  );
  const canSubmit = Boolean(
    acceptsCode &&
      session &&
      !session.is_complete &&
      !state.isSubmittingCode &&
      !state.isStreaming,
  );

  return {
    code: state.code,
    language: state.language,
    isSubmittingCode: state.isSubmittingCode,
    executionResult: session?.execution_result ?? null,
    executionAttempts: session?.execution_attempts ?? 0,
    infraRetries: session?.infra_retries ?? 0,
    canSubmit,
    draftSavedAtMs,
    setCode,
    setLanguage,
    runCode,
  };
}
