"use client";

import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  Quote,
} from "lucide-react";
import type {
  EvidenceRecord,
  RequirementCategory,
  RequirementItem,
} from "@/lib/types";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineEditableText } from "@/components/brief/InlineEditableText";
import { VerificationBadge } from "@/components/brief/VerificationBadge";
import { cn, formatOffsetSpan } from "@/lib/utils";

export interface RequirementSectionProps {
  id?: string;
  title: string;
  description: string;
  category: RequirementCategory;
  items: RequirementItem[];
  activeReqCode?: string | null;
  activeQuote?: string | null;
  onSelectEvidence: (
    evidence: EvidenceRecord,
    label: string,
    category: RequirementCategory
  ) => void;
  onUpdateItem: (updated: RequirementItem) => void;
}

const CATEGORY_STYLE: Record<
  RequirementCategory,
  { badge: BadgeVariant; icon: React.ComponentType<{ className?: string }>; accent: string }
> = {
  CONFIRMED: {
    badge: "confirmed",
    icon: CheckCircle2,
    accent: "text-confirmed",
  },
  UNCLEAR: {
    badge: "unclear",
    icon: HelpCircle,
    accent: "text-unclear",
  },
  NEEDS_REVIEW: {
    badge: "review",
    icon: AlertTriangle,
    accent: "text-review",
  },
};

export function RequirementSection({
  id,
  title,
  description,
  category,
  items,
  activeReqCode,
  activeQuote,
  onSelectEvidence,
  onUpdateItem,
}: RequirementSectionProps) {
  const style = CATEGORY_STYLE[category];
  const Icon = style.icon;

  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <Icon className={cn("h-4 w-4", style.accent)} />
            <CardTitle>{title}</CardTitle>
          </div>
          <Badge variant={style.badge}>{items.length}</Badge>
        </div>
        <CardDescription>{description}</CardDescription>
      </CardHeader>

      <CardContent className="space-y-3">
        {items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-4 py-5 text-center text-xs text-subtle">
            No items in this category.
          </p>
        ) : (
          items.map((item) => (
            <div
              key={item.id}
              className="rounded-lg border border-border bg-surface p-4 space-y-3 transition-colors hover:border-border-strong"
            >
              <div className="flex flex-wrap items-center gap-2">
                <span className="font-mono text-[11px] font-semibold text-muted bg-surface-muted border border-border rounded px-1.5 py-0.5">
                  {item.req_code}
                </span>
                <Badge variant={style.badge}>{item.category}</Badge>
                {item.human_edited && (
                  <Badge variant="outline" className="text-[10px]">
                    Edited
                  </Badge>
                )}
              </div>

              <InlineEditableText
                label={`${item.req_code} description`}
                value={item.description}
                multiline
                className="text-sm font-medium text-foreground leading-relaxed"
                onSave={(next) =>
                  onUpdateItem({
                    ...item,
                    description: next,
                    human_edited: true,
                  })
                }
              />

              {item.unclear_reason && (
                <div className="rounded-md bg-surface-muted/70 px-3 py-2 text-xs text-muted space-y-1">
                  <div className="font-medium text-foreground">
                    {category === "NEEDS_REVIEW"
                      ? "Why human review is required"
                      : "Why it is unclear"}
                  </div>
                  <InlineEditableText
                    label={`${item.req_code} reason`}
                    value={item.unclear_reason}
                    multiline
                    className="text-xs text-muted"
                    onSave={(next) =>
                      onUpdateItem({
                        ...item,
                        unclear_reason: next,
                        human_edited: true,
                      })
                    }
                  />
                </div>
              )}

              {item.clarification_needed && (
                <div className="text-xs text-muted">
                  <span className="font-medium text-foreground">
                    To clarify:{" "}
                  </span>
                  <InlineEditableText
                    label={`${item.req_code} clarification needed`}
                    value={item.clarification_needed}
                    className="inline-flex w-full text-xs text-muted mt-0.5"
                    onSave={(next) =>
                      onUpdateItem({
                        ...item,
                        clarification_needed: next,
                        human_edited: true,
                      })
                    }
                  />
                </div>
              )}

              <div className="space-y-1.5 pt-1">
                <div className="text-[11px] font-medium text-subtle flex items-center gap-1">
                  <Quote className="h-3 w-3" />
                  Evidence ({item.evidence.length})
                </div>
                {item.evidence.length === 0 ? (
                  <p className="text-[11px] italic text-subtle">
                    No source evidence attached.
                  </p>
                ) : (
                  <div className="flex flex-col gap-2">
                    {item.evidence.map((ev, idx) => {
                      const isSelected =
                        activeReqCode === item.req_code &&
                        activeQuote === ev.quote;
                      return (
                        <button
                          key={`${item.id}-ev-${idx}`}
                          type="button"
                          onClick={() =>
                            onSelectEvidence(ev, item.req_code, category)
                          }
                          className={cn(
                            "w-full text-left rounded-md border px-3 py-2 transition-colors cursor-pointer",
                            isSelected
                              ? "border-accent bg-accent-soft"
                              : "border-border bg-slate-50 hover:border-border-strong hover:bg-surface-muted/70"
                          )}
                        >
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="text-xs text-foreground font-medium">
                              &ldquo;{ev.quote}&rdquo;
                            </span>
                            <VerificationBadge status={ev.verification_status} />
                          </div>
                          <div className="mt-1 flex flex-wrap items-center gap-2 text-[10px] text-subtle">
                            <span className="font-mono">
                              span: {formatOffsetSpan(ev.start_offset, ev.end_offset)}
                            </span>
                            {ev.verification_note && (
                              <span>• {ev.verification_note}</span>
                            )}
                          </div>
                        </button>
                      );
                    })}
                  </div>
                )}
              </div>
            </div>
          ))
        )}
      </CardContent>
    </Card>
  );
}
