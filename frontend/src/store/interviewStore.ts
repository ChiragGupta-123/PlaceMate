"use client";

import React, { createContext, useContext, useMemo, useReducer } from "react";
import { DEFAULT_CODE_TEMPLATES } from "../lib/constants";
import type { InterviewStreamEvent } from "../lib/stream";
import { buildPythonStarter } from "../lib/utils";
import type { ChatMessage, InterviewStateResponse } from "../types/interview";
import type { ReportResponse } from "../types/report";

export interface InterviewStoreState {
  session: InterviewStateResponse | null;
  messages: ChatMessage[];
  report: ReportResponse | null;
  code: string;
  language: string;
  isLoading: boolean;
  isStreaming: boolean;
  isSubmittingCode: boolean;
  error: string | null;
  lastSyncedQuestion: string | null;
  lastProblemId: string | null;
}

export const initialInterviewState: InterviewStoreState = {
  session: null,
  messages: [],
  report: null,
  code: DEFAULT_CODE_TEMPLATES.python,
  language: "python",
  isLoading: false,
  isStreaming: false,
  isSubmittingCode: false,
  error: null,
  lastSyncedQuestion: null,
  lastProblemId: null,
};

export type InterviewAction =
  | { type: "SYNC_STATE"; payload: InterviewStateResponse }
  | { type: "ADD_CANDIDATE_MESSAGE"; payload: { content: string; phase?: string } }
  | { type: "APPLY_STREAM_EVENT"; payload: InterviewStreamEvent }
  | { type: "SET_REPORT"; payload: ReportResponse | null }
  | { type: "SET_CODE"; payload: string }
  | { type: "SET_LANGUAGE"; payload: string }
  | { type: "RESTORE_DRAFT"; payload: { code: string; language: string } }
  | { type: "SET_LOADING"; payload: boolean }
  | { type: "SET_STREAMING"; payload: boolean }
  | { type: "SET_SUBMITTING_CODE"; payload: boolean }
  | { type: "SET_ERROR"; payload: string | null }
  | { type: "RESET" };

