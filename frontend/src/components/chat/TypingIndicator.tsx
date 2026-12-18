import * as React from "react";
import { Bot } from "lucide-react";

export function TypingIndicator(): React.ReactElement {
  return (
    <div className="flex items-start gap-3">
      <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full border border-brand/30 bg-brand-soft text-brand">
        <Bot className="h-4 w-4" aria-hidden="true" />
      </div>
      <div className="flex items-center gap-1.5 rounded-2xl rounded-tl-sm border border-border bg-surface px-4 py-3">
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand [animation-delay:-0.3s] motion-reduce:animate-none" />
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand [animation-delay:-0.15s] motion-reduce:animate-none" />
        <span className="h-2 w-2 animate-bounce rounded-full bg-brand motion-reduce:animate-none" />
        <span className="ml-2 text-xs text-muted">Interviewer is thinking...</span>
      </div>
    </div>
  );
}
