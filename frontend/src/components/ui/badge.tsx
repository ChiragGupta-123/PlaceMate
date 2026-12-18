import * as React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "default"
  | "secondary"
  | "success"
  | "warning"
  | "destructive"
  | "outline";

const VARIANT_CLASSES: Record<BadgeVariant, string> = {
  default: "border-transparent bg-brand-soft text-brand",
  secondary: "border-border-subtle bg-subtle text-ink",
  success: "border-status-success/30 bg-status-success-bg text-status-success",
  warning: "border-status-warning/30 bg-status-warning-bg text-status-warning",
  destructive: "border-status-danger/30 bg-status-danger-bg text-status-danger",
  outline: "border-border bg-transparent text-muted",
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({
  className,
  variant = "default",
  ...props
}: BadgeProps): React.ReactElement {
  return (
    <span
      className={cn(
        "inline-flex items-center rounded-full border px-2.5 py-0.5 text-xs font-medium tracking-wide transition-colors",
        VARIANT_CLASSES[variant],
        className,
      )}
      {...props}
    />
  );
}
