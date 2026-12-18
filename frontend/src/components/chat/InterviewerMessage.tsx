import * as React from "react";
import { Bot } from "lucide-react";
import { Badge } from "@/components/ui/badge";
import { sanitizePlainText } from "@/lib/sanitize";
import type { ChatMessage } from "@/types/interview";

export interface InterviewerMessageProps {
  message: ChatMessage;
}

export const InterviewerMessage = React.memo(function InterviewerMessage({
  message,
}: InterviewerMessageProps): React.ReactElement {
  return (
    <div className="flex items-start gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-brand/30 bg-brand-soft text-brand">
        <Bot className="h-4 w-4" aria-hidden="true" />
      </div>

      <div className="max-w-[85%] space-y-1.5 rounded-2xl rounded-tl-sm border border-border bg-surface px-4 py-3 text-sm text-ink">
        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-semibold text-brand">Interviewer</span>
          {message.questionType ? (
            <Badge variant="outline" className="px-2 py-0 text-[10px] capitalize">
              {message.questionType.replace("_", " ")}
            </Badge>
          ) : null}
        </div>
        <p className="whitespace-pre-wrap leading-relaxed text-ink">
          {sanitizePlainText(message.content)}
        </p>
      </div>
    </div>
  );
});
