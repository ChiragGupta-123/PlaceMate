import * as React from "react";
import { User } from "lucide-react";
import { InterviewerMessage } from "@/components/chat/InterviewerMessage";
import { cn } from "@/lib/utils";
import type { ChatMessage } from "@/types/interview";

export interface MessageBubbleProps {
  message: ChatMessage;
}

export const MessageBubble = React.memo(function MessageBubble({
  message,
}: MessageBubbleProps): React.ReactElement {
  if (message.role === "interviewer") {
    return <InterviewerMessage message={message} />;
  }

  if (message.role === "system") {
    return (
      <div className="flex justify-center">
        <span className="rounded-full border border-border bg-subtle px-3 py-1 text-xs text-muted">
          {message.content}
        </span>
      </div>
    );
  }

  return (
    <div className="flex items-start justify-end gap-3">
      <div
        className={cn(
          "max-w-[85%] rounded-2xl rounded-tr-sm bg-brand px-4 py-3 text-sm text-brand-foreground shadow-sm",
        )}
      >
        <p className="whitespace-pre-wrap leading-relaxed">{message.content}</p>
      </div>
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-border bg-subtle text-ink">
        <User className="h-4 w-4" aria-hidden="true" />
      </div>
    </div>
  );
});
