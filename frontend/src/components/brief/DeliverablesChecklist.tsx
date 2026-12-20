"use client";

import { CheckSquare, Square, Clock, ShieldCheck } from "lucide-react";
import type { DeliverableItem, DeliverableStatus } from "@/lib/types";
import { Badge, type BadgeVariant } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineEditableText } from "@/components/brief/InlineEditableText";
import { cn } from "@/lib/utils";

export interface DeliverablesChecklistProps {
  id?: string;
  items: DeliverableItem[];
  onUpdateItem: (updated: DeliverableItem) => void;
}

const STATUS_META: Record<
  DeliverableStatus,
  { label: string; variant: BadgeVariant }
> = {
  confirmed: { label: "Confirmed", variant: "confirmed" },
  pending: { label: "Pending", variant: "neutral" },
  requires_approval: { label: "Requires approval", variant: "unclear" },
};

const STATUS_CYCLE: DeliverableStatus[] = [
  "confirmed",
  "requires_approval",
  "pending",
];

export function DeliverablesChecklist({
  id,
  items,
  onUpdateItem,
}: DeliverablesChecklistProps) {
  const confirmedCount = items.filter((d) => d.status === "confirmed").length;

  function cycleStatus(item: DeliverableItem) {
    const idx = STATUS_CYCLE.indexOf(item.status);
    const nextStatus = STATUS_CYCLE[(idx + 1) % STATUS_CYCLE.length];
    onUpdateItem({
      ...item,
      status: nextStatus,
      human_edited: true,
    });
  }

  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <ShieldCheck className="h-4 w-4 text-confirmed" />
            <CardTitle>Deliverables Checklist</CardTitle>
          </div>
          <Badge variant="neutral">
            {confirmedCount} / {items.length} confirmed
          </Badge>
        </div>
        <CardDescription>
          Click the checkbox to cycle status between confirmed, requires approval, and pending.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-2.5">
        {items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-4 py-5 text-center text-xs text-subtle">
            No deliverables listed yet.
          </p>
        ) : (
          items.map((item) => {
            const meta = STATUS_META[item.status];
            return (
              <div
                key={item.id}
                className={cn(
                  "flex items-start gap-3 rounded-lg border p-3.5 transition-colors",
                  item.status === "confirmed"
                    ? "border-confirmed-border/70 bg-confirmed-bg/25"
                    : "border-border bg-surface"
                )}
              >
                <button
                  type="button"
                  onClick={() => cycleStatus(item)}
                  aria-label={`Toggle status for ${item.title} (currently ${meta.label})`}
                  className="mt-0.5 shrink-0 text-muted hover:text-foreground cursor-pointer"
                >
                  {item.status === "confirmed" ? (
                    <CheckSquare className="h-4 w-4 text-confirmed" />
                  ) : item.status === "pending" ? (
                    <Clock className="h-4 w-4 text-subtle" />
                  ) : (
                    <Square className="h-4 w-4 text-unclear" />
                  )}
                </button>

                <div className="min-w-0 flex-1 space-y-1.5">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <span className="font-mono text-[11px] font-semibold text-muted">
                      {item.id}
                    </span>
                    <div className="flex items-center gap-1.5">
                      <select
                        aria-label={`Status for ${item.id}`}
                        value={item.status}
                        onChange={(e) =>
                          onUpdateItem({
                            ...item,
                            status: e.target.value as DeliverableStatus,
                            human_edited: true,
                          })
                        }
                        className="rounded-md border border-border-strong bg-surface px-2 py-0.5 text-[11px] font-medium text-foreground cursor-pointer"
                      >
                        <option value="confirmed">Confirmed</option>
                        <option value="requires_approval">Requires approval</option>
                        <option value="pending">Pending</option>
                      </select>
                      {item.human_edited && (
                        <Badge variant="outline" className="text-[10px]">
                          Edited
                        </Badge>
                      )}
                    </div>
                  </div>

                  <InlineEditableText
                    label={`${item.id} title`}
                    value={item.title}
                    className="text-sm font-medium text-foreground"
                    onSave={(next) =>
                      onUpdateItem({
                        ...item,
                        title: next,
                        human_edited: true,
                      })
                    }
                  />

                  {item.note && (
                    <p className="text-xs text-muted leading-relaxed">
                      {item.note}
                    </p>
                  )}

                  {item.related_req_codes.length > 0 && (
                    <div className="flex flex-wrap gap-1.5 pt-0.5">
                      {item.related_req_codes.map((code) => (
                        <span
                          key={code}
                          className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-[10px] text-subtle border border-border"
                        >
                          {code}
                        </span>
                      ))}
                    </div>
                  )}
                </div>
              </div>
            );
          })
        )}
      </CardContent>
    </Card>
  );
}
