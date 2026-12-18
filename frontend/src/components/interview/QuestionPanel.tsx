import * as React from "react";
import { Code2, MessageSquareText } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { sanitizePlainText } from "@/lib/sanitize";
import type { PublicProblemView } from "@/types/code";

export interface QuestionPanelProps {
  question: string | null;
  questionType: string | null;
  problem: PublicProblemView | null;
}

export function QuestionPanel({
  question,
  questionType,
  problem,
}: QuestionPanelProps): React.ReactElement {
  return (
    <Card>
      <CardHeader className="pb-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <CardTitle className="flex items-center gap-2 text-sm font-semibold text-ink">
            {problem ? (
              <Code2 className="h-4 w-4 text-brand" aria-hidden="true" />
            ) : (
              <MessageSquareText className="h-4 w-4 text-brand" aria-hidden="true" />
            )}
            <span>{problem ? sanitizePlainText(problem.title) : "Current Prompt"}</span>
          </CardTitle>
          <div className="flex items-center gap-1.5">
            {questionType ? (
              <Badge variant="secondary" className="capitalize">
                {questionType.replace("_", " ")}
              </Badge>
            ) : null}
            {problem?.difficulty ? (
              <Badge variant="outline" className="capitalize">
                {problem.difficulty}
              </Badge>
            ) : null}
          </div>
        </div>
      </CardHeader>

      <CardContent className="space-y-4 text-sm text-ink">
        {question ? (
          <p className="whitespace-pre-wrap leading-relaxed text-ink">
            {sanitizePlainText(question)}
          </p>
        ) : (
          <p className="text-muted">Waiting for the next interviewer prompt...</p>
        )}

        {problem ? (
          <div className="space-y-3 rounded-lg border border-border bg-canvas p-4">
            <div className="flex flex-wrap items-center justify-between gap-2 border-b border-border pb-2">
              <span className="text-xs font-semibold uppercase tracking-wider text-muted">
                Problem Statement
              </span>
              <code className="rounded bg-brand-soft px-2 py-0.5 text-xs text-brand">
                def {problem.function_name}(...)
              </code>
            </div>

            <p className="whitespace-pre-wrap text-sm leading-relaxed text-ink">
              {sanitizePlainText(problem.statement)}
            </p>

            {problem.public_examples.length > 0 ? (
              <div className="space-y-2 pt-1">
                <p className="text-xs font-semibold uppercase tracking-wider text-muted">
                  Public Examples
                </p>
                <div className="space-y-2">
                  {problem.public_examples.map((ex, index) => (
                    <div
                      key={index}
                      className="rounded-md border border-border bg-surface p-2.5 font-mono text-xs text-ink"
                    >
                      <div>
                        <span className="text-muted">Input: </span>
                        <span>{JSON.stringify(ex.args)}</span>
                      </div>
                      <div>
                        <span className="text-muted">Expected: </span>
                        <span className="font-medium text-status-success">
                          {JSON.stringify(ex.expected)}
                        </span>
                      </div>
                    </div>
                  ))}
                </div>
              </div>
            ) : null}
          </div>
        ) : null}
      </CardContent>
    </Card>
  );
}
