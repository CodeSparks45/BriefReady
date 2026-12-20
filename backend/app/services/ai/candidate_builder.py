"""Builds a verified frozen v1.0.0 BriefResponse from unverified AI candidates.

Every quote passes through Phase 2 `verifier.py`. AI providers can NEVER
self-certify VERIFIED evidence, CONFIRMED requirements, offsets, or hashes.
"""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Optional
from uuid import UUID, uuid4

from app.schemas.brief import (
    SCHEMA_VERSION,
    BriefResponse,
    BriefStatus,
    ClarificationQuestion,
    CueItem,
    DeliverableItem,
    DeliverableStatus,
    EvidenceRecord,
    MissingInfoItem,
    ProjectCues,
    ProjectOverview,
    ProviderMetadata,
    RequirementCategory,
    RequirementItem,
    VerificationStatus,
    VerificationSummary,
)
from app.services.ai.base import CandidateBriefExtraction
from app.services.brief_generator import parse_numeric_amount
from app.services.verifier import (
    CandidateEvidence,
    VerificationResult,
    compute_source_sha256,
    verify_evidence_item,
    verify_requirement_evidence,
)

import re

_CURRENCY_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("INR", re.compile(r"(?:₹|\brs\.?|\binr\b)", re.IGNORECASE)),
    ("USD", re.compile(r"(?:\$|\busd\b)", re.IGNORECASE)),
    ("EUR", re.compile(r"(?:€|\beur\b)", re.IGNORECASE)),
)


def _extract_currency_code(text: str) -> Optional[str]:
    for code, pattern in _CURRENCY_PATTERNS:
        if pattern.search(text):
            return code
    return None


def _collapse_ws_lower(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip()).lower()


def _cue_value_supported_by_quote(
    cue_type_value: str,
    extracted_value: str,
    evidence_quote: str,
) -> tuple[bool, Optional[str]]:
    """Deterministically verify that a cue's extracted value is supported by its quote."""
    norm_val = _collapse_ws_lower(extracted_value)
    norm_quote = _collapse_ws_lower(evidence_quote)

    if cue_type_value == "budget":
        val_num = parse_numeric_amount(extracted_value)
        quote_num = parse_numeric_amount(evidence_quote)
        val_cur = _extract_currency_code(extracted_value)
        quote_cur = _extract_currency_code(evidence_quote)

        if val_num is not None:
            if quote_num is None or abs(val_num - quote_num) > 1e-6:
                return (
                    False,
                    f"Extracted budget value '{extracted_value}' does not match numeric amount in evidence quote.",
                )
            if val_cur is not None and quote_cur != val_cur:
                return (
                    False,
                    f"Extracted budget currency '{val_cur}' is not supported by evidence quote.",
                )
            return True, None

        if norm_val and norm_val in norm_quote:
            return True, None
        return (
            False,
            f"Extracted budget value '{extracted_value}' was not found verbatim in evidence quote.",
        )

    # Deadline cue: require exact normalized substring match (protects day, month, and phrasing)
    if norm_val and norm_val in norm_quote:
        return True, None
    return (
        False,
        f"Extracted deadline value '{extracted_value}' was not found verbatim in evidence quote.",
    )


