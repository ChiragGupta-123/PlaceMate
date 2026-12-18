"use client";

import { useEffect, useState } from "react";
import {
  ensureSessionTimer,
  freezeSessionTimer,
  getDurationForMode,
  getRemainingTimerSeconds,
} from "@/lib/storage/safeStorage";
import { formatDuration } from "@/lib/utils";

export interface UseCountdownTimerResult {
  remainingSeconds: number;
  durationSeconds: number;
  formattedTime: string;
  isLow: boolean;
  isExpired: boolean;
}

/**
 * Advisory client-side countdown timer keyed by sessionId in localStorage.
 * Survives page reloads by anchoring against the stored `startedAtMs`.
 */
export function useCountdownTimer(
  sessionId: string,
  mode: string,
  isComplete: boolean,
): UseCountdownTimerResult {
  const durationSeconds = getDurationForMode(mode);
  const [remainingSeconds, setRemainingSeconds] = useState<number>(durationSeconds);

  useEffect(() => {
    if (!sessionId) {
      return;
    }

    const syncRemaining = () => {
      const record = ensureSessionTimer(sessionId, mode);
      const effective = isComplete
        ? (freezeSessionTimer(sessionId) ?? record)
        : record;
      setRemainingSeconds(getRemainingTimerSeconds(effective));
    };

    syncRemaining();
    if (isComplete) {
      return;
    }

    const timer = window.setInterval(syncRemaining, 1000);
    return () => {
      window.clearInterval(timer);
    };
  }, [sessionId, mode, isComplete]);

  return {
    remainingSeconds,
    durationSeconds,
    formattedTime: formatDuration(remainingSeconds),
    isLow: !isComplete && remainingSeconds > 0 && remainingSeconds <= 300,
    isExpired: !isComplete && remainingSeconds <= 0,
  };
}
