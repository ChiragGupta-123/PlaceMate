import * as React from "react";
import { Loader2 } from "lucide-react";
import { cn } from "@/lib/utils";

export interface LoadingStateProps {
  title?: string;
  description?: string;
  className?: string;
}

export function LoadingState({
  title = "Loading...",
  description,
  className,
}: LoadingStateProps): React.ReactElement {
  return (
    <div
      role="status"
      aria-live="polite"
      className={cn(
        "flex flex-col items-center justify-center gap-2.5 rounded-xl border border-border bg-surface p-8 text-center",
        className,
      )}
    >
      <Loader2
        className="h-6 w-6 animate-spin text-brand motion-reduce:animate-none"
        aria-hidden="true"
      />
      <p className="text-sm font-medium text-ink">{title}</p>
      {description ? <p className="text-xs text-muted">{description}</p> : null}
    </div>
  );
}
