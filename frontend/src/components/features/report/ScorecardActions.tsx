"use client";

import * as React from "react";
import { Download, Printer } from "lucide-react";
import { Button } from "@/components/ui/button";
import { VERDICT_LABELS } from "@/lib/constants";
import { sanitizePlainText } from "@/lib/sanitize";
import type { ReportResponse } from "@/lib/types/report";

export function buildMarkdownReport(report: ReportResponse): string {
  const verdict = VERDICT_LABELS[report.verdict] ?? report.verdict;
  const lines: string[] = [
    `# PlaceMate Interview Scorecard`,
    ``,
    `- **Company:** ${sanitizePlainText(report.company)}`,
    `- **Role:** ${sanitizePlainText(report.role)}`,
    `- **Session ID:** ${sanitizePlainText(report.session_id)}`,
    `- **Overall Score:** ${Math.round(report.total_score)}/100`,
    `- **Verdict:** ${sanitizePlainText(verdict)}`,
  ];

  if (report.code_not_scored) {
    lines.push(
      `- **Note:** Not scored (technical problem) — sandbox unavailable; no penalty applied.`,
    );
  }

  lines.push(``, `## Category Scores`);
  for (const [key, score] of Object.entries(report.rubric_scores)) {
    const label = key
      .split("_")
      .filter(Boolean)
      .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
      .join(" ");
    lines.push(`- **${sanitizePlainText(label)}:** ${Math.round(score)}/100`);
  }

  lines.push(``, `## Key Strengths`);
  for (const item of report.strengths) {
    lines.push(`- ${sanitizePlainText(item)}`);
  }

  lines.push(``, `## Areas for Improvement`);
  for (const item of report.weaknesses) {
    lines.push(`- ${sanitizePlainText(item)}`);
  }

  lines.push(``, `## Final Feedback`, ``, sanitizePlainText(report.final_feedback));
  return lines.join("\n");
}

export function ScorecardActions({
  report,
}: {
  report: ReportResponse;
}): React.ReactElement {
  const handleDownload = () => {
    if (typeof URL.createObjectURL !== "function") {
      return;
    }
    const markdown = buildMarkdownReport(report);
    const blob = new Blob([markdown], { type: "text/markdown;charset=utf-8" });
    const url = URL.createObjectURL(blob);
    try {
      const link = document.createElement("a");
      link.href = url;
      link.download = `placemate-scorecard-${report.session_id}.md`;
      document.body.appendChild(link);
      link.click();
      document.body.removeChild(link);
    } finally {
      if (typeof URL.revokeObjectURL === "function") {
        URL.revokeObjectURL(url);
      }
    }
  };

  const handlePrint = () => {
    window.print();
  };

  return (
    <div className="no-print flex flex-wrap items-center gap-2">
      <Button variant="outline" size="sm" onClick={handleDownload}>
        <Download className="h-3.5 w-3.5" aria-hidden="true" />
        Download Report
      </Button>
      <Button variant="outline" size="sm" onClick={handlePrint}>
        <Printer className="h-3.5 w-3.5" aria-hidden="true" />
        Print Scorecard
      </Button>
    </div>
  );
}
