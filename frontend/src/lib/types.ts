/**
 * Frozen Round 2 BriefReady API Contract — TypeScript types.
 * Mirrors:
 *   - docs/brief-response.schema.json
 *   - backend/app/schemas/brief.py
 *
 * Offset convention:
 *   Zero-based, end-exclusive character indices into immutable `source_text`.
 *   Invariant for verified spans:
 *     source_text.slice(start_offset, end_offset) === quote
 */

export type BriefStatus = "draft" | "approved";

/**
 * Requirement categories stored in `requirements[]`.
 * Note: The 4th status category `MISSING` is represented by `missing_info[]`,
 * because absent information must never carry fabricated source evidence.
 */
export type RequirementCategory = "CONFIRMED" | "UNCLEAR" | "NEEDS_REVIEW";

/** All four BriefReady status labels (for UI badges/filters). */
export type BriefItemStatus = RequirementCategory | "MISSING";

export type VerificationStatus =
  | "VERIFIED"
  | "OFFSET_CORRECTED"
  | "UNVERIFIED_QUOTE"
  | "INVALID_OFFSETS"
  | "AMBIGUOUS_MATCH"
  | "HUMAN_REVIEWED";

export type DeliverableStatus = "confirmed" | "pending" | "requires_approval";

export type PriorityTier = "P1" | "P2" | "P3";

export type CueType = "deadline" | "budget";

export interface EvidenceRecord {
  quote: string;
  start_offset: number | null;
  end_offset: number | null;
  verification_status: VerificationStatus;
  verification_note: string | null;
}

export interface ProjectOverview {
  project_name: string | null;
  purpose: string;
  intended_users: string[];
  summary: string;
}

export interface RequirementItem {
  id: string;
  req_code: string;
  category: RequirementCategory;
  description: string;
  unclear_reason: string | null;
  clarification_needed: string | null;
  evidence: EvidenceRecord[];
  human_edited: boolean;
  sort_order: number;
}

export interface MissingInfoItem {
  id: string;
  category: string;
  description: string;
  why_it_matters: string;
  consequence: string;
  human_edited: boolean;
}

export interface CueItem {
  id: string;
  cue_type: CueType;
  extracted_value: string;
  is_ambiguous: boolean;
  note: string | null;
  evidence: EvidenceRecord[];
}

export interface ProjectCues {
  deadline_cues: CueItem[];
  budget_cues: CueItem[];
}

export interface DeliverableItem {
  id: string;
  title: string;
  status: DeliverableStatus;
  note: string | null;
  related_req_codes: string[];
  human_edited: boolean;
}

export interface ClarificationQuestion {
  id: string;
  related_id: string | null;
  priority_tier: PriorityTier;
  priority_category: string;
  question: string;
  reason: string;
  expected_impact: string;
  human_edited: boolean;
}

export interface VerificationSummary {
  total_requirements: number;
  confirmed_count: number;
  unclear_count: number;
  missing_count: number;
  needs_review_count: number;
  verified_evidence_count: number;
  offset_corrected_count: number;
  downgraded_count: number;
  ambiguous_match_count: number;
  unverified_quote_count: number;
}

export interface ProviderMetadata {
  provider_name: string;
  model_name: string | null;
  schema_version: string;
}

export interface BriefResponse {
  id: string;
  title: string | null;
  status: BriefStatus;
  source_text: string;
  source_sha256: string;
  overview: ProjectOverview;
  requirements: RequirementItem[];
  missing_info: MissingInfoItem[];
  cues: ProjectCues;
  deliverables: DeliverableItem[];
  questions: ClarificationQuestion[];
  verification_summary: VerificationSummary;
  provider_metadata: ProviderMetadata;
  created_at: string;
  updated_at: string;
  approved_at: string | null;
}

export interface GenerateBriefRequest {
  source_text: string;
  title?: string | null;
}

export interface UpdateBriefRequest {
  title?: string | null;
  overview?: ProjectOverview;
  requirements?: RequirementItem[];
  missing_info?: MissingInfoItem[];
  cues?: ProjectCues;
  deliverables?: DeliverableItem[];
  questions?: ClarificationQuestion[];
}

export interface ApiErrorResponse {
  error: {
    code: string;
    message: string;
    details: string | null;
  };
}
