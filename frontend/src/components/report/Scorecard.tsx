import * as React from "react";
import { Award, Info } from "lucide-react";
import { SkillBreakdown } from "@/components/report/SkillBreakdown";
import { Strengths } from "@/components/report/Strengths";
import { Weaknesses } from "@/components/report/Weaknesses";
import { ScorecardActions } from "@/components/features/report/ScorecardActions";
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { VERDICT_LABELS } from "@/lib/constants";
import { sanitizePlainText } from "@/lib/sanitize";
import { formatScorePercent } from "@/lib/utils";
import type { ReportResponse, Verdict } from "@/types/report";

export interface ScorecardProps {
  report: ReportResponse;
}

function getVerdictVariant(verdict: Verdict): BadgeVariant {
  switch (verdict) {
    case "strong_hire":
    case "hire":
      return "success";
    case "lean_no_hire":
      return "warning";
    case "no_hire":
      return "destructive";
  }
}

export function Scorecard({ report }: ScorecardProps): React.ReactElement {
  const verdictLabel = VERDICT_LABELS[report.verdict] ?? report.verdict;
  const totalPct = formatScorePercent(report.total_score);

  return (
    <div className="space-y-6">
      <Card>
        <CardHeader>
          <div className="flex flex-wrap items-start justify-between gap-4">
            <div className="space-y-1">
              <div className="flex items-center gap-2 text-brand">
                <Award className="h-5 w-5" aria-hidden="true" />
                <span className="text-xs font-semibold uppercase tracking-wider">
                  Assessment Scorecard
                </span>
              </div>
              <CardTitle className="text-xl text-ink">
                {sanitizePlainText(report.company)} — {sanitizePlainText(report.role)}
              </CardTitle>
              <CardDescription>
                Session ID: <code className="text-ink">{report.session_id}</code>
                {report.created_at
                  ? ` · Completed ${new Date(report.created_at).toLocaleString()}`
                  : ""}
              </CardDescription>
            </div>

            <div className="flex flex-wrap items-center gap-4">
              <div className="text-right">
                <p className="text-xs uppercase tracking-wider text-muted">
                  Overall Score
                </p>
                <p className="text-3xl font-bold tabular-nums text-ink">
                  {totalPct}
                  <span className="text-sm font-normal text-muted">/100</span>
                </p>
              </div>
              <Badge
                variant={getVerdictVariant(report.verdict)}
                className="px-3.5 py-1 text-sm"
              >
                {verdictLabel}
              </Badge>
            </div>
          </div>

          <div className="pt-2">
            <ScorecardActions report={report} />
          </div>
        </CardHeader>

        <CardContent className="space-y-4">
          {report.code_not_scored ? (
            <Alert variant="warning">
              <div className="flex items-start gap-2.5">
                <Info className="mt-0.5 h-4 w-4 shrink-0" aria-hidden="true" />
                <div>
                  <AlertTitle>Not scored (technical problem)</AlertTitle>
                  <AlertDescription>
                    Code execution was unavailable due to sandbox infrastructure issues;
                    your scorecard reflects non-code evaluation without any penalty.
                  </AlertDescription>
                </div>
              </div>
            </Alert>
          ) : null}

          <div className="rounded-lg border border-border bg-canvas p-4">
            <p className="mb-1.5 text-xs font-semibold uppercase tracking-wider text-muted">
              Final Feedback
            </p>
            <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">
              {sanitizePlainText(report.final_feedback)}
            </p>
          </div>
        </CardContent>
      </Card>

      <SkillBreakdown rubricScores={report.rubric_scores} />

      <div className="grid gap-6 md:grid-cols-2">
        <Strengths items={report.strengths.map(sanitizePlainText)} />
        <Weaknesses items={report.weaknesses.map(sanitizePlainText)} />
      </div>
    </div>
  );
}
