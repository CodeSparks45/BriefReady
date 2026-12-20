"use client";

import * as React from "react";
import { AlertTriangle, FileSearch, Lock } from "lucide-react";
import type { EvidenceRecord } from "@/lib/types";
import { VerificationBadge } from "@/components/brief/VerificationBadge";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { formatOffsetSpan } from "@/lib/utils";

export interface SourceTextViewerProps {
  sourceText: string;
  activeEvidence: EvidenceRecord | null;
  activeLabel?: string | null;
  activeCategory?: "CONFIRMED" | "UNCLEAR" | "NEEDS_REVIEW" | "CUE" | null;
  onClearSelection?: () => void;
}

function getHighlightClass(
  evidence: EvidenceRecord,
  category?: SourceTextViewerProps["activeCategory"]
): string {
  if (evidence.verification_status === "OFFSET_CORRECTED") {
    return "evidence-highlight-corrected";
  }
  if (
    evidence.verification_status === "AMBIGUOUS_MATCH" ||
    evidence.verification_status === "UNVERIFIED_QUOTE" ||
    evidence.verification_status === "INVALID_OFFSETS" ||
    category === "NEEDS_REVIEW"
  ) {
    return "evidence-highlight-review";
  }
  if (category === "UNCLEAR" || category === "CUE") {
    return "evidence-highlight-unclear";
  }
  return "evidence-highlight-verified";
}

export function SourceTextViewer({
  sourceText,
  activeEvidence,
  activeLabel,
  activeCategory,
  onClearSelection,
}: SourceTextViewerProps) {
  const hasValidSpan =
    activeEvidence !== null &&
    activeEvidence.start_offset !== null &&
    activeEvidence.end_offset !== null &&
    activeEvidence.start_offset >= 0 &&
    activeEvidence.end_offset <= sourceText.length &&
    activeEvidence.end_offset > activeEvidence.start_offset &&
    sourceText.slice(activeEvidence.start_offset, activeEvidence.end_offset) ===
      activeEvidence.quote;

  const isUnverifiedOrMismatch =
    activeEvidence !== null && !hasValidSpan;

  return (
    <Card className="overflow-hidden">
      <CardHeader className="bg-surface-muted/60">
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileSearch className="h-4 w-4 text-accent" />
            <CardTitle>Original Source Text</CardTitle>
          </div>
          <span className="inline-flex items-center gap-1 rounded-md border border-border bg-surface px-2 py-0.5 text-[10px] font-medium text-subtle">
            <Lock className="h-2.5 w-2.5" />
            Immutable
          </span>
        </div>
        <p className="text-[11px] text-subtle">
          Select any requirement or cue to highlight its exact zero-based, end-exclusive span.
        </p>
      </CardHeader>

      <CardContent className="space-y-4">
        <div
          className="rounded-lg border border-border bg-slate-50 p-4 font-sans text-sm leading-7 text-foreground whitespace-pre-wrap break-words"
          data-testid="immutable-source-text"
        >
          {hasValidSpan && activeEvidence ? (
            <>
              <span>{sourceText.slice(0, activeEvidence.start_offset!)}</span>
              <mark
                className={`rounded-sm px-0.5 font-medium ${getHighlightClass(
                  activeEvidence,
                  activeCategory
                )}`}
                data-testid="evidence-highlight-mark"
              >
                {sourceText.slice(
                  activeEvidence.start_offset!,
                  activeEvidence.end_offset!
                )}
              </mark>
              <span>{sourceText.slice(activeEvidence.end_offset!)}</span>
            </>
          ) : (
            sourceText
          )}
        </div>

        {activeEvidence ? (
          <div className="rounded-lg border border-border bg-surface p-3.5 space-y-2.5">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex flex-wrap items-center gap-2">
                {activeLabel && (
                  <span className="font-mono text-xs font-semibold text-foreground">
                    {activeLabel}
                  </span>
                )}
                <VerificationBadge status={activeEvidence.verification_status} />
              </div>
              {onClearSelection && (
                <button
                  type="button"
                  onClick={onClearSelection}
                  className="text-[11px] font-medium text-subtle hover:text-foreground cursor-pointer"
                >
                  Clear
                </button>
              )}
            </div>

            <div className="space-y-1.5 text-xs">
              <div>
                <span className="text-subtle">Evidence quote: </span>
                <span className="font-medium text-foreground">
                  &ldquo;{activeEvidence.quote}&rdquo;
                </span>
              </div>
              <div>
                <span className="text-subtle">Character span: </span>
                <code className="rounded bg-surface-muted px-1.5 py-0.5 font-mono text-[11px] text-foreground">
                  {formatOffsetSpan(
                    activeEvidence.start_offset,
                    activeEvidence.end_offset
                  )}
                </code>
              </div>
              {activeEvidence.verification_note && (
                <p className="text-[11px] text-muted leading-relaxed">
                  {activeEvidence.verification_note}
                </p>
              )}
            </div>

            {isUnverifiedOrMismatch && (
              <div className="flex items-start gap-2 rounded-md border border-review-border bg-review-bg px-3 py-2 text-[11px] text-review">
                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0" />
                <span>
                  This evidence cannot be highlighted verbatim in the source text. It must not be treated as a confirmed requirement without human review.
                </span>
              </div>
            )}
          </div>
        ) : (
          <div className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-3.5 py-3 text-xs text-subtle">
            No evidence selected yet. Click an evidence chip on any requirement or deadline/budget cue to inspect its span.
          </div>
        )}

        <p className="border-t border-border pt-3 text-[11px] text-subtle leading-relaxed">
          <strong className="font-medium text-muted">Honesty note:</strong>{" "}
          Verification checks exact textual grounding and character offsets, not full semantic entailment.
        </p>
      </CardContent>
    </Card>
  );
}
