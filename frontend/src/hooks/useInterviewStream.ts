"use client";

import { useCallback, useEffect, useRef } from "react";
import { ApiError } from "@/lib/api";
import { streamCode, streamRespond } from "@/lib/stream";
import { useInterviewStore } from "@/store/interviewStore";
import type { SubmitCodeRequest } from "@/types/code";
import type { RespondRequest } from "@/types/interview";

function getErrorMessage(err: unknown): string {
  if (err instanceof ApiError) {
    return err.detail;
  }
  if (err instanceof Error) {
    return err.message;
  }
  return "Unexpected streaming error";
}

function isAbortError(err: unknown): boolean {
  return (
    (err instanceof DOMException && err.name === "AbortError") ||
    (err instanceof Error && err.name === "AbortError")
  );
}

export interface UseInterviewStreamResult {
  runRespondStream: (sessionId: string, payload: RespondRequest) => Promise<void>;
  runCodeStream: (sessionId: string, payload: SubmitCodeRequest) => Promise<void>;
  cancelStream: () => void;
}

export function useInterviewStream(): UseInterviewStreamResult {
  const { dispatch } = useInterviewStore();
  const controllerRef = useRef<AbortController | null>(null);

  const cancelStream = useCallback(() => {
    if (controllerRef.current) {
      controllerRef.current.abort();
      controllerRef.current = null;
    }
  }, []);

  useEffect(() => {
    return () => {
      cancelStream();
    };
  }, [cancelStream]);

  const runRespondStream = useCallback(
    async (sessionId: string, payload: RespondRequest) => {
      cancelStream();
      const controller = new AbortController();
      controllerRef.current = controller;

      dispatch({ type: "SET_ERROR", payload: null });
      dispatch({ type: "SET_STREAMING", payload: true });
      dispatch({
        type: "ADD_CANDIDATE_MESSAGE",
        payload: { content: payload.answer },
      });

      try {
        await streamRespond(
          sessionId,
          payload,
          {
            onEvent: (event) => {
              dispatch({ type: "APPLY_STREAM_EVENT", payload: event });
            },
          },
          { signal: controller.signal },
        );
      } catch (err) {
        if (!isAbortError(err)) {
          dispatch({ type: "SET_ERROR", payload: getErrorMessage(err) });
        }
      } finally {
        if (controllerRef.current === controller) {
          controllerRef.current = null;
        }
        dispatch({ type: "SET_STREAMING", payload: false });
      }
    },
    [cancelStream, dispatch],
  );

  const runCodeStream = useCallback(
    async (sessionId: string, payload: SubmitCodeRequest) => {
      cancelStream();
      const controller = new AbortController();
      controllerRef.current = controller;

      dispatch({ type: "SET_ERROR", payload: null });
      dispatch({ type: "SET_STREAMING", payload: true });
      dispatch({ type: "SET_SUBMITTING_CODE", payload: true });

      if (payload.answer?.trim()) {
        dispatch({
          type: "ADD_CANDIDATE_MESSAGE",
          payload: { content: payload.answer },
        });
      }

      try {
        await streamCode(
          sessionId,
          payload,
          {
            onEvent: (event) => {
              dispatch({ type: "APPLY_STREAM_EVENT", payload: event });
            },
          },
          { signal: controller.signal },
        );
      } catch (err) {
        if (!isAbortError(err)) {
          dispatch({ type: "SET_ERROR", payload: getErrorMessage(err) });
        }
      } finally {
        if (controllerRef.current === controller) {
          controllerRef.current = null;
        }
        dispatch({ type: "SET_STREAMING", payload: false });
        dispatch({ type: "SET_SUBMITTING_CODE", payload: false });
      }
    },
    [cancelStream, dispatch],
  );

  return {
    runRespondStream,
    runCodeStream,
    cancelStream,
  };
}
