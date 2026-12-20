"use client";

import * as React from "react";
import { MessageSquareText } from "lucide-react";
import type { ClarificationQuestion, PriorityTier } from "@/lib/types";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineEditableText } from "@/components/brief/InlineEditableText";
import { cn } from "@/lib/utils";

export interface QuestionsSectionProps {
  id?: string;
  items: ClarificationQuestion[];
  onUpdateItem: (updated: ClarificationQuestion) => void;
}

const TIER_META: Record<
  PriorityTier,
  { label: string; desc: string; badge: BadgeVariant }
> = {
  P1: {
    label: "P1 — Critical",
    desc: "Scope, deadline, budget, and blockers",
    badge: "review",
  },
  P2: {
    label: "P2 — Important",
    desc: "Feature details, content responsibility, revisions",
    badge: "unclear",
  },
  P3: {
    label: "P3 — Polish",
    desc: "Design preferences and lower-impact details",
    badge: "info",
  },
};

export function QuestionsSection({
  id,
  items,
  onUpdateItem,
}: QuestionsSectionProps) {
  const [filterTier, setFilterTier] = React.useState<"ALL" | PriorityTier>("ALL");

  const filtered =
    filterTier === "ALL"
      ? items
      : items.filter((q) => q.priority_tier === filterTier);

  const ordered = [...filtered].sort((a, b) =>
    a.priority_tier.localeCompare(b.priority_tier)
  );

  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader>
        <div className="flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
          <div className="flex items-center gap-2">
            <MessageSquareText className="h-4 w-4 text-accent" />
            <CardTitle>Client Clarification Questions</CardTitle>
          </div>
          <div className="flex flex-wrap gap-1.5" role="group" aria-label="Filter questions by priority tier">
            {(["ALL", "P1", "P2", "P3"] as const).map((tier) => {
              const count =
                tier === "ALL"
                  ? items.length
                  : items.filter((q) => q.priority_tier === tier).length;
              return (
                <button
                  key={tier}
                  type="button"
                  onClick={() => setFilterTier(tier)}
                  className={cn(
                    "rounded-full border px-2.5 py-0.5 text-[11px] font-medium transition-colors cursor-pointer",
                    filterTier === tier
                      ? "border-primary bg-primary text-white"
                      : "border-border bg-surface text-muted hover:text-foreground hover:bg-surface-muted"
                  )}
                >
                  {tier === "ALL" ? `All (${count})` : `${tier} (${count})`}
                </button>
              );
            })}
          </div>
        </div>
        <CardDescription>
          Prioritized using transparent Round 2 tiers (P1 blockers, P2 details, P3 polish). Weighted multi-factor scoring is planned for Round 3.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-3">
        {ordered.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-4 py-5 text-center text-xs text-subtle">
            No questions match the selected priority tier.
          </p>
        ) : (
          ordered.map((q) => {
            const tierMeta = TIER_META[q.priority_tier];
            return (
              <div
                key={q.id}
                className="rounded-lg border border-border bg-surface p-4 space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex flex-wrap items-center gap-1.5">
                    <span className="font-mono text-[11px] font-semibold text-muted bg-surface-muted border border-border rounded px-1.5 py-0.5">
                      {q.id}
                    </span>
                    <Badge variant={tierMeta.badge}>{q.priority_tier}</Badge>
                    <span className="text-[11px] font-medium text-subtle">
                      {q.priority_category}
                    </span>
                  </div>
                  <div className="flex items-center gap-1.5">
                    {q.related_id && (
                      <span className="rounded border border-border bg-slate-50 px-1.5 py-0.5 font-mono text-[10px] text-subtle">
                        ref: {q.related_id}
                      </span>
                    )}
                    {q.human_edited && (
                      <Badge variant="outline" className="text-[10px]">
                        Edited
                      </Badge>
                    )}
                  </div>
                </div>

                <InlineEditableText
                  label={`${q.id} question`}
                  value={q.question}
                  multiline
                  className="text-sm font-medium text-foreground leading-relaxed"
                  onSave={(next) =>
                    onUpdateItem({
                      ...q,
                      question: next,
                      human_edited: true,
                    })
                  }
                />

                <div className="grid gap-2 border-t border-border pt-2.5 text-xs sm:grid-cols-2">
                  <div>
                    <span className="font-medium text-foreground">Reason: </span>
                    <span className="text-muted">{q.reason}</span>
                  </div>
                  <div>
                    <span className="font-medium text-foreground">
                      Expected impact:{" "}
                    </span>
                    <span className="text-muted">{q.expected_impact}</span>
                  </div>
                </div>
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
