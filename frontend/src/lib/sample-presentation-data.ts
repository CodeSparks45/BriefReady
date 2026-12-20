/**
 * TEMPORARY_PRESENTATION_DATA
 *
 * Phase 1 UI preview fixtures ONLY.
 * - Does NOT call Gemini or any backend API.
 * - Does NOT persist data to a database or localStorage.
 * - Will be replaced by live FastAPI integration in Phase 5.
 */

import type {
  BriefResponse,
  EvidenceRecord,
  RequirementItem,
  VerificationSummary,
} from "@/lib/types";

export const MAX_SOURCE_CHARS = 10000;

export const ROUND_1_BAKERY_SAMPLE =
  "Need a modern website for my bakery. Keep it simple. It should have a menu and an order page. Budget around 30k. Need it ASAP. I will send the logo later.";

export interface SamplePrompt {
  id: string;
  label: string;
  title: string;
  text: string;
}

export const SAMPLE_PROMPTS: SamplePrompt[] = [
  {
    id: "bakery-round-1",
    label: "Round 1 Bakery Request",
    title: "Bakery Website & Online Order Page",
    text: ROUND_1_BAKERY_SAMPLE,
  },
  {
    id: "clinic-booking",
    label: "Dental Clinic Booking",
    title: "Clinic Appointment Website",
    text: "Want a clean site for our dental clinic where patients can check services and book appointments online. Needs to load fast on phones and look trustworthy. Maybe WhatsApp reminders too. We can spend about 45k and want it live next month.",
  },
];

function exactSpan(
  sourceText: string,
  quote: string,
  status: "VERIFIED" | "OFFSET_CORRECTED" = "VERIFIED",
  note: string | null = null
): EvidenceRecord {
  const start = sourceText.indexOf(quote);
  if (start === -1) {
    return {
      quote,
      start_offset: null,
      end_offset: null,
      verification_status: "UNVERIFIED_QUOTE",
      verification_note: "Quote not found verbatim in source text.",
    };
  }
  return {
    quote,
    start_offset: start,
    end_offset: start + quote.length,
    verification_status: status,
    verification_note: note,
  };
}

export function computeVerificationSummary(
  requirements: RequirementItem[],
  missingCount: number
): VerificationSummary {
  let verifiedCount = 0;
  let offsetCorrectedCount = 0;
  let ambiguousCount = 0;
  let unverifiedCount = 0;

  for (const req of requirements) {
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
    total_requirements: requirements.length,
    confirmed_count: requirements.filter((r) => r.category === "CONFIRMED").length,
    unclear_count: requirements.filter((r) => r.category === "UNCLEAR").length,
    missing_count: missingCount,
    needs_review_count: requirements.filter((r) => r.category === "NEEDS_REVIEW")
      .length,
    verified_evidence_count: verifiedCount,
    offset_corrected_count: offsetCorrectedCount,
    downgraded_count: requirements.filter((r) => r.category === "NEEDS_REVIEW")
      .length,
    ambiguous_match_count: ambiguousCount,
    unverified_quote_count: unverifiedCount,
  };
}

export const PREVIEW_BRIEF_ID = "11111111-1111-4111-8111-111111111111";

