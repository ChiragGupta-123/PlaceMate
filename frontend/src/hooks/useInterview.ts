"use client";

import { useCallback } from "react";
import { ApiError, createInterview, getInterview, getReport } from "@/lib/api";
import {
  ensureSessionTimer,
  freezeSessionTimer,
  readSessionHistory,
  upsertSessionHistory,
} from "@/lib/storage/safeStorage";
import { useInterviewStream } from "@/hooks/useInterviewStream";
import { useInterviewStore, type InterviewStoreState } from "@/store/interviewStore";
import type { CreateInterviewRequest, InterviewStateResponse } from "@/types/interview";
import type { ReportResponse } from "@/types/report";

function extractError(err: unknown): string {
  if (err instanceof ApiError) {
    return err.detail;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return "Request failed";
}

function recordSessionSummary(
  session: InterviewStateResponse,
  report?: ReportResponse,
): void {
  const existing = readSessionHistory().find(
    (item) => item.sessionId === session.session_id,
  );
  const nowIso = new Date().toISOString();
  upsertSessionHistory({
    sessionId: session.session_id,
    candidateName: session.candidate_name,
    targetCompany: session.target_company,
    targetRole: session.target_role,
    mode: session.interview_mode,
    difficulty: session.difficulty,
    createdAt: existing?.createdAt ?? nowIso,
    updatedAt: nowIso,
    isComplete: session.is_complete,
    totalScore: report?.total_score ?? existing?.totalScore,
    verdict: report?.verdict ?? existing?.verdict,
  });
}

export interface UseInterviewResult {
  state: InterviewStoreState;
  startInterview: (payload: CreateInterviewRequest) => Promise<InterviewStateResponse>;
  loadSession: (sessionId: string) => Promise<InterviewStateResponse | null>;
  sendAnswer: (sessionId: string, answer: string) => Promise<void>;
  loadReport: (sessionId: string) => Promise<ReportResponse | null>;
  clearError: () => void;
  resetSession: () => void;
}

export function useInterview(): UseInterviewResult {
  const { state, dispatch } = useInterviewStore();
  const { runRespondStream } = useInterviewStream();

  const startInterview = useCallback(
    async (payload: CreateInterviewRequest): Promise<InterviewStateResponse> => {
      dispatch({ type: "RESET" });
      dispatch({ type: "SET_LOADING", payload: true });
      dispatch({ type: "SET_ERROR", payload: null });

      try {
        const created = await createInterview(payload);
        ensureSessionTimer(created.session_id, created.interview_mode);
        recordSessionSummary(created);
        dispatch({ type: "SYNC_STATE", payload: created });
        return created;
      } catch (err) {
        const message = extractError(err);
        dispatch({ type: "SET_ERROR", payload: message });
        throw err;
      } finally {
        dispatch({ type: "SET_LOADING", payload: false });
      }
    },
    [dispatch],
  );

  const loadSession = useCallback(
    async (sessionId: string): Promise<InterviewStateResponse | null> => {
      dispatch({ type: "SET_LOADING", payload: true });
      dispatch({ type: "SET_ERROR", payload: null });

      try {
        const loaded = await getInterview(sessionId);
        ensureSessionTimer(loaded.session_id, loaded.interview_mode);
        if (loaded.is_complete) {
          freezeSessionTimer(loaded.session_id);
        }
        recordSessionSummary(loaded);
        dispatch({ type: "SYNC_STATE", payload: loaded });
        return loaded;
      } catch (err) {
        dispatch({ type: "SET_ERROR", payload: extractError(err) });
        return null;
      } finally {
        dispatch({ type: "SET_LOADING", payload: false });
      }
    },
    [dispatch],
  );

  const sendAnswer = useCallback(
    async (sessionId: string, answer: string): Promise<void> => {
      const trimmed = answer.trim();
      if (!trimmed) {
        return;
      }
      await runRespondStream(sessionId, { answer: trimmed });
    },
    [runRespondStream],
  );

  const loadReport = useCallback(
    async (sessionId: string): Promise<ReportResponse | null> => {
      dispatch({ type: "SET_LOADING", payload: true });
      dispatch({ type: "SET_ERROR", payload: null });

      try {
        const report = await getReport(sessionId);
        freezeSessionTimer(sessionId);
        const existing = readSessionHistory().find(
          (item) => item.sessionId === sessionId,
        );
        const nowIso = new Date().toISOString();
        upsertSessionHistory({
          sessionId,
          candidateName: state.session?.candidate_name ?? existing?.candidateName ?? "Candidate",
          targetCompany: report.company,
          targetRole: report.role,
          mode: state.session?.interview_mode ?? existing?.mode ?? "standard",
          difficulty: state.session?.difficulty ?? existing?.difficulty ?? "medium",
          createdAt: report.created_at ?? existing?.createdAt ?? nowIso,
          updatedAt: nowIso,
          isComplete: true,
          totalScore: report.total_score,
          verdict: report.verdict,
        });
        dispatch({ type: "SET_REPORT", payload: report });
        return report;
      } catch (err) {
        dispatch({ type: "SET_ERROR", payload: extractError(err) });
        return null;
      } finally {
        dispatch({ type: "SET_LOADING", payload: false });
      }
    },
    [dispatch, state.session],
  );

  const clearError = useCallback(() => {
    dispatch({ type: "SET_ERROR", payload: null });
  }, [dispatch]);

  const resetSession = useCallback(() => {
    dispatch({ type: "RESET" });
  }, [dispatch]);

  return {
    state,
    startInterview,
    loadSession,
    sendAnswer,
    loadReport,
    clearError,
    resetSession,
  };
}
