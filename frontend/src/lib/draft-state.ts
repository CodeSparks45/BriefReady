/**
 * Pure, immutable helpers for local-only draft editing (Phase 4.5 decision).
 *
 * Original server-returned `BriefResponse` snapshots are never mutated.
 */

import type {
  BriefResponse,
  UpdateBriefRequest,
  VerificationSummary,
} from "@/lib/types";

export function recomputeSummary(brief: BriefResponse): VerificationSummary {
  let verifiedCount = 0;
  let offsetCorrectedCount = 0;
  let ambiguousCount = 0;
  let unverifiedCount = 0;

  for (const req of brief.requirements) {
    for (const ev of req.evidence) {
      if (ev.verification_status === "VERIFIED") verifiedCount += 1;
      if (ev.verification_status === "OFFSET_CORRECTED") offsetCorrectedCount += 1;
      if (ev.verification_status === "AMBIGUOUS_MATCH") ambiguousCount += 1;
      if (
        ev.verification_status === "UNVERIFIED_QUOTE" ||
        ev.verification_status === "INVALID_OFFSETS"
      ) {
        unverifiedCount += 1;
      }
    }
  }

  return {
    total_requirements: brief.requirements.length,
    confirmed_count: brief.requirements.filter((r) => r.category === "CONFIRMED")
      .length,
    unclear_count: brief.requirements.filter((r) => r.category === "UNCLEAR")
      .length,
    missing_count: brief.missing_info.length,
    needs_review_count: brief.requirements.filter(
      (r) => r.category === "NEEDS_REVIEW"
    ).length,
    verified_evidence_count: verifiedCount,
    offset_corrected_count: offsetCorrectedCount,
    downgraded_count: brief.verification_summary.downgraded_count,
    ambiguous_match_count: ambiguousCount,
    unverified_quote_count: unverifiedCount,
  };
}

/**
 * Return a new draft `BriefResponse` with `patch` applied without mutating
 * `sourceSnapshot` or modifying immutable `source_text` / `source_sha256`.
 */
export function applyLocalEdit(
  base: BriefResponse,
  patch: UpdateBriefRequest
): BriefResponse {
  const next: BriefResponse = {
    ...base,
    title: patch.title !== undefined ? patch.title : base.title,
    overview: patch.overview ? { ...patch.overview } : base.overview,
    requirements: patch.requirements
      ? patch.requirements.map((r) => ({ ...r }))
      : base.requirements,
    missing_info: patch.missing_info
      ? patch.missing_info.map((m) => ({ ...m }))
      : base.missing_info,
    cues: patch.cues
      ? {
          deadline_cues: [...patch.cues.deadline_cues],
          budget_cues: [...patch.cues.budget_cues],
        }
      : base.cues,
    deliverables: patch.deliverables
      ? patch.deliverables.map((d) => ({ ...d }))
      : base.deliverables,
    questions: patch.questions
      ? patch.questions.map((q) => ({ ...q }))
      : base.questions,
    // Immutable source fields always come from the server snapshot
    source_text: base.source_text,
    source_sha256: base.source_sha256,
  };

  next.verification_summary = recomputeSummary(next);
  return next;
}
