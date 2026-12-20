"use client";

import { CalendarClock, Wallet } from "lucide-react";
import type { CueItem, EvidenceRecord, ProjectCues } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { VerificationBadge } from "@/components/brief/VerificationBadge";
import { formatOffsetSpan } from "@/lib/utils";

export interface CuesSectionProps {
  id?: string;
  cues: ProjectCues;
  onSelectEvidence: (
    evidence: EvidenceRecord,
    label: string,
    category: "CUE"
  ) => void;
}

function CueGroup({
  title,
  icon: Icon,
  items,
  emptyLabel,
  onSelectEvidence,
}: {
  title: string;
  icon: React.ComponentType<{ className?: string }>;
  items: CueItem[];
  emptyLabel: string;
  onSelectEvidence: CuesSectionProps["onSelectEvidence"];
}) {
  return (
    <div className="space-y-2.5">
      <div className="flex items-center gap-1.5 text-xs font-semibold text-foreground">
        <Icon className="h-3.5 w-3.5 text-subtle" />
        {title}
      </div>
      {items.length === 0 ? (
        <p className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-3 py-4 text-xs text-subtle">
          {emptyLabel}
        </p>
      ) : (
        items.map((cue) => (
          <div
            key={cue.id}
            className="rounded-lg border border-border bg-slate-50 p-3.5 space-y-2"
          >
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <span className="font-mono text-[11px] font-semibold text-muted">
                  {cue.id}
                </span>
                <span className="text-sm font-semibold text-foreground">
                  {cue.extracted_value}
                </span>
              </div>
              <Badge variant={cue.is_ambiguous ? "unclear" : "confirmed"}>
                {cue.is_ambiguous ? "Ambiguous" : "Specific"}
              </Badge>
            </div>
            {cue.note && (
              <p className="text-xs text-muted leading-relaxed">{cue.note}</p>
            )}
            {cue.evidence.map((ev, idx) => (
              <button
                key={`${cue.id}-ev-${idx}`}
                type="button"
                onClick={() => onSelectEvidence(ev, cue.id, "CUE")}
                className="w-full rounded-md border border-border bg-surface px-2.5 py-1.5 text-left transition-colors hover:border-border-strong cursor-pointer"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="text-[11px] text-foreground">
                    &ldquo;{ev.quote}&rdquo;
                  </span>
                  <VerificationBadge status={ev.verification_status} />
                </div>
                <span className="mt-0.5 block font-mono text-[10px] text-subtle">
                  span: {formatOffsetSpan(ev.start_offset, ev.end_offset)}
                </span>
              </button>
            ))}
          </div>
        ))
      )}
    </div>
  );
}

export function CuesSection({ id, cues, onSelectEvidence }: CuesSectionProps) {
  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader>
        <div className="flex items-center gap-2">
          <CalendarClock className="h-4 w-4 text-accent" />
          <CardTitle>Deadline &amp; Budget Cues</CardTitle>
        </div>
        <CardDescription>
          Explicit timing and budget mentions extracted from the original request (Round 1 analysis pillar).
        </CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4 md:grid-cols-2">
        <CueGroup
          title="Deadline Cues"
          icon={CalendarClock}
          items={cues.deadline_cues}
          emptyLabel="No explicit deadline cues found in the request."
          onSelectEvidence={onSelectEvidence}
        />
        <CueGroup
          title="Budget Cues"
          icon={Wallet}
          items={cues.budget_cues}
          emptyLabel="No explicit budget cues found in the request."
          onSelectEvidence={onSelectEvidence}
        />
      </CardContent>
    </Card>
  );
}
