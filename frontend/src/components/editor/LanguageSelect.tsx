"use client";

import * as React from "react";
import { SUPPORTED_LANGUAGES } from "@/lib/constants";

export interface LanguageSelectProps {
  value: string;
  disabled?: boolean;
  onChange: (language: string) => void;
}

export function LanguageSelect({
  value,
  disabled = false,
  onChange,
}: LanguageSelectProps): React.ReactElement {
  return (
    <label className="inline-flex items-center gap-2 text-xs text-muted">
      <span className="sr-only">Language</span>
      <select
        aria-label="Programming language"
        value={value}
        disabled={disabled}
        onChange={(e) => onChange(e.target.value)}
        className="rounded-lg border border-border bg-canvas px-3 py-1.5 text-xs font-medium text-ink focus:border-brand focus:outline-none focus:ring-2 focus:ring-ring disabled:cursor-not-allowed disabled:opacity-60"
      >
        {SUPPORTED_LANGUAGES.map((lang) => (
          <option key={lang.value} value={lang.value}>
            {lang.label}
          </option>
        ))}
      </select>
    </label>
  );
}