export function buildBakeryPresentationBrief(
  overrideTitle?: string | null
): BriefResponse {
  const sourceText = ROUND_1_BAKERY_SAMPLE;
  const now = new Date().toISOString();

  const requirements: RequirementItem[] = [
    {
      id: "20000000-0000-4000-8000-000000000001",
      req_code: "REQ-001",
      category: "CONFIRMED",
      description: "Build a website for the client's bakery.",
      unclear_reason: null,
      clarification_needed: null,
      evidence: [
        exactSpan(sourceText, "website for my bakery"),
      ],
      human_edited: false,
      sort_order: 0,
    },
    {
      id: "20000000-0000-4000-8000-000000000002",
      req_code: "REQ-002",
      category: "CONFIRMED",
      description: "Include a menu section/page showing bakery offerings.",
      unclear_reason: null,
      clarification_needed: null,
      evidence: [
        exactSpan(
          sourceText,
          "a menu and an order page",
          "OFFSET_CORRECTED",
          "Exact verbatim quote verified; candidate offset adjusted deterministically."
        ),
      ],
      human_edited: false,
      sort_order: 1,
    },
    {
      id: "20000000-0000-4000-8000-000000000003",
      req_code: "REQ-003",
      category: "CONFIRMED",
      description: "Client plans to supply the logo asset at a later time.",
      unclear_reason: null,
      clarification_needed: null,
      evidence: [exactSpan(sourceText, "I will send the logo later.")],
      human_edited: false,
      sort_order: 2,
    },
    {
      id: "20000000-0000-4000-8000-000000000004",
      req_code: "UNC-001",
      category: "UNCLEAR",
      description: "Design style described only as 'modern' and 'simple'.",
      unclear_reason:
        "Subjective visual descriptors without reference sites, color preferences, or layout expectations.",
      clarification_needed:
        "Share 2–3 reference websites and define what 'simple' means for pages and navigation.",
      evidence: [
        exactSpan(sourceText, "modern website"),
        exactSpan(sourceText, "Keep it simple."),
      ],
      human_edited: false,
      sort_order: 3,
    },
    {
      id: "20000000-0000-4000-8000-000000000005",
      req_code: "UNC-002",
      category: "UNCLEAR",
      description: "Order page scope is unspecified.",
      unclear_reason:
        "Does not state whether ordering is an inquiry form, WhatsApp handoff, or full cart with online payment.",
      clarification_needed:
        "Confirm checkout flow, payment method, delivery/pickup rules, and order notifications.",
      evidence: [exactSpan(sourceText, "an order page")],
      human_edited: false,
      sort_order: 4,
    },
    {
      id: "20000000-0000-4000-8000-000000000006",
      req_code: "UNC-003",
      category: "UNCLEAR",
      description: "Delivery timeline stated as 'ASAP' without a target date.",
      unclear_reason:
        "'ASAP' provides no verifiable milestone, launch deadline, or penalty for delay.",
      clarification_needed: "Provide a concrete target launch date and review window.",
      evidence: [exactSpan(sourceText, "Need it ASAP.")],
      human_edited: false,
      sort_order: 5,
    },
    {
      id: "20000000-0000-4000-8000-000000000007",
      req_code: "REV-001",
      category: "NEEDS_REVIEW",
      description:
        "Candidate claim that online card payments must be integrated immediately.",
      unclear_reason:
        "Claim could not be grounded verbatim in the original client request and was downgraded for human review.",
      clarification_needed:
        "Verify with client whether online payment processing is actually requested.",
      evidence: [
        {
          quote: "customers must pay online by card",
          start_offset: null,
          end_offset: null,
          verification_status: "UNVERIFIED_QUOTE",
          verification_note:
            "Illustrative verification downgrade: quote not found in source text.",
        },
      ],
      human_edited: false,
      sort_order: 6,
    },
    {
      id: "20000000-0000-4000-8000-000000000008",
      req_code: "REV-002",
      category: "NEEDS_REVIEW",
      description:
        "Ambiguous duplicate-token example requiring explicit span selection.",
      unclear_reason:
        "Demonstrates how the Evidence Viewer surfaces AMBIGUOUS_MATCH instead of guessing an occurrence.",
      clarification_needed:
        "Confirm which exact clause in the source text this item refers to.",
      evidence: [
        {
          quote: "it",
          start_offset: null,
          end_offset: null,
          verification_status: "AMBIGUOUS_MATCH",
          verification_note:
            "Multiple exact matches found in source text; human span confirmation required.",
        },
      ],
      human_edited: false,
      sort_order: 7,
    },
  ];

  const missingInfo = [
    {
      id: "MIS-001",
      category: "Hosting & Domain",
      description: "No domain, hosting provider, or deployment ownership specified.",
      why_it_matters:
        "Affects ongoing operating cost, SSL setup, and who controls production access.",
      consequence: "Launch can stall waiting for DNS/hosting credentials or unplanned fees.",
      human_edited: false,
    },
    {
      id: "MIS-002",
      category: "Revisions Policy",
      description: "Number of included design and content revision rounds is missing.",
      why_it_matters: "Sets clear boundaries on project effort under a fixed budget.",
      consequence: "High risk of endless tweaks and schedule slippage.",
      human_edited: false,
    },
    {
      id: "MIS-003",
      category: "Acceptance Criteria",
      description: "No definition of what constitutes a completed, accepted website.",
      why_it_matters: "Aligns both sides on sign-off before final delivery and payment.",
      consequence: "Disputes over whether the deliverable is 'done' at handoff.",
      human_edited: false,
    },
    {
      id: "MIS-004",
      category: "Content Deadlines",
      description:
        "No delivery date for menu items, prices, product photos, or the promised logo.",
      why_it_matters: "Development and final QA depend on real bakery content.",
      consequence: "ASAP launch cannot be met if client assets arrive late.",
      human_edited: false,
    },
  ];

  return {
    id: PREVIEW_BRIEF_ID,
    title: overrideTitle?.trim() || "Bakery Website & Online Order Page",
    status: "draft",
    source_text: sourceText,
    source_sha256:
      "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855",
    overview: {
      project_name: "Bakery Website",
      purpose:
        "Create a simple, modern website for a bakery featuring a menu and an order page.",
      intended_users: ["Bakery customers", "Bakery owner / staff"],
      summary:
        "The client requested a modern, simple bakery website with a menu and order page, roughly 30k budget, ASAP timeline, and logo to follow later. Order flow details, currency/fixity, hosting, revisions, acceptance criteria, and content deadlines still require clarification.",
    },
    requirements,
    missing_info: missingInfo,
    cues: {
      deadline_cues: [
        {
          id: "DUE-001",
          cue_type: "deadline",
          extracted_value: "ASAP",
          is_ambiguous: true,
          note: "No exact calendar date or launch milestone provided.",
          evidence: [exactSpan(sourceText, "Need it ASAP.")],
        },
      ],
      budget_cues: [
        {
          id: "BUD-001",
          cue_type: "budget",
          extracted_value: "around 30k",
          is_ambiguous: true,
          note: "Currency, tax inclusion, and fixed vs. flexible range are unspecified.",
          evidence: [exactSpan(sourceText, "Budget around 30k.")],
        },
      ],
    },
    deliverables: [
      {
        id: "DEL-001",
        title: "Bakery website design & responsive layout",
        status: "confirmed",
        note: "Style direction pending confirmation of 'modern' and 'simple'.",
        related_req_codes: ["REQ-001", "UNC-001"],
        human_edited: false,
      },
      {
        id: "DEL-002",
        title: "Menu page / catalog view",
        status: "confirmed",
        note: "Requires final menu items, pricing, and photos from client.",
        related_req_codes: ["REQ-002"],
        human_edited: false,
      },
      {
        id: "DEL-003",
        title: "Order page workflow",
        status: "requires_approval",
        note: "Approve whether this is an order request form, WhatsApp link, or paid checkout.",
        related_req_codes: ["UNC-002"],
        human_edited: false,
      },
      {
        id: "DEL-004",
        title: "Brand logo integration",
        status: "pending",
        note: "Blocked until client supplies the logo file.",
        related_req_codes: ["REQ-003"],
        human_edited: false,
      },
    ],
    questions: [
      {
        id: "Q-001",
        related_id: "UNC-002",
        priority_tier: "P1",
        priority_category: "Scope & Blockers",
        question:
          "How should the order page work: a simple order request form, WhatsApp handoff, or full cart with online payments?",
        reason: "Determines core architecture, security scope, and effort.",
        expected_impact: "Major impact on cost, timeline, and third-party setup.",
        human_edited: false,
      },
      {
        id: "Q-002",
        related_id: "BUD-001",
        priority_tier: "P1",
        priority_category: "Budget",
        question:
          "Is the 'around 30k' budget in INR, inclusive of hosting/domain, and is it a hard cap or flexible?",
        reason: "Prevents building features that exceed client expectations.",
        expected_impact: "Directly bounds deliverable scope and payment terms.",
        human_edited: false,
      },
      {
        id: "Q-003",
        related_id: "DUE-001",
        priority_tier: "P1",
        priority_category: "Deadline",
        question:
          "What exact calendar date do you need the website live instead of 'ASAP'?",
        reason: "Enables realistic scheduling and review milestones.",
        expected_impact: "Determines MVP phasing and asset handoff deadlines.",
        human_edited: false,
      },
      {
        id: "Q-004",
        related_id: "MIS-004",
        priority_tier: "P2",
        priority_category: "Content Responsibility",
        question:
          "By when will you send the logo, menu list, prices, and bakery photos?",
        reason: "Content delays directly delay design finalization and launch.",
        expected_impact: "Prevents blocked development close to launch.",
        human_edited: false,
      },
      {
        id: "Q-005",
        related_id: "MIS-002",
        priority_tier: "P2",
        priority_category: "Revisions & Acceptance",
        question:
          "How many revision rounds should be included, and who signs off on final acceptance?",
        reason: "Protects timeline and budget from unbounded edits.",
        expected_impact: "Creates clear completion and handoff criteria.",
        human_edited: false,
      },
      {
        id: "Q-006",
        related_id: "UNC-001",
        priority_tier: "P3",
        priority_category: "Design Preferences",
        question:
          "Can you share 2–3 bakery websites you like so we align on 'modern' and 'simple'?",
        reason: "Reduces subjective guesswork during visual design.",
        expected_impact: "Faster design approval with fewer redesign loops.",
        human_edited: false,
      },
    ],
    verification_summary: computeVerificationSummary(
      requirements,
      missingInfo.length
    ),
    provider_metadata: {
      provider_name: "presentation-fixture",
      model_name: null,
      schema_version: "1.0.0",
    },
    created_at: now,
    updated_at: now,
    approved_at: null,
  };
}

