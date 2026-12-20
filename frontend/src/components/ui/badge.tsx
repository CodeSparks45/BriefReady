import * as React from "react";
import { cn } from "@/lib/utils";

export type BadgeVariant =
  | "neutral"
  | "confirmed"
  | "unclear"
  | "missing"
  | "review"
  | "info"
  | "outline";

const variantClasses: Record<BadgeVariant, string> = {
  neutral: "bg-surface-muted text-muted border-border",
  confirmed: "bg-confirmed-bg text-confirmed border-confirmed-border",
  unclear: "bg-unclear-bg text-unclear border-unclear-border",
  missing: "bg-missing-bg text-missing border-missing-border",
  review: "bg-review-bg text-review border-review-border",
  info: "bg-accent-soft text-accent border-blue-200",
  outline: "bg-surface text-foreground border-border-strong",
};

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: BadgeVariant;
}

export function Badge({
  className,
  variant = "neutral",
  ...props
}: BadgeProps) {
  return (
    <span
      className={cn(
        "inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium tracking-wide whitespace-nowrap",
        variantClasses[variant],
        className
      )}
      {...props}
    />
  );
}