function createMessage(
  role: ChatMessage["role"],
  content: string,
  extra?: Pick<ChatMessage, "questionType" | "phase">,
): ChatMessage {
  const id =
    typeof crypto !== "undefined" && typeof crypto.randomUUID === "function"
      ? crypto.randomUUID()
      : `${role}-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;

  return {
    id,
    role,
    content,
    questionType: extra?.questionType ?? null,
    phase: extra?.phase,
    timestamp: new Date().toISOString(),
  };
}

function appendInterviewerQuestionIfNew(
  state: InterviewStoreState,
  question: string | null | undefined,
  questionType: string | null | undefined,
  phase: string | undefined,
): { messages: ChatMessage[]; lastSyncedQuestion: string | null } {
  const normalized = question?.trim();
  if (!normalized || normalized === state.lastSyncedQuestion) {
    return {
      messages: state.messages,
      lastSyncedQuestion: state.lastSyncedQuestion,
    };
  }

  return {
    messages: [
      ...state.messages,
      createMessage("interviewer", normalized, {
        questionType: questionType ?? null,
        phase,
      }),
    ],
    lastSyncedQuestion: normalized,
  };
}

export function interviewReducer(
  state: InterviewStoreState,
  action: InterviewAction,
): InterviewStoreState {
  switch (action.type) {
    case "SYNC_STATE": {
      const nextSession = action.payload;
      const { messages, lastSyncedQuestion } = appendInterviewerQuestionIfNew(
        state,
        nextSession.current_question,
        nextSession.current_question_type,
        nextSession.interview_phase,
      );

      let nextCode = state.code;
      let nextProblemId = state.lastProblemId;
      if (
        nextSession.problem &&
        nextSession.problem.id !== state.lastProblemId &&
        state.language === "python"
      ) {
        nextCode = buildPythonStarter(nextSession.problem.function_name);
        nextProblemId = nextSession.problem.id;
      }

      return {
        ...state,
        session: nextSession,
        messages,
        code: nextCode,
        lastSyncedQuestion,
        lastProblemId: nextProblemId,
        error: null,
      };
    }

    case "ADD_CANDIDATE_MESSAGE": {
      const content = action.payload.content.trim();
      if (!content) {
        return state;
      }
      return {
        ...state,
        messages: [
          ...state.messages,
          createMessage("candidate", content, {
            phase: action.payload.phase ?? state.session?.interview_phase,
          }),
        ],
      };
    }

    case "APPLY_STREAM_EVENT": {
      const event = action.payload;
      switch (event.type) {
        case "state": {
          return interviewReducer(state, { type: "SYNC_STATE", payload: event.data });
        }

        case "question": {
          const base = state.session;
          const updatedSession: InterviewStateResponse | null = base
            ? {
                ...base,
                interview_phase: event.data.interview_phase,
                current_turn: event.data.current_turn,
                total_turns: event.data.total_turns,
                current_question: event.data.current_question,
                current_question_type: event.data.current_question_type,
                current_problem_id: event.data.current_problem_id,
                problem: event.data.problem ?? base.problem,
              }
            : null;
          const { messages, lastSyncedQuestion } = appendInterviewerQuestionIfNew(
            state,
            event.data.current_question,
            event.data.current_question_type,
            event.data.interview_phase,
          );
          let nextCode = state.code;
          let nextProblemId = state.lastProblemId;
          if (
            event.data.problem &&
            event.data.problem.id !== state.lastProblemId &&
            state.language === "python"
          ) {
            nextCode = buildPythonStarter(event.data.problem.function_name);
            nextProblemId = event.data.problem.id;
          }
          return {
            ...state,
            session: updatedSession,
            messages,
            code: nextCode,
            lastSyncedQuestion,
            lastProblemId: nextProblemId,
          };
        }

        case "execution": {
          if (!state.session) {
            return state;
          }
          return {
            ...state,
            session: {
              ...state.session,
              execution_result: event.data.execution_result,
              execution_attempts: event.data.execution_attempts,
              infra_retries: event.data.infra_retries,
            },
          };
        }

        case "follow_up": {
          const updatedSession: InterviewStateResponse | null = state.session
            ? {
                ...state.session,
                interview_phase: "follow_up",
                current_question: event.data.current_question,
                current_question_type: event.data.current_question_type,
              }
            : null;
          const { messages, lastSyncedQuestion } = appendInterviewerQuestionIfNew(
            state,
            event.data.current_question,
            event.data.current_question_type,
            "follow_up",
          );
          return {
            ...state,
            session: updatedSession,
            messages,
            lastSyncedQuestion,
          };
        }

        case "report_ready": {
          if (!state.session) {
            return state;
          }
          return {
            ...state,
            session: {
              ...state.session,
              interview_phase: event.data.interview_phase,
              is_complete: event.data.is_complete,
            },
          };
        }

        case "done": {
          return {
            ...state,
            isStreaming: false,
            isSubmittingCode: false,
            session: state.session
              ? { ...state.session, is_complete: event.data.is_complete }
              : null,
          };
        }

        case "error": {
          return {
            ...state,
            isStreaming: false,
            isSubmittingCode: false,
            error: event.data.detail,
          };
        }
      }
    }

    case "SET_REPORT":
      return { ...state, report: action.payload };

    case "SET_CODE":
      return { ...state, code: action.payload };

    case "SET_LANGUAGE": {
      const nextLanguage = action.payload;
      const prevDefault =
        state.language === "python" && state.session?.problem
          ? buildPythonStarter(state.session.problem.function_name)
          : DEFAULT_CODE_TEMPLATES[state.language];
      const nextDefault =
        nextLanguage === "python" && state.session?.problem
          ? buildPythonStarter(state.session.problem.function_name)
          : (DEFAULT_CODE_TEMPLATES[nextLanguage] ?? state.code);
      const shouldSwapTemplate =
        !state.code.trim() ||
        state.code === prevDefault ||
        state.code === DEFAULT_CODE_TEMPLATES[state.language];
      return {
        ...state,
        language: nextLanguage,
        code: shouldSwapTemplate ? nextDefault : state.code,
      };
    }

    case "RESTORE_DRAFT":
      return {
        ...state,
        code: action.payload.code,
        language: action.payload.language,
      };

    case "SET_LOADING":
      return { ...state, isLoading: action.payload };

    case "SET_STREAMING":
      return { ...state, isStreaming: action.payload };

    case "SET_SUBMITTING_CODE":
      return { ...state, isSubmittingCode: action.payload };

    case "SET_ERROR":
      return { ...state, error: action.payload };

    case "RESET":
      return initialInterviewState;
  }
}

interface InterviewContextValue {
  state: InterviewStoreState;
  dispatch: React.Dispatch<InterviewAction>;
}

const InterviewContext = createContext<InterviewContextValue | null>(null);

export function InterviewProvider({
  children,
}: {
  children: React.ReactNode;
}): React.ReactElement {
  const [state, dispatch] = useReducer(interviewReducer, initialInterviewState);
  const value = useMemo(() => ({ state, dispatch }), [state]);

  return React.createElement(InterviewContext.Provider, { value }, children);
}

export function useInterviewStore(): InterviewContextValue {
  const ctx = useContext(InterviewContext);
  if (!ctx) {
    throw new Error("useInterviewStore must be used inside InterviewProvider");
  }
  return ctx;
}
