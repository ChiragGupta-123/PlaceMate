"use client";

import { useCallback, useEffect, useState } from "react";
import { resolveSystemTheme, useUiStore } from "@/store/uiStore";
import type { ResolvedTheme, ThemePreference } from "@/lib/types";

const THEME_CYCLE: readonly ThemePreference[] = ["light", "dark", "system"];

export interface UseThemeResult {
  mounted: boolean;
  theme: ThemePreference;
  resolvedTheme: ResolvedTheme;
  setTheme: (theme: ThemePreference) => void;
  cycleTheme: () => void;
}

export function useTheme(): UseThemeResult {
  const [mounted, setMounted] = useState(false);
  const theme = useUiStore((s) => s.theme);
  const resolvedTheme = useUiStore((s) => s.resolvedTheme);
  const hydrateTheme = useUiStore((s) => s.hydrateTheme);
  const setTheme = useUiStore((s) => s.setTheme);
  const setResolvedTheme = useUiStore((s) => s.setResolvedTheme);

  useEffect(() => {
    hydrateTheme();
    setMounted(true);
  }, [hydrateTheme]);

  useEffect(() => {
    if (theme !== "system" || typeof window === "undefined" || !window.matchMedia) {
      return;
    }
    const mq = window.matchMedia("(prefers-color-scheme: dark)");
    const handleChange = () => {
      setResolvedTheme(resolveSystemTheme());
    };
    mq.addEventListener("change", handleChange);
    return () => {
      mq.removeEventListener("change", handleChange);
    };
  }, [theme, setResolvedTheme]);

  const cycleTheme = useCallback(() => {
    const idx = THEME_CYCLE.indexOf(theme);
    const next = THEME_CYCLE[(idx + 1) % THEME_CYCLE.length];
    setTheme(next);
  }, [theme, setTheme]);

  return {
    mounted,
    theme,
    resolvedTheme,
    setTheme,
    cycleTheme,
  };
}
