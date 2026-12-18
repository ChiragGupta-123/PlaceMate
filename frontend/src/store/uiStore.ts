"use client";

import { create } from "zustand";
import {
  readThemePreference,
  writeThemePreference,
} from "@/lib/storage/safeStorage";
import type { ResolvedTheme, ThemePreference } from "@/lib/types";

export interface UiStoreState {
  theme: ThemePreference;
  resolvedTheme: ResolvedTheme;
  hydrateTheme: () => void;
  setTheme: (theme: ThemePreference) => void;
  setResolvedTheme: (resolved: ResolvedTheme) => void;
}

export function resolveSystemTheme(): ResolvedTheme {
  if (typeof window === "undefined" || typeof window.matchMedia !== "function") {
    return "light";
  }
  return window.matchMedia("(prefers-color-scheme: dark)").matches
    ? "dark"
    : "light";
}

export function applyThemeToDocument(resolved: ResolvedTheme): void {
  if (typeof document === "undefined") {
    return;
  }
  const root = document.documentElement;
  root.classList.toggle("dark", resolved === "dark");
  root.style.colorScheme = resolved;
}

export const useUiStore = create<UiStoreState>((set) => ({
  theme: "system",
  resolvedTheme: "light",

  hydrateTheme: () => {
    const pref = readThemePreference();
    const resolved = pref === "system" ? resolveSystemTheme() : pref;
    applyThemeToDocument(resolved);
    set({ theme: pref, resolvedTheme: resolved });
  },

  setTheme: (theme) => {
    writeThemePreference(theme);
    const resolved = theme === "system" ? resolveSystemTheme() : theme;
    applyThemeToDocument(resolved);
    set({ theme, resolvedTheme: resolved });
  },

  setResolvedTheme: (resolved) => {
    applyThemeToDocument(resolved);
    set({ resolvedTheme: resolved });
  },
}));
