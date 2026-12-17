import { clsx, type ClassValue } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs: ClassValue[]): string {
  return twMerge(clsx(inputs));
}

export function formatDuration(totalSeconds: number): string {
  const safe = Math.max(0, Math.floor(totalSeconds));
  const mins = Math.floor(safe / 60);
  const secs = safe % 60;
  return `${String(mins).padStart(2, "0")}:${String(secs).padStart(2, "0")}`;
}

export function formatScorePercent(score: number): number {
  return Math.round(Math.max(0, Math.min(100, score)));
}

export function buildPythonStarter(functionName?: string | null): string {
  const fn = functionName?.trim() || "solution";
  return `def ${fn}(*args):\n    # Write your solution here\n    pass\n`;
}
