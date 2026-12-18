import * as React from "react";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { StoredSessionSummary } from "@/lib/types/storage";

export interface ScorePoint {
  sessionId: string;
  label: string;
  score: number;
}

export function ScoreTrendChart({
  sessions,
}: {
  sessions: StoredSessionSummary[];
}): React.ReactElement {
  const points: ScorePoint[] = sessions
    .filter((s) => typeof s.totalScore === "number")
    .slice(0, 10)
    .reverse()
    .map((s, idx) => ({
      sessionId: s.sessionId,
      label: s.targetCompany || `Run ${idx + 1}`,
      score: Math.max(0, Math.min(100, Math.round(s.totalScore ?? 0))),
    }));

  if (points.length === 0) {
    return (
      <Card>
        <CardHeader>
          <CardTitle>Scores Over Time</CardTitle>
          <CardDescription>
            Complete an interview to track your score trajectory across runs.
          </CardDescription>
        </CardHeader>
      </Card>
    );
  }

  const width = 560;
  const height = 160;
  const padX = 28;
  const padY = 20;
  const plotW = width - padX * 2;
  const plotH = height - padY * 2;

  const coords = points.map((pt, idx) => {
    const x =
      points.length === 1
        ? padX + plotW / 2
        : padX + (idx / (points.length - 1)) * plotW;
    const y = padY + plotH - (pt.score / 100) * plotH;
    return { ...pt, x, y };
  });

  const polylinePoints = coords.map((c) => `${c.x},${c.y}`).join(" ");

  return (
    <Card>
      <CardHeader className="pb-2">
        <CardTitle>Scores Over Time</CardTitle>
        <CardDescription>
          Recent completed scorecards ordered chronologically (up to 10 sessions).
        </CardDescription>
      </CardHeader>
      <CardContent className="space-y-3">
        <svg
          viewBox={`0 0 ${width} ${height}`}
          role="img"
          aria-label={`Score progression chart across ${points.length} completed interviews`}
          className="h-44 w-full overflow-visible"
        >
          {[0, 50, 100].map((tick) => {
            const y = padY + plotH - (tick / 100) * plotH;
            return (
              <g key={tick}>
                <line
                  x1={padX}
                  x2={width - padX}
                  y1={y}
                  y2={y}
                  stroke="currentColor"
                  className="text-border-subtle"
                  strokeDasharray="4 4"
                />
                <text
                  x={4}
                  y={y + 4}
                  className="fill-muted text-[10px] tabular-nums"
                >
                  {tick}
                </text>
              </g>
            );
          })}

          {coords.length > 1 ? (
            <polyline
              fill="none"
              stroke="currentColor"
              strokeWidth="2.5"
              className="text-brand"
              points={polylinePoints}
            />
          ) : null}

          {coords.map((pt) => (
            <g key={pt.sessionId}>
              <circle
                cx={pt.x}
                cy={pt.y}
                r="5"
                className="fill-brand stroke-surface"
                strokeWidth="2"
              />
              <text
                x={pt.x}
                y={Math.max(12, pt.y - 10)}
                textAnchor="middle"
                className="fill-ink text-[11px] font-semibold tabular-nums"
              >
                {pt.score}
              </text>
            </g>
          ))}
        </svg>

        <div className="flex flex-wrap gap-2 text-xs text-muted">
          {coords.map((pt) => (
            <span
              key={pt.sessionId}
              className="rounded-md border border-border-subtle bg-canvas px-2 py-0.5 tabular-nums"
            >
              {pt.label}: <strong className="text-ink">{pt.score}/100</strong>
            </span>
          ))}
        </div>
      </CardContent>
    </Card>
  );
}