def build_verified_brief_from_candidates(
    *,
    source_text: str,
    extraction: CandidateBriefExtraction,
    provider_name: str,
    model_name: Optional[str],
    title: Optional[str] = None,
    brief_id: Optional[UUID] = None,
    now: Optional[datetime] = None,
) -> tuple[BriefResponse, int]:
    """Verify all candidate evidence against `source_text` and validate `BriefResponse`.

    Returns:
        (validated_brief_response, downgraded_requirement_count)
    """
    timestamp = now or datetime.now(timezone.utc)
    source_sha256 = compute_source_sha256(source_text)

    requirements: list[RequirementItem] = []
    req_index_to_code: dict[int, str] = {}
    all_ev_results: list[VerificationResult] = []
    downgraded_count = 0

    confirmed_idx = 0
    unclear_idx = 0
    review_idx = 0

    for idx, cand in enumerate(extraction.requirements):
        # Always pass offsets as None so Python deterministically verifies/locates exact spans.
        ev_candidates = [
            CandidateEvidence(quote=q, start_offset=None, end_offset=None)
            for q in cand.evidence_quotes
        ]
        outcome = verify_requirement_evidence(
            source_text,
            cand.proposed_category,
            ev_candidates,
        )
        all_ev_results.extend(outcome.evidence_results)

        effective = outcome.effective_category
        unclear_reason = cand.unclear_reason
        clarification_needed = cand.clarification_needed

        if outcome.downgraded:
            downgraded_count += 1
            unclear_reason = outcome.downgrade_reason or unclear_reason
            clarification_needed = (
                clarification_needed
                or "Review the evidence quote and context before confirming."
            )
        elif effective == RequirementCategory.CONFIRMED:
            # AI-derived candidates NEVER auto-promote to CONFIRMED because exact
            # quote matching does not establish semantic entailment.
            effective = RequirementCategory.NEEDS_REVIEW
            downgraded_count += 1
            unclear_reason = (
                "Evidence quote passed textual verification, but AI-extracted requirements "
                "default to NEEDS_REVIEW because exact quote matching does not prove semantic entailment."
            )
            clarification_needed = (
                clarification_needed
                or "Confirm that the source quote semantically supports this requirement."
            )

        if effective == RequirementCategory.CONFIRMED:
            confirmed_idx += 1
            req_code = f"REQ-{confirmed_idx:03d}"
        elif effective == RequirementCategory.UNCLEAR:
            unclear_idx += 1
            req_code = f"UNC-{unclear_idx:03d}"
        else:
            review_idx += 1
            req_code = f"REV-{review_idx:03d}"

        req_index_to_code[idx] = req_code
        ev_records: list[EvidenceRecord] = [
            ev.to_evidence_record() for ev in outcome.evidence_results
        ]

        requirements.append(
            RequirementItem(
                id=uuid4(),
                req_code=req_code,
                category=effective,
                description=cand.description,
                unclear_reason=unclear_reason,
                clarification_needed=clarification_needed,
                evidence=ev_records,
                human_edited=False,
                sort_order=len(requirements),
            )
        )

    # Verify all cues deterministically (textual span, warnings, and value support)
    deadline_cues: list[CueItem] = []
    budget_cues: list[CueItem] = []
    for cue in extraction.cues:
        ver = verify_evidence_item(source_text, cue.evidence_quote, None, None)
        all_ev_results.append(ver)
        value_ok, value_note = _cue_value_supported_by_quote(
            cue.cue_type.value,
            cue.extracted_value,
            cue.evidence_quote,
        )
        is_ambig = (
            cue.is_ambiguous
            or (not ver.is_textually_verified)
            or bool(ver.warnings)
            or (not value_ok)
        )
        note_parts: list[str] = []
        if cue.note:
            note_parts.append(cue.note)
        if not ver.is_textually_verified:
            note_parts.append(
                "Evidence quote could not be verified verbatim; treat cue as unverified."
            )
        if ver.warnings:
            warning_codes = ", ".join(sorted({w.code for w in ver.warnings}))
            note_parts.append(
                f"Context review warning(s) detected ({warning_codes}); cue marked ambiguous."
            )
        if not value_ok and value_note:
            note_parts.append(value_note)
        note = " ".join(note_parts) if note_parts else None

        if cue.cue_type.value == "deadline":
            deadline_cues.append(
                CueItem(
                    id=f"DUE-{len(deadline_cues) + 1:03d}",
                    cue_type=cue.cue_type,
                    extracted_value=cue.extracted_value,
                    is_ambiguous=is_ambig,
                    note=note,
                    evidence=[ver.to_evidence_record()],
                )
            )
        else:
            budget_cues.append(
                CueItem(
                    id=f"BUD-{len(budget_cues) + 1:03d}",
                    cue_type=cue.cue_type,
                    extracted_value=cue.extracted_value,
                    is_ambiguous=is_ambig,
                    note=note,
                    evidence=[ver.to_evidence_record()],
                )
            )

    missing_info = [
        MissingInfoItem(
            id=f"MIS-{i + 1:03d}",
            category=m.category,
            description=m.description,
            why_it_matters=m.why_it_matters,
            consequence=m.consequence,
            human_edited=False,
        )
        for i, m in enumerate(extraction.missing_info)
    ]

    # Map deliverable references and prevent unverified reqs from producing confirmed deliverables
    req_category_by_code = {r.req_code: r.category for r in requirements}
    deliverables: list[DeliverableItem] = []
    for i, d in enumerate(extraction.deliverables):
        codes = [
            req_index_to_code[idx]
            for idx in d.related_requirement_indices
            if idx in req_index_to_code
        ]
        # Downgrade deliverable status if any linked requirement is not CONFIRMED
        status = d.status
        if status == DeliverableStatus.CONFIRMED and (
            not codes
            or any(req_category_by_code.get(c) != RequirementCategory.CONFIRMED for c in codes)
        ):
            status = DeliverableStatus.REQUIRES_APPROVAL

        deliverables.append(
            DeliverableItem(
                id=f"DEL-{i + 1:03d}",
                title=d.title,
                status=status,
                note=d.note,
                related_req_codes=codes,
                human_edited=False,
            )
        )

    questions = [
        ClarificationQuestion(
            id=f"Q-{i + 1:03d}",
            related_id=(
                req_index_to_code.get(q.related_requirement_index)
                if q.related_requirement_index is not None
                else None
            ),
            priority_tier=q.priority_tier,
            priority_category=q.priority_category,
            question=q.question,
            reason=q.reason,
            expected_impact=q.expected_impact,
            human_edited=False,
        )
        for i, q in enumerate(extraction.questions)
    ]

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

    summary = VerificationSummary(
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

    overview = ProjectOverview(
        project_name=extraction.overview.project_name
        or (title.strip() if title and title.strip() else None),
        purpose=extraction.overview.purpose,
        intended_users=extraction.overview.intended_users,
        summary=extraction.overview.summary,
    )

    validated = BriefResponse.model_validate(
        {
            "id": brief_id or uuid4(),
            "title": title.strip() if title and title.strip() else None,
            "status": BriefStatus.DRAFT,
            "source_text": source_text,
            "source_sha256": source_sha256,
            "overview": overview,
            "requirements": requirements,
            "missing_info": missing_info,
            "cues": ProjectCues(deadline_cues=deadline_cues, budget_cues=budget_cues),
            "deliverables": deliverables,
            "questions": questions,
            "verification_summary": summary,
            "provider_metadata": ProviderMetadata(
                provider_name=provider_name,
                model_name=model_name,
                schema_version=SCHEMA_VERSION,
            ),
            "created_at": timestamp,
            "updated_at": timestamp,
            "approved_at": None,
        }
    )
    return validated, downgraded_count
