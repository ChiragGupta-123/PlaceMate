"use client";

import { useCallback, useEffect, useState } from "react";
import { formatDuration } from "@/lib/utils";

export interface UseInterviewTimerResult {
  elapsedSeconds: number;
  formattedTime: string;
  reset: () => void;
}

export function useInterviewTimer(active: boolean): UseInterviewTimerResult {
  const [elapsedSeconds, setElapsedSeconds] = useState(0);

  useEffect(() => {
    if (!active) {
      return;
    }

    const timer = window.setInterval(() => {
      setElapsedSeconds((prev) => prev + 1);
    }, 1000);

    return () => {
      window.clearInterval(timer);
    };
  }, [active]);

  const reset = useCallback(() => {
    setElapsedSeconds(0);
  }, []);

  return {
    elapsedSeconds,
    formattedTime: formatDuration(elapsedSeconds),
    reset,
  };
}