export function buildGenericPresentationBrief(
  sourceText: string,
  title?: string | null
): BriefResponse {
  if (sourceText.trim() === ROUND_1_BAKERY_SAMPLE.trim()) {
    return buildBakeryPresentationBrief(title);
  }

  const trimmed = sourceText.trim();
  const sentences = trimmed
    .split(/(?<=[.!?])\s+/)
    .map((s) => s.trim())
    .filter(Boolean);
  const firstQuote = sentences[0] ?? trimmed.slice(0, Math.min(80, trimmed.length));
  const now = new Date().toISOString();

  const requirements: RequirementItem[] = [
    {
      id: "30000000-0000-4000-8000-000000000001",
      req_code: "REQ-001",
      category: "CONFIRMED",
      description:
        "Primary stated project request (preview fixture — real extraction runs in Phase 4).",
      unclear_reason: null,
      clarification_needed: null,
      evidence: [exactSpan(sourceText, firstQuote)],
      human_edited: false,
      sort_order: 0,
    },
    {
      id: "30000000-0000-4000-8000-000000000002",
      req_code: "REV-001",
      category: "NEEDS_REVIEW",
      description:
        "Full AI requirement extraction is not connected yet (Phase 1 UI preview).",
      unclear_reason:
        "Live Gemini extraction and backend verification are scheduled for Phases 2–5.",
      clarification_needed:
        "Run this request through the live backend once Phase 4/5 integration is complete.",
      evidence: [],
      human_edited: false,
      sort_order: 1,
    },
  ];

  const missingInfo = [
    {
      id: "MIS-001",
      category: "Timeline & Budget",
      description: "Target launch date and budget constraints need confirmation.",
      why_it_matters: "Defines realistic scope boundaries before implementation.",
      consequence: "Schedule and cost expectations may diverge.",
      human_edited: false,
    },
    {
      id: "MIS-002",
      category: "Acceptance Criteria",
      description: "Measurable sign-off criteria are not specified in this preview.",
      why_it_matters: "Clarifies what constitutes completion.",
      consequence: "Rework or disputes at project handoff.",
      human_edited: false,
    },
  ];

  return {
    id: PREVIEW_BRIEF_ID,
    title: title?.trim() || "Preview Project Brief",
    status: "draft",
    source_text: sourceText,
    source_sha256: "preview-not-computed-on-server".padEnd(64, "0"),
    overview: {
      project_name: title?.trim() || null,
      purpose:
        "Preview workspace generated from your entered text using the Phase 1 presentation fixture (no backend or Gemini call made).",
      intended_users: ["To be confirmed via live extraction"],
      summary:
        "This screen demonstrates the complete BriefReady workspace, source highlighting, inline editing, approval state, and export pipeline using temporary presentation data.",
    },
    requirements,
    missing_info: missingInfo,
    cues: { deadline_cues: [], budget_cues: [] },
    deliverables: [
      {
        id: "DEL-001",
        title: "Confirm core project scope with client",
        status: "requires_approval",
        note: "Pending live requirement extraction.",
        related_req_codes: ["REQ-001"],
        human_edited: false,
      },
    ],
    questions: [
      {
        id: "Q-001",
        related_id: "MIS-001",
        priority_tier: "P1",
        priority_category: "Scope & Constraints",
        question: "What are your target launch date, budget range, and must-have v1 features?",
        reason: "Establishes non-negotiable project boundaries.",
        expected_impact: "Directly governs scope and delivery plan.",
        human_edited: false,
      },
    ],
    verification_summary: computeVerificationSummary(
      requirements,
      missingInfo.length
    ),
    provider_metadata: {
      provider_name: "presentation-fixture",
      model_name: null,
      schema_version: "1.0.0",
    },
    created_at: now,
    updated_at: now,
    approved_at: null,
  };
}
