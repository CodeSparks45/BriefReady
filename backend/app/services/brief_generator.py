"""Deterministic, rules-based initial project brief generator (Phase 3).

Transforms an immutable client project request into a frozen v1.0.0
`BriefResponse` without any LLM, Gemini, database, or network dependency.

Every extracted requirement and cue passes through the Phase 2 deterministic
evidence verifier (`app.services.verifier`). Nothing is promoted to `CONFIRMED`
unless the verifier permits it.

Honesty boundary:
  This module uses transparent keyword and clause patterns. It does NOT perform
  semantic understanding, resolve arbitrary paraphrases, or invent missing
  business commitments (costs, dates, specs, or unrequested deliverables).
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from app.schemas.brief import (
    SCHEMA_VERSION,
    BriefResponse,
    BriefStatus,
    ClarificationQuestion,
    CueItem,
    CueType,
    DeliverableItem,
    DeliverableStatus,
    EvidenceRecord,
    MissingInfoItem,
    PriorityTier,
    ProjectCues,
    ProjectOverview,
    ProviderMetadata,
    RequirementCategory,
    RequirementItem,
    VerificationStatus,
    VerificationSummary,
)
from app.services.verifier import (
    CandidateEvidence,
    VerificationResult,
    compute_source_sha256,
    verify_evidence_item,
    verify_requirement_evidence,
)

MAX_SOURCE_CHARS = 10000

# Segment on sentence-ending punctuation (. ! ? Devanagari danda ।) or newlines
_SEGMENT_SPLIT_RE = re.compile(r"[^.!?\u0964\r\n]+(?:[.!?\u0964]+|$)")

_DEVANAGARI_DIGITS_MAP = str.maketrans("०१२३४५६७८९", "0123456789")


def parse_numeric_amount(raw_value: str) -> Optional[float]:
    """Safely extract numeric value from ASCII or Devanagari digits for internal use only.

    Never mutates the original source text or evidence quote.
    """
    ascii_digits = raw_value.translate(_DEVANAGARI_DIGITS_MAP)
    match = re.search(r"(\d+(?:,\d+)*(?:\.\d+)?)\s*(k|lakh|lakhs|lac|crore|m|thousand)?", ascii_digits, re.IGNORECASE)
    if not match:
        return None
    base = float(match.group(1).replace(",", ""))
    suffix = (match.group(2) or "").lower()
    multiplier = {
        "k": 1_000.0,
        "thousand": 1_000.0,
        "lakh": 100_000.0,
        "lakhs": 100_000.0,
        "lac": 100_000.0,
        "crore": 10_000_000.0,
        "m": 1_000_000.0,
    }.get(suffix, 1.0)
    return base * multiplier


# General cues (domain-agnostic; supports ASCII and Devanagari digits)
_DIGIT = r"[0-9\u0966-\u096F]"
_AMOUNT = rf"{_DIGIT}+(?:,{_DIGIT}+)*(?:[.,]{_DIGIT}+)?\s*(?:k|lakh|lakhs|lac|crore|m|thousand)?"
_CURRENCY_PREFIX = r"(?:₹|rs\.?|inr|\$|usd|€|eur)"

_BUDGET_RE = re.compile(
    r"(?:"
    rf"(?:budget|cost|price|spend|spending|payment|बजेट|खर्च)\s*"
    r"(?:(?:can|could|may|might)\s+)?(?:(?:go|be|reach|increase)\s+)?"
    r"(?:is|of|to|around|about|approx\.?|roughly|under|up\s+to|max|maximum)?\s*"
    rf"(?:{_CURRENCY_PREFIX}\s*{_AMOUNT}|{_DIGIT}+(?:,{_DIGIT}+)*(?:\.\d+)?\s*(?:k|lakh|lakhs|lac|crore|m|thousand))"
    r"|"
    rf"(?:budget|cost|price|spend|spending|बजेट|खर्च)\s*"
    r"(?:(?:can|could|may|might)\s+)?(?:(?:go|be|reach|increase)\s+)?"
    r"(?:is|of|to|around|about|approx\.?|roughly|under|up\s+to|max|maximum)?\s*"
    rf"{_AMOUNT}"
    r"|"
    rf"{_CURRENCY_PREFIX}\s*{_AMOUNT}"
    r")",
    re.IGNORECASE,
)

_DEADLINE_VAGUE_RE = re.compile(
    r"\b(?:asap|as soon as possible|urgent|urgently|immediately|right away|soon|quickly|jaldi)\b",
    re.IGNORECASE,
)

_MONTH_NAME = (
    r"(?:january|february|march|april|may|june|july|august|september|october|november|december|"
    r"jan|feb|mar|apr|jun|jul|aug|sep|sept|oct|nov|dec)"
)
_DATE_EXPR = (
    rf"(?:\d{{1,2}}[/-]\d{{1,2}}(?:[/-]\d{{2,4}})?"
    rf"|\d{{1,2}}\s+{_MONTH_NAME}(?:,?\s+\d{{4}})?"
    rf"|{_MONTH_NAME}\s+\d{{1,2}}(?:,?\s+\d{{4}})?"
    rf"|end\s+of\s+(?:the\s+)?(?:week|month|year))"
)

_DEADLINE_SPECIFIC_RE = re.compile(
    r"\b(?:"
    r"within\s+\d+\s+(?:day|days|week|weeks|month|months)"
    r"|in\s+\d+\s+(?:day|days|week|weeks|month|months)"
    rf"|(?:on\s+or\s+before|no\s+later\s+than|before|by)\s+{_DATE_EXPR}"
    r"|next\s+(?:week|month|quarter|year)"
    r"|this\s+(?:week|month)"
    r"|live\s+(?:by|in|next)\s+[\w\s]{1,20}"
    r")\b",
    re.IGNORECASE,
)

_NEGATION_RE = re.compile(
    r"\b(?:no|not|without|don['’]t|dont|never|cannot|can['’]t|exclude|excluding|nahi|nahin|mat)\b"
    r"|(?<!\w)(?:नहीं|मत)(?!\w)",
    re.IGNORECASE,
)

_CONDITIONAL_RE = re.compile(
    r"\b(?:maybe|might|possibly|probably|perhaps|if|unless|whether|optional|later|could|shayad)\b|\?",
    re.IGNORECASE,
)

_VAGUE_STYLE_RE = re.compile(
    r"\b(?:simple|modern|clean|nice|good|fast|easy|attractive|minimal|sleek|cool|trustworthy|"
    r"professional|scalable|user[- ]friendly|mobile[- ]friendly|work well on mobile|intuitive|polish)\b",
    re.IGNORECASE,
)

_APPROX_BUDGET_RE = re.compile(
    r"\b(?:around|about|approx\.?|approximately|roughly|up\s+to|maybe|max|under|budget\s+can\s+go)\b",
    re.IGNORECASE,
)

_CURRENCY_RE = re.compile(r"(?:₹|\brs\.?|\binr\b|\$|\busd\b|€|\beur\b)", re.IGNORECASE)

_EXPLICIT_INTENT_RE = re.compile(
    r"\b(?:need|needs|want|wants|should|must|require|requires|build|create|develop|make|design|"
    r"have|include|allow|enable|support|display|show|let|send|order|book|manage|track|browse|"
    r"sell|upload|list|search|filter|accept|chahiye|banana)\b"
    r"|(?<!\w)(?:चाहिए|बनाना)(?!\w)",
    re.IGNORECASE,
)

_HOSTING_MENTION_RE = re.compile(
    r"\b(?:host|hosting|domain|deploy|deployment|server|cloud|vercel|render|aws|netlify|vps)\b",
    re.IGNORECASE,
)

_ACCEPTANCE_MENTION_RE = re.compile(
    r"\b(?:acceptance|sign[- ]?off|definition of done|done criteria|qa criteria|approval criteria)\b",
    re.IGNORECASE,
)

_REVISIONS_MENTION_RE = re.compile(
    r"\b(?:revision|revisions|iteration|iterations|feedback rounds?)\b",
    re.IGNORECASE,
)

_CONTENT_LATER_RE = re.compile(
    r"\b(?:send|share|provide|give)\b.{0,30}\b(?:later|soon|afterwards)\b",
    re.IGNORECASE,
)

_CONTENT_OWNER_RE = re.compile(
    r"\b(?:content|copy|photos?|images?|logo|assets?)\b.{0,20}\b(?:ready|provided|included|supplied|send|attached)\b",
    re.IGNORECASE,
)

_AUTH_NEED_HINT_RE = re.compile(
    r"\b(?:order|book|appointment|account|login|admin|dashboard|student|patient|manage|payment|checkout|cart|role|user)\b",
    re.IGNORECASE,
)

_AUTH_SPECIFIED_RE = re.compile(
    r"\b(?:no login|without login|guest checkout|sso|oauth|role[- ]based|rbac|jwt|two[- ]factor|2fa)\b",
    re.IGNORECASE,
)

_DELIVERABLE_ACTION_RE = re.compile(
    r"\b(?:website|site|app|application|portal|platform|page|menu|dashboard|form|catalog|store|booking|tracker|tracking|integration)\b",
    re.IGNORECASE,
)

# Stopwords for lightweight cross-sentence contradiction topic overlap
_TOPIC_STOPWORDS = frozenset(
    {
        "the", "and", "for", "with", "that", "this", "from", "have", "should",
        "must", "need", "needs", "want", "wants", "will", "would", "could",
        "might", "maybe", "into", "about", "around", "your", "our", "their",
        "there", "here", "make", "keep", "build", "create", "website", "site",
        "page", "app", "application", "also", "actually", "please", "just",
        "later", "soon", "asap", "budget", "include", "included", "add",
        "not", "without", "dont", "never", "cannot", "cant", "nahi", "mat",
    }
)


@dataclass(frozen=True)
class SourceSegment:
    """Exact verbatim segment sliced from immutable `source_text`."""

    text: str
    start_offset: int
    end_offset: int


def segment_source_text(source_text: str) -> list[SourceSegment]:
    """Split source text into verbatim code-point segments without modifying it."""
    segments: list[SourceSegment] = []
    for match in _SEGMENT_SPLIT_RE.finditer(source_text):
        raw = match.group(0)
        left_trim = len(raw) - len(raw.lstrip())
        right_trim = len(raw) - len(raw.rstrip())
        start = match.start() + left_trim
        end = match.end() - right_trim
        if start >= end:
            continue
        text = source_text[start:end]
        segments.append(SourceSegment(text=text, start_offset=start, end_offset=end))
    return segments


def _dedup_key(text: str) -> str:
    """Conservative canonical key for exact-text deduplication only (no fuzzy matching)."""
    collapsed = re.sub(r"\s+", " ", text.strip()).casefold()
    return collapsed.rstrip(".!?\u0964")


def _extract_topic_tokens(text: str) -> set[str]:
    words = re.findall(r"[A-Za-z0-9]{4,}", text.lower())
    return {w for w in words if w not in _TOPIC_STOPWORDS}


def _has_budget_only_cue(text: str) -> bool:
    return bool(_BUDGET_RE.search(text)) and not bool(
        re.search(
            r"\b(?:website|site|app|application|menu|order|book|dashboard|portal|store|logo|design|track|tracking)\b",
            text,
            re.IGNORECASE,
        )
    )


def _has_deadline_only_cue(text: str) -> bool:
    return bool(_DEADLINE_VAGUE_RE.search(text) or _DEADLINE_SPECIFIC_RE.search(text)) and not bool(
        re.search(
            r"\b(?:website|site|app|application|menu|order|book|dashboard|portal|store|logo|design|track|tracking)\b",
            text,
            re.IGNORECASE,
        )
    )


def _infer_intended_users(source_text: str) -> list[str]:
    candidates = [
        ("customers", "Customers"),
        ("patients", "Patients"),
        ("students", "Students"),
        ("teachers", "Teachers"),
        ("admins", "Administrators"),
        ("staff", "Staff"),
        ("users", "Users"),
        ("visitors", "Visitors"),
        ("clients", "Clients"),
        ("buyers", "Buyers"),
        ("sellers", "Sellers"),
        ("recruiters", "Recruiters"),
    ]
    lower = source_text.lower()
    found: list[str] = []
    for token, label in candidates:
        if re.search(rf"\b{token}\b", lower):
            found.append(label)
    return found


def _extract_cues(source_text: str) -> tuple[ProjectCues, list[VerificationResult]]:
    budget_cues: list[CueItem] = []
    deadline_cues: list[CueItem] = []
    ev_results: list[VerificationResult] = []
    budget_idx = 0
    deadline_idx = 0

    for seg in segment_source_text(source_text):
        seg_conditional = bool(_CONDITIONAL_RE.search(seg.text))

        # Budget cues
        for bmatch in _BUDGET_RE.finditer(seg.text):
            budget_idx += 1
            raw_val = bmatch.group(0).strip()
            abs_start = seg.start_offset + bmatch.start()
            abs_end = abs_start + len(raw_val)
            ver = verify_evidence_item(source_text, raw_val, abs_start, abs_end)
            ev_results.append(ver)

            has_currency = bool(_CURRENCY_RE.search(raw_val))
            is_approx = bool(_APPROX_BUDGET_RE.search(seg.text))
            notes: list[str] = []
            if not has_currency:
                notes.append("Currency is not specified.")
            if is_approx:
                notes.append("Amount is phrased approximately rather than as a fixed cap.")
            if seg_conditional:
                notes.append("Budget appears conditional on surrounding clause — not an unconditional commitment.")

            budget_cues.append(
                CueItem(
                    id=f"BUD-{budget_idx:03d}",
                    cue_type=CueType.BUDGET,
                    extracted_value=raw_val,
                    is_ambiguous=(not has_currency) or is_approx or seg_conditional,
                    note=" ".join(notes) if notes else None,
                    evidence=[ver.to_evidence_record()],
                )
            )

        # Deadline cues (check vague first, then specific)
        seen_spans: set[tuple[int, int]] = set()
        for dmatch in _DEADLINE_VAGUE_RE.finditer(seg.text):
            raw_val = dmatch.group(0).strip()
            abs_start = seg.start_offset + dmatch.start()
            abs_end = abs_start + len(raw_val)
            seen_spans.add((abs_start, abs_end))
            deadline_idx += 1
            ver = verify_evidence_item(source_text, raw_val, abs_start, abs_end)
            ev_results.append(ver)
            deadline_cues.append(
                CueItem(
                    id=f"DUE-{deadline_idx:03d}",
                    cue_type=CueType.DEADLINE,
                    extracted_value=raw_val,
                    is_ambiguous=True,
                    note="Vague urgency cue; no specific calendar date provided.",
                    evidence=[ver.to_evidence_record()],
                )
            )

        for smatch in _DEADLINE_SPECIFIC_RE.finditer(seg.text):
            raw_val = smatch.group(0).strip()
            abs_start = seg.start_offset + smatch.start()
            abs_end = abs_start + len(raw_val)
            if any(not (abs_end <= s or abs_start >= e) for s, e in seen_spans):
                continue
            deadline_idx += 1
            ver = verify_evidence_item(source_text, raw_val, abs_start, abs_end)
            ev_results.append(ver)
            is_ambig = seg_conditional or bool(
                re.search(r"\b(?:next|this|end\s+of)\b", raw_val, re.IGNORECASE)
            )
            note = (
                "Relative or conditional timeframe; confirm an exact launch date."
                if is_ambig
                else None
            )
            deadline_cues.append(
                CueItem(
                    id=f"DUE-{deadline_idx:03d}",
                    cue_type=CueType.DEADLINE,
                    extracted_value=raw_val,
                    is_ambiguous=is_ambig,
                    note=note,
                    evidence=[ver.to_evidence_record()],
                )
            )

    return ProjectCues(deadline_cues=deadline_cues, budget_cues=budget_cues), ev_results


def _find_contradiction_indices(segments: list[SourceSegment]) -> dict[int, list[int]]:
    """Conservatively detect pairs of segments sharing topic keywords where one is negated."""
    conflicts: dict[int, list[int]] = {}
    topics = [_extract_topic_tokens(seg.text) for seg in segments]
    negated = [bool(_NEGATION_RE.search(seg.text)) for seg in segments]

    for i in range(len(segments)):
        for j in range(i + 1, len(segments)):
            if negated[i] == negated[j]:
                continue
            shared = topics[i] & topics[j]
            if shared:
                conflicts.setdefault(i, []).append(j)
                conflicts.setdefault(j, []).append(i)
    return conflicts


def _classify_requirements(
    source_text: str,
    segments: list[SourceSegment],
) -> tuple[list[RequirementItem], int, list[VerificationResult]]:
    requirements: list[RequirementItem] = []
    all_ev_results: list[VerificationResult] = []
    downgraded_count = 0

    conflicts = _find_contradiction_indices(segments)

    confirmed_idx = 0
    unclear_idx = 0
    review_idx = 0

    for idx, seg in enumerate(segments):
        has_negation = bool(_NEGATION_RE.search(seg.text))
        has_condition = bool(_CONDITIONAL_RE.search(seg.text))
        vague_hits = _VAGUE_STYLE_RE.findall(seg.text)
        has_vague = bool(vague_hits)
        has_budget = bool(_BUDGET_RE.search(seg.text))
        has_deadline = bool(_DEADLINE_VAGUE_RE.search(seg.text) or _DEADLINE_SPECIFIC_RE.search(seg.text))
        has_explicit_intent = bool(_EXPLICIT_INTENT_RE.search(seg.text))
        has_conflict = idx in conflicts

        # Skip pure standalone budget/deadline sentences from requirements?
        # Keep conditional budget sentences as UNCLEAR/NEEDS_REVIEW so conditions aren't lost!
        if (_has_budget_only_cue(seg.text) or _has_deadline_only_cue(seg.text)) and not has_condition and not has_negation:
            continue

        # Determine proposed category conservatively
        unclear_reason: Optional[str] = None
        clarification_needed: Optional[str] = None
        description = seg.text

        if has_conflict:
            proposed = RequirementCategory.NEEDS_REVIEW
            other_refs = ", ".join(f"statement #{c + 1}" for c in sorted(conflicts[idx]))
            unclear_reason = (
                f"Potential tension/contradiction detected with {other_refs} sharing topic terms. "
                "Human review is required instead of choosing one interpretation."
            )
            clarification_needed = "Confirm which statement governs the intended scope."
        elif has_negation:
            proposed = RequirementCategory.NEEDS_REVIEW
            unclear_reason = (
                "Statement contains negation or exclusion language; flagged for human review "
                "to prevent misinterpreting an exclusion as an active requirement."
            )
            clarification_needed = "Confirm exact exclusion boundary and any affected existing features."
        elif has_condition:
            proposed = RequirementCategory.UNCLEAR
            unclear_reason = (
                "Statement contains conditional or uncertain phrasing; it must not be treated "
                "as an unconditional commitment."
            )
            clarification_needed = "Confirm whether this item is in v1 scope and under what exact condition."
        elif has_vague:
            proposed = RequirementCategory.UNCLEAR
            unique_vague = ", ".join(dict.fromkeys(v.lower() for v in vague_hits))
            unclear_reason = (
                f"Contains subjective or underspecified descriptor(s): {unique_vague}."
            )
            clarification_needed = (
                "Provide concrete examples, reference links, or measurable criteria."
            )
        elif has_deadline and _DEADLINE_VAGUE_RE.search(seg.text):
            proposed = RequirementCategory.UNCLEAR
            unclear_reason = "Timeline cue is non-specific and provides no target date."
            clarification_needed = "Specify a target calendar date or milestone window."
        elif has_explicit_intent:
            proposed = RequirementCategory.CONFIRMED
        else:
            # Conservative fallback: do not drop text, do not guess it's CONFIRMED
            proposed = RequirementCategory.UNCLEAR
            unclear_reason = (
                "Statement did not match a high-confidence explicit requirement rule; "
                "preserved for clarification rather than assumed confirmed."
            )
            clarification_needed = "Confirm how this statement translates into a concrete requirement."

        # Always run through Phase 2 deterministic verifier
        outcome = verify_requirement_evidence(
            source_text,
            proposed,
            [
                CandidateEvidence(
                    quote=seg.text,
                    start_offset=seg.start_offset,
                    end_offset=seg.end_offset,
                )
            ],
        )
        all_ev_results.extend(outcome.evidence_results)

        effective = outcome.effective_category
        if outcome.downgraded:
            downgraded_count += 1
            unclear_reason = outcome.downgrade_reason or unclear_reason
            clarification_needed = (
                clarification_needed
                or "Review the evidence span and context cues before confirming."
            )

        evidence_records: list[EvidenceRecord] = [
            ev.to_evidence_record() for ev in outcome.evidence_results
        ]

        # Conservative exact-text deduplication preserving all exact evidence spans
        key = _dedup_key(description)
        existing_idx = next(
            (
                i
                for i, r in enumerate(requirements)
                if _dedup_key(r.description) == key and r.category == effective
            ),
            None,
        )
        if existing_idx is not None:
            existing = requirements[existing_idx]
            merged_evidence = list(existing.evidence)
            for ev in evidence_records:
                if (ev.quote, ev.start_offset, ev.end_offset) not in {
                    (e.quote, e.start_offset, e.end_offset) for e in merged_evidence
                }:
                    merged_evidence.append(ev)
            requirements[existing_idx] = existing.model_copy(
                update={"evidence": merged_evidence}
            )
            continue

        # Assign stable IDs matching effective category
        if effective == RequirementCategory.CONFIRMED:
            confirmed_idx += 1
            req_code = f"REQ-{confirmed_idx:03d}"
        elif effective == RequirementCategory.UNCLEAR:
            unclear_idx += 1
            req_code = f"UNC-{unclear_idx:03d}"
        else:
            review_idx += 1
            req_code = f"REV-{review_idx:03d}"

        requirements.append(
            RequirementItem(
                id=uuid4(),
                req_code=req_code,
                category=effective,
                description=description,
                unclear_reason=unclear_reason,
                clarification_needed=clarification_needed,
                evidence=evidence_records,
                human_edited=False,
                sort_order=len(requirements),
            )
        )

    return requirements, downgraded_count, all_ev_results


def _detect_missing_info(
    source_text: str,
    cues: ProjectCues,
) -> list[MissingInfoItem]:
    items: list[MissingInfoItem] = []

    def add(category: str, description: str, why: str, consequence: str) -> None:
        items.append(
            MissingInfoItem(
                id=f"MIS-{len(items) + 1:03d}",
                category=category,
                description=description,
                why_it_matters=why,
                consequence=consequence,
                human_edited=False,
            )
        )

    if not cues.budget_cues:
        add(
            "Budget",
            "No budget amount, range, or currency was stated in the request.",
            "Budget determines feasible technical scope and delivery approach.",
            "Proposal or implementation effort may not match client expectations.",
        )

    if not cues.deadline_cues:
        add(
            "Timeline & Deadline",
            "No launch date, milestone, or delivery timeframe was provided.",
            "Required to plan phasing, review windows, and resource allocation.",
            "Unrealistic schedule expectations or delayed sign-off.",
        )

    if not _HOSTING_MENTION_RE.search(source_text):
        add(
            "Hosting & Deployment",
            "No hosting provider, domain, or deployment ownership was specified.",
            "Affects recurring operating costs, SSL/DNS setup, and production control.",
            "Launch can stall waiting for credentials or unplanned hosting decisions.",
        )

    if not _REVISIONS_MENTION_RE.search(source_text):
        add(
            "Revisions Policy",
            "Number of included design or feature revision rounds is not specified.",
            "Sets clear scope boundaries during feedback and iteration.",
            "Risk of unbounded edits and schedule slippage.",
        )

    if not _ACCEPTANCE_MENTION_RE.search(source_text):
        add(
            "Acceptance Criteria",
            "No measurable sign-off or completion criteria were stated.",
            "Aligns both parties on what defines a completed deliverable.",
            "Disputes at handoff over whether requirements are finished.",
        )

    if _CONTENT_LATER_RE.search(source_text) or not _CONTENT_OWNER_RE.search(source_text):
        add(
            "Content & Asset Deadlines",
            "No delivery date specified for client-supplied copy, media, branding, or source data.",
            "Development and QA depend on finalized assets and content.",
            "Target launch dates cannot be met if client assets arrive late.",
        )

    if _AUTH_NEED_HINT_RE.search(source_text) and not _AUTH_SPECIFIED_RE.search(source_text):
        add(
            "Authentication & User Roles",
            "The request implies user/admin/operational flows without specifying login or role permissions.",
            "Determines security design, data isolation, and admin workflow scope.",
            "Major rework if authentication or roles are discovered mid-build.",
        )

    return items


def _build_deliverables(requirements: list[RequirementItem]) -> list[DeliverableItem]:
    """Generate deduplicated deliverable candidates strictly from grounded requirements."""
    deliverables: list[DeliverableItem] = []
    by_key: dict[str, int] = {}
    for req in requirements:
        # Only create deliverable candidates for statements referencing a concrete artifact/feature
        if not _DELIVERABLE_ACTION_RE.search(req.description):
            continue
        # Do not create a confirmed deliverable for negated/conflicted items
        if req.category in {RequirementCategory.NEEDS_REVIEW, RequirementCategory.UNCLEAR}:
            status = DeliverableStatus.REQUIRES_APPROVAL
            note = (
                "Flagged for human review before committing as a deliverable."
                if req.category == RequirementCategory.NEEDS_REVIEW
                else (req.clarification_needed or "Needs scope clarification before commitment.")
            )
        else:
            status = DeliverableStatus.CONFIRMED
            note = "Derived from verified client statement."

        key = _dedup_key(req.description)
        if key in by_key:
            idx = by_key[key]
            existing = deliverables[idx]
            codes = list(existing.related_req_codes)
            if req.req_code not in codes:
                codes.append(req.req_code)
            # Fail-closed status promotion if any linked item requires approval
            merged_status = (
                DeliverableStatus.REQUIRES_APPROVAL
                if DeliverableStatus.REQUIRES_APPROVAL in {existing.status, status}
                else existing.status
            )
            deliverables[idx] = existing.model_copy(
                update={"related_req_codes": codes, "status": merged_status}
            )
            continue

        by_key[key] = len(deliverables)
        deliverables.append(
            DeliverableItem(
                id=f"DEL-{len(deliverables) + 1:03d}",
                title=req.description,
                status=status,
                note=note,
                related_req_codes=[req.req_code],
                human_edited=False,
            )
        )
    return deliverables


def _build_questions(
    requirements: list[RequirementItem],
    cues: ProjectCues,
    missing_info: list[MissingInfoItem],
) -> list[ClarificationQuestion]:
    questions: list[ClarificationQuestion] = []

    def add(
        related_id: Optional[str],
        tier: PriorityTier,
        category: str,
        question: str,
        reason: str,
        impact: str,
    ) -> None:
        questions.append(
            ClarificationQuestion(
                id=f"Q-{len(questions) + 1:03d}",
                related_id=related_id,
                priority_tier=tier,
                priority_category=category,
                question=question,
                reason=reason,
                expected_impact=impact,
                human_edited=False,
            )
        )

    # P1: Ambiguous budget / deadline cues
    for b_cue in cues.budget_cues:
        if b_cue.is_ambiguous:
            add(
                b_cue.id,
                PriorityTier.P1,
                "Budget",
                f"Can you clarify the currency, fixity, and any conditions for '{b_cue.extracted_value}'?",
                b_cue.note or "Budget terms require precision before scoping.",
                "Bounds deliverable scope and prevents cost mismatch.",
            )

    for d_cue in cues.deadline_cues:
        if d_cue.is_ambiguous:
            add(
                d_cue.id,
                PriorityTier.P1,
                "Deadline",
                f"What exact calendar date should replace '{d_cue.extracted_value}'?",
                d_cue.note or "Timeline cue is non-specific.",
                "Establishes realistic delivery milestones and asset deadlines.",
            )

    # P1 / P3: Requirement-driven questions
    for req in requirements:
        if req.category == RequirementCategory.NEEDS_REVIEW:
            add(
                req.req_code,
                PriorityTier.P1,
                "Conflict / Review",
                req.clarification_needed
                or f"Please clarify the intended scope for: '{req.description}'.",
                req.unclear_reason or "Item requires human review.",
                "Prevents implementing excluded, contradictory, or unverified scope.",
            )
        elif req.category == RequirementCategory.UNCLEAR:
            is_style_only = bool(_VAGUE_STYLE_RE.search(req.description)) and not bool(
                _CONDITIONAL_RE.search(req.description)
            )
            add(
                req.req_code,
                PriorityTier.P3 if is_style_only else PriorityTier.P2,
                "Design Preferences" if is_style_only else "Scope Details",
                req.clarification_needed
                or f"Please add concrete details for: '{req.description}'.",
                req.unclear_reason or "Statement lacks actionable implementation detail.",
                "Faster design approval." if is_style_only else "Clarifies feature scope before build.",
            )

    # P1 / P2: Missing info questions
    for gap in missing_info:
        is_blocker = gap.category in {"Budget", "Timeline & Deadline", "Authentication & User Roles"}
        add(
            gap.id,
            PriorityTier.P1 if is_blocker else PriorityTier.P2,
            gap.category,
            f"Please confirm requirements for {gap.category.lower()}: {gap.description}",
            gap.why_it_matters,
            gap.consequence,
        )

    return questions


def _compute_summary(
    requirements: list[RequirementItem],
    missing_info: list[MissingInfoItem],
    all_ev_results: list[VerificationResult],
    downgraded_count: int,
) -> VerificationSummary:
    verified_count = sum(
        1 for r in all_ev_results if r.verification_status == VerificationStatus.VERIFIED
    )
    corrected_count = sum(
        1 for r in all_ev_results if r.verification_status == VerificationStatus.OFFSET_CORRECTED
    )
    ambiguous_count = sum(
        1 for r in all_ev_results if r.verification_status == VerificationStatus.AMBIGUOUS_MATCH
    )
    unverified_count = sum(
        1
        for r in all_ev_results
        if r.verification_status
        in {VerificationStatus.UNVERIFIED_QUOTE, VerificationStatus.INVALID_OFFSETS}
    )

    return VerificationSummary(
        total_requirements=len(requirements),
        confirmed_count=sum(1 for r in requirements if r.category == RequirementCategory.CONFIRMED),
        unclear_count=sum(1 for r in requirements if r.category == RequirementCategory.UNCLEAR),
        missing_count=len(missing_info),
        needs_review_count=sum(
            1 for r in requirements if r.category == RequirementCategory.NEEDS_REVIEW
        ),
        verified_evidence_count=verified_count,
        offset_corrected_count=corrected_count,
        downgraded_count=downgraded_count,
        ambiguous_match_count=ambiguous_count,
        unverified_quote_count=unverified_count,
    )


def generate_initial_brief(
    source_text: str,
    *,
    title: Optional[str] = None,
    brief_id: Optional[UUID] = None,
    now: Optional[datetime] = None,
) -> BriefResponse:
    """Generate a validated BriefResponse deterministically from raw `source_text`.

    Raises:
        ValueError: if `source_text` is not a string, empty/whitespace-only, or
            exceeds `MAX_SOURCE_CHARS`.
    """
    if not isinstance(source_text, str):
        raise ValueError("source_text must be a string.")
    if not source_text.strip():
        raise ValueError("source_text must not be empty or whitespace-only.")
    if len(source_text) > MAX_SOURCE_CHARS:
        raise ValueError(f"source_text exceeds maximum length of {MAX_SOURCE_CHARS} characters.")

    timestamp = now or datetime.now(timezone.utc)
    source_sha256 = compute_source_sha256(source_text)
    segments = segment_source_text(source_text)

    cues, cue_ev_results = _extract_cues(source_text)
    requirements, downgraded_count, req_ev_results = _classify_requirements(
        source_text, segments
    )
    missing_info = _detect_missing_info(source_text, cues)
    deliverables = _build_deliverables(requirements)
    questions = _build_questions(requirements, cues, missing_info)

    all_ev_results = req_ev_results + cue_ev_results
    summary = _compute_summary(
        requirements, missing_info, all_ev_results, downgraded_count
    )

    confirmed_n = summary.confirmed_count
    unclear_n = summary.unclear_count
    review_n = summary.needs_review_count
    missing_n = summary.missing_count

    first_segment = segments[0].text if segments else source_text.strip()
    overview = ProjectOverview(
        project_name=title.strip() if title and title.strip() else None,
        purpose=first_segment,
        intended_users=_infer_intended_users(source_text),
        summary=(
            f"Deterministic rules analysis extracted {summary.total_requirements} statement(s): "
            f"{confirmed_n} confirmed, {unclear_n} unclear, {review_n} needing review, "
            f"and identified {missing_n} missing information gap(s)."
        ),
    )

    return BriefResponse.model_validate(
        {
            "id": brief_id or uuid4(),
            "title": title.strip() if title and title.strip() else None,
            "status": BriefStatus.DRAFT,
            "source_text": source_text,
            "source_sha256": source_sha256,
            "overview": overview,
            "requirements": requirements,
            "missing_info": missing_info,
            "cues": cues,
            "deliverables": deliverables,
            "questions": questions,
            "verification_summary": summary,
            "provider_metadata": ProviderMetadata(
                provider_name="rules-engine",
                model_name=None,
                schema_version=SCHEMA_VERSION,
            ),
            "created_at": timestamp,
            "updated_at": timestamp,
            "approved_at": None,
        }
    )
