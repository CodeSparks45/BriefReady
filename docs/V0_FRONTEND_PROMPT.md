# BriefReady — v0 Frontend Generation Prompt (Phase 1)

Copy and paste the prompt below directly into **v0 by Vercel**.

---

```text
You are building the polished, responsive Next.js App Router frontend UI for **BriefReady** — "From Vague Requests to Clear, Evidence-Backed Project Briefs."

Core principle (display subtly in the UI):
"BriefReady does not turn assumptions into facts. It turns uncertainty into questions."

TECH STACK:
- Next.js (App Router)
- React + TypeScript
- Tailwind CSS
- shadcn/ui components
- lucide-react icons

DESIGN DIRECTION:
- Clean, minimal, modern B2B SaaS aesthetic (light mode default, crisp borders, strong typography hierarchy).
- High readability for dense structured content.
- NO excessive gradients, NO neon/glowing AI aesthetics, NO fake analytics charts, NO fake agent activity feeds.
- Responsive across desktop (split workspace) and mobile (stacked/tabbed workspace).
- Accessible controls (semantic buttons, labels, keyboard focus rings, clear contrast).

STRICT BOUNDARIES (IMPORTANT):
- Build PRESENTATIONAL UI components with typed props and callbacks ONLY.
- Do NOT invent backend API routes, database logic, authentication, or localStorage persistence.
- Do NOT call Gemini or any AI SDK from the frontend.
- Do NOT invent a custom data schema. Use the EXACT TypeScript interfaces below (matching `frontend/src/lib/types.ts` and `docs/brief-response.schema.json`).
- Keep API wiring separated behind callback props so our engineering team can connect FastAPI endpoints later.
- Any sample preview data must be clearly marked as `TEMPORARY_PRESENTATION_DATA` in a single separate file (e.g. `src/lib/sample-presentation-data.ts`) and easy to remove.

REQUIRED SCREENS & SECTIONS:
1. Home / Request Input Screen (`/`):
   - Clear headline: "Turn vague project requests into clear, actionable briefs."
   - Textarea for informal client request with character counter (max 10,000 chars) and optional project title input.
   - Primary CTA button: "Generate Project Brief".
   - Clickable Sample Prompt #1 (EXACT text):
     "Need a modern website for my bakery. Keep it simple. It should have a menu and an order page. Budget around 30k. Need it ASAP. I will send the logo later."
   - Honest loading state (e.g., "Analyzing request and verifying source evidence…" — no fake agent chatter) and clean error banner state.

2. Brief Workspace Screen (`/briefs/[id]`):
   - Header bar: Brief title (editable), Draft / Approved badge, "New Brief" link, "Approve Brief" button, and Export menu ("Export Markdown", "Export JSON").
   - Compact Verification Summary strip showing exact counts from `brief.verification_summary` (Confirmed, Unclear, Missing, Needs Review, Verified Evidence, Offset Corrected).
   - Split-pane desktop layout (tabs on mobile):
     - Left/Main column: Structured brief sections.
     - Right/Sticky column: Original Source Text Evidence Viewer.

3. Project Overview section (`brief.overview`):
   - Project name (nullable), purpose, intended users, summary.
   - Inline edit support.

4. Four Distinct Status Sections:
   - CONFIRMED requirements (`category === "CONFIRMED"`): Show `req_code`, description, evidence quote, `[start_offset, end_offset)` span badge, and verification status badge (`VERIFIED` or `OFFSET_CORRECTED`). Clicking selects and highlights the exact span in the Source Text Viewer.
   - UNCLEAR requirements (`category === "UNCLEAR"`): Show `req_code`, description, `unclear_reason`, `clarification_needed`, and any quoted evidence.
   - MISSING information (`brief.missing_info`): Distinct section representing absent information (no fabricated quotes!). Show `id`, `category`, `description`, `why_it_matters`, and `consequence`.
   - NEEDS_REVIEW (`category === "NEEDS_REVIEW"`): Distinct warning section for unverified, ambiguous, or failed evidence quotes. Show `verification_status` and `verification_note` clearly.

5. Deadline and Budget Cues (`brief.cues`):
   - Show `deadline_cues` and `budget_cues` with `extracted_value`, ambiguous badge (`is_ambiguous`), optional `note`, and clickable evidence span.

6. Deliverables Checklist (`brief.deliverables`):
   - Display items with status badge (`confirmed`, `pending`, `requires_approval`), `related_req_codes`, optional `note`, and inline status/title edit controls.

7. Client Clarification Questions (`brief.questions`):
   - Grouped or filterable by `priority_tier`:
     - P1 — Critical scope, deadline, budget, and blockers
     - P2 — Feature details, content responsibility, revisions
     - P3 — Design preferences and lower-impact polish
   - Each card shows `id`, `related_id`, `priority_category`, `question`, `reason`, and `expected_impact`, with inline edit support.

8. Original Source Text Evidence Viewer (`SourceTextViewer`):
   - Renders `brief.source_text` verbatim (immutable — never editable!).
   - Highlights the currently active evidence range using zero-based, end-exclusive indices: `source_text.slice(start_offset, end_offset)`.
   - Displays a short honest note: "Verification checks exact textual grounding and character offsets, not full semantic entailment."
   - Handles null/unverified offsets gracefully with an informative banner instead of crashing.

9. Inline Editing Controls:
   - Reusable `InlineEditableText` component (click to edit, Save/Cancel, keyboard Enter/Escape support) wired to `onUpdateBrief` callback.
   - Clearly indicate `human_edited` items with a subtle badge.

10. Approve & Export Controls:
    - "Approve Brief" button (disabled or showing approved timestamp once `status === "approved"`).
    - Export dropdown/buttons for Markdown (`.md`) and JSON (`.json`).

EXPECTED COMPONENT INTERFACES:
- `RequestInputForm`: `{ onSubmit: (payload: GenerateBriefRequest) => void | Promise<void>; isSubmitting: boolean; error: string | null; maxChars?: number }`
- `BriefWorkspace`: `{ brief: BriefResponse; onUpdateBrief: (patch: UpdateBriefRequest) => void | Promise<void>; onApprove: () => void | Promise<void>; onExport: (format: "md" | "json") => void; isSaving?: boolean; isApproving?: boolean; error?: string | null }`
- `SourceTextViewer`: `{ sourceText: string; activeEvidence: EvidenceRecord | null; activeLabel?: string | null }`
- `RequirementSection`: `{ title: string; category: "CONFIRMED" | "UNCLEAR" | "NEEDS_REVIEW"; items: RequirementItem[]; onSelectEvidence: (evidence: EvidenceRecord, label: string) => void; onUpdateItem: (updated: RequirementItem) => void }`
- `MissingInfoSection`: `{ items: MissingInfoItem[]; onUpdateItem: (updated: MissingInfoItem) => void }`
- `CuesSection`: `{ cues: ProjectCues; onSelectEvidence: (evidence: EvidenceRecord, label: string) => void }`
- `DeliverablesChecklist`: `{ items: DeliverableItem[]; onUpdateItem: (updated: DeliverableItem) => void }`
- `QuestionsSection`: `{ items: ClarificationQuestion[]; onUpdateItem: (updated: ClarificationQuestion) => void }`

USE THESE EXACT TYPES (from `frontend/src/lib/types.ts`):

export type BriefStatus = "draft" | "approved";
export type RequirementCategory = "CONFIRMED" | "UNCLEAR" | "NEEDS_REVIEW";
export type VerificationStatus = "VERIFIED" | "OFFSET_CORRECTED" | "UNVERIFIED_QUOTE" | "INVALID_OFFSETS" | "AMBIGUOUS_MATCH" | "HUMAN_REVIEWED";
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
```
