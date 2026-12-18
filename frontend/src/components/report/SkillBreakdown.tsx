import * as React from "react";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Progress } from "@/components/ui/progress";
import { formatScorePercent } from "@/lib/utils";

export interface SkillBreakdownProps {
  rubricScores: Record<string, number>;
}

function formatCriterionLabel(key: string): string {
  return key
    .split("_")
    .filter(Boolean)
    .map((part) => part.charAt(0).toUpperCase() + part.slice(1))
    .join(" ");
}

export const SkillBreakdown = React.memo(function SkillBreakdown({
  rubricScores,
}: SkillBreakdownProps): React.ReactElement {
  const entries = React.useMemo(
    () => Object.entries(rubricScores),
    [rubricScores],
  );

  return (
    <Card>
      <CardHeader className="pb-3">
        <CardTitle>Skill Breakdown</CardTitle>
      </CardHeader>
      <CardContent className="space-y-4">
        {entries.length === 0 ? (
          <p className="text-sm text-muted">No rubric criteria recorded.</p>
        ) : (
          entries.map(([key, score]) => {
            const pct = formatScorePercent(score);
            return (
              <div key={key} className="space-y-1.5">
                <div className="flex items-center justify-between text-sm">
                  <span className="font-medium text-ink">
                    {formatCriterionLabel(key)}
                  </span>
                  <span className="font-mono text-xs tabular-nums text-muted">{pct}/100</span>
                </div>
                <Progress value={pct} />
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
});
