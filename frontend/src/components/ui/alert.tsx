import * as React from "react";
import { cn } from "@/lib/utils";

export type AlertVariant = "info" | "success" | "warning" | "danger";

const VARIANT_CLASSES: Record<AlertVariant, string> = {
  info: "border-brand/30 bg-brand-soft text-ink",
  success: "border-status-success/30 bg-status-success-bg text-status-success",
  warning: "border-status-warning/30 bg-status-warning-bg text-status-warning",
  danger: "border-status-danger/30 bg-status-danger-bg text-status-danger",
};

export interface AlertProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: AlertVariant;
}

export function Alert({
  className,
  variant = "info",
  ...props
}: AlertProps): React.ReactElement {
  return (
    <div
      role={variant === "danger" ? "alert" : "status"}
      className={cn(
        "rounded-lg border px-4 py-3 text-sm",
        VARIANT_CLASSES[variant],
        className,
      )}
      {...props}
    />
  );
}

export function AlertTitle({
  className,
  ...props
}: React.HTMLAttributes<HTMLHeadingElement>): React.ReactElement {
  return <h4 className={cn("font-semibold", className)} {...props} />;
}

export function AlertDescription({
  className,
  ...props
}: React.HTMLAttributes<HTMLParagraphElement>): React.ReactElement {
  return <p className={cn("mt-1 text-xs leading-relaxed opacity-90", className)} {...props} />;
}
