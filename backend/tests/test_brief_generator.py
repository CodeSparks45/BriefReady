"""Comprehensive pytest suite for BriefReady Phase 3 deterministic brief generator."""

from __future__ import annotations

import hashlib
import json
import pathlib
import sys
from datetime import datetime, timezone
from uuid import UUID

import pytest

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
REPO_ROOT = BACKEND_ROOT.parent
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.brief import (  # noqa: E402
    BriefResponse,
    BriefStatus,
    PriorityTier,
    RequirementCategory,
    VerificationStatus,
)
from app.services.brief_generator import (  # noqa: E402
    MAX_SOURCE_CHARS,
    generate_initial_brief,
    segment_source_text,
)

SCHEMA_PATH = REPO_ROOT / "docs" / "brief-response.schema.json"
FIXED_TIME = datetime(2026, 12, 20, 12, 0, 0, tzinfo=timezone.utc)
FIXED_ID = UUID("aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa")

BAKERY_REQUEST = (
    "Need a modern website for my bakery. Keep it simple. "
    "It should have a menu and an order page. Budget around 30k. "
    "Need it ASAP. I will send the logo later."
)

BAKERY_FOLLOWUP = (
    "Actually, no online payments. Customers should order through WhatsApp. "
    "Budget can go up to 40k if delivery tracking is included."
)

UNRELATED_REQUESTS = {
    "clinic": (
        "Want a clean website for our dental clinic where patients can browse services "
        "and book appointments online. Budget ₹45,000. Need it within 4 weeks."
    ),
    "student_app": (
        "Build a student management application for our college. Teachers should manage "
        "attendance and students should view grades."
    ),
    "portfolio": (
        "Create a portfolio website showcasing my photography work and a contact form."
    ),
    "ecommerce": (
        "We need an e-commerce store where customers can search products and add items "
        "to a cart. Hosting and deployment are on AWS. We allow 2 revision rounds."
    ),
}


def _assert_all_verified_offsets_exact(brief: BriefResponse) -> None:
    """Every VERIFIED / OFFSET_CORRECTED evidence record must slice source_text verbatim."""
    source = brief.source_text
    for req in brief.requirements:
        for ev in req.evidence:
            if ev.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.OFFSET_CORRECTED,
            }:
                assert ev.start_offset is not None and ev.end_offset is not None
                assert source[ev.start_offset : ev.end_offset] == ev.quote
        if req.category == RequirementCategory.CONFIRMED:
            assert any(
                ev.verification_status
                in {VerificationStatus.VERIFIED, VerificationStatus.OFFSET_CORRECTED}
                for ev in req.evidence
            )
    for cue in brief.cues.deadline_cues + brief.cues.budget_cues:
        for ev in cue.evidence:
            if ev.verification_status in {
                VerificationStatus.VERIFIED,
                VerificationStatus.OFFSET_CORRECTED,
            }:
                assert ev.start_offset is not None and ev.end_offset is not None
                assert source[ev.start_offset : ev.end_offset] == ev.quote


def _assert_matches_json_schema(brief: BriefResponse) -> None:
    payload = json.loads(brief.model_dump_json())
    schema = json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))
    try:
        import jsonschema  # type: ignore[import-untyped]
    except ImportError:
        # Lightweight structural fallback if jsonschema package is not installed
        assert set(payload.keys()) == set(schema["required"])
        assert set(payload.keys()) <= set(schema["properties"].keys())
        return
    jsonschema.validate(instance=payload, schema=schema)


class TestContractAndIntegrity:
    def test_bakery_canonical_conforms_to_contract_and_preserves_source(self) -> None:
        brief = generate_initial_brief(
            BAKERY_REQUEST,
            title="Bakery Website",
            brief_id=FIXED_ID,
            now=FIXED_TIME,
        )
        assert isinstance(brief, BriefResponse)
        assert brief.status == BriefStatus.DRAFT
        assert brief.source_text == BAKERY_REQUEST
        assert (
            brief.source_sha256
            == hashlib.sha256(BAKERY_REQUEST.encode("utf-8")).hexdigest()
        )
        assert brief.provider_metadata.provider_name == "rules-engine"
        assert brief.provider_metadata.model_name is None
        _assert_all_verified_offsets_exact(brief)
        _assert_matches_json_schema(brief)

    def test_bakery_cues_unclear_and_missing_honest(self) -> None:
        brief = generate_initial_brief(BAKERY_REQUEST, brief_id=FIXED_ID, now=FIXED_TIME)

        # Budget cue extracted and flagged ambiguous (no currency, "around")
        assert len(brief.cues.budget_cues) == 1
        b_cue = brief.cues.budget_cues[0]
        assert "30k" in b_cue.extracted_value.lower()
        assert b_cue.is_ambiguous is True

        # Deadline cue extracted as ASAP and flagged ambiguous (never turned into a date)
        assert len(brief.cues.deadline_cues) == 1
        d_cue = brief.cues.deadline_cues[0]
        assert d_cue.extracted_value.upper() == "ASAP"
        assert d_cue.is_ambiguous is True

        # "modern" and "simple" must NOT be CONFIRMED
        for req in brief.requirements:
            if "modern" in req.description.lower() or "simple" in req.description.lower():
                assert req.category != RequirementCategory.CONFIRMED

        # Logo later must NOT be CONFIRMED
        logo_reqs = [r for r in brief.requirements if "logo" in r.description.lower()]
        assert logo_reqs
        assert logo_reqs[0].category != RequirementCategory.CONFIRMED

        # Missing info includes Hosting, Revisions, Acceptance Criteria, Content Deadlines
        missing_cats = {m.category for m in brief.missing_info}
        assert "Hosting & Deployment" in missing_cats
        assert "Revisions Policy" in missing_cats
        assert "Acceptance Criteria" in missing_cats
        assert "Content & Asset Deadlines" in missing_cats

        # Priority tiers P1, P2, P3 all used meaningfully
        tiers = {q.priority_tier for q in brief.questions}
        assert PriorityTier.P1 in tiers
        assert PriorityTier.P2 in tiers
        assert PriorityTier.P3 in tiers

        # Never fabricate unrequested online payment requirement
        assert not any(
            "credit card" in r.description.lower() or "stripe" in r.description.lower()
            for r in brief.requirements
        )

    def test_deterministic_output_across_repeated_runs(self) -> None:
        b1 = generate_initial_brief(BAKERY_REQUEST, brief_id=FIXED_ID, now=FIXED_TIME)
        b2 = generate_initial_brief(BAKERY_REQUEST, brief_id=FIXED_ID, now=FIXED_TIME)
        assert b1.source_sha256 == b2.source_sha256
        assert b1.verification_summary == b2.verification_summary
        assert [r.category for r in b1.requirements] == [r.category for r in b2.requirements]
        assert [r.description for r in b1.requirements] == [r.description for r in b2.requirements]


class TestGeneralizationAcrossDomains:
    @pytest.mark.parametrize("domain,text", list(UNRELATED_REQUESTS.items()))
    def test_unrelated_project_types_work_without_bakery_hardcoding(
        self, domain: str, text: str
    ) -> None:
        brief = generate_initial_brief(text, title=domain, brief_id=FIXED_ID, now=FIXED_TIME)
        assert brief.source_text == text
        assert brief.source_sha256 == hashlib.sha256(text.encode("utf-8")).hexdigest()
        assert len(brief.requirements) >= 1
        assert "bakery" not in brief.overview.summary.lower()
        assert "bakery" not in " ".join(r.description.lower() for r in brief.requirements)
        _assert_all_verified_offsets_exact(brief)
        _assert_matches_json_schema(brief)

    def test_missing_budget_and_deadline_detected_when_absent(self) -> None:
        brief = generate_initial_brief(
            UNRELATED_REQUESTS["portfolio"], brief_id=FIXED_ID, now=FIXED_TIME
        )
        assert brief.cues.budget_cues == []
        assert brief.cues.deadline_cues == []
        missing_cats = {m.category for m in brief.missing_info}
        assert "Budget" in missing_cats
        assert "Timeline & Deadline" in missing_cats

    def test_hosting_and_revisions_not_flagged_missing_when_mentioned(self) -> None:
        brief = generate_initial_brief(
            UNRELATED_REQUESTS["ecommerce"], brief_id=FIXED_ID, now=FIXED_TIME
        )
        missing_cats = {m.category for m in brief.missing_info}
        assert "Hosting & Deployment" not in missing_cats
        assert "Revisions Policy" not in missing_cats


class TestNegationConditionsAndContradictions:
    def test_followup_fixture_handles_negation_and_conditional_budget(self) -> None:
        brief = generate_initial_brief(BAKERY_FOLLOWUP, brief_id=FIXED_ID, now=FIXED_TIME)
        _assert_all_verified_offsets_exact(brief)
        _assert_matches_json_schema(brief)

        # Negation sentence must NOT be CONFIRMED
        no_pay = [r for r in brief.requirements if "no online payments" in r.description.lower()]
        assert no_pay
        assert no_pay[0].category == RequirementCategory.NEEDS_REVIEW

        # Conditional budget sentence must NOT be CONFIRMED unconditionally
        cond_budget = [r for r in brief.requirements if "40k" in r.description.lower()]
        assert cond_budget
        assert cond_budget[0].category != RequirementCategory.CONFIRMED

        # Budget cue must be flagged ambiguous/conditional
        assert len(brief.cues.budget_cues) == 1
        assert brief.cues.budget_cues[0].is_ambiguous is True
        assert "conditional" in (brief.cues.budget_cues[0].note or "").lower()

        # WhatsApp ordering is an affirmative requirement backed by its own exact span;
        # sentence-boundary clipping prevents the preceding sentence's "no" from bleeding in.
        wa = [r for r in brief.requirements if "whatsapp" in r.description.lower()]
        assert wa
        assert wa[0].category == RequirementCategory.CONFIRMED
        assert wa[0].evidence[0].verification_status == VerificationStatus.VERIFIED
        assert BAKERY_FOLLOWUP[wa[0].evidence[0].start_offset : wa[0].evidence[0].end_offset] == wa[0].evidence[0].quote

    def test_may_add_later_is_unclear_not_confirmed(self) -> None:
        brief = generate_initial_brief(
            "We may add delivery tracking later.", brief_id=FIXED_ID, now=FIXED_TIME
        )
        assert len(brief.requirements) == 1
        assert brief.requirements[0].category != RequirementCategory.CONFIRMED

    def test_contradictory_statements_flagged_needs_review(self) -> None:
        text = "Customers need online payment. Do not include online payment."
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        assert len(brief.requirements) == 2
        assert all(
            r.category == RequirementCategory.NEEDS_REVIEW for r in brief.requirements
        )
        _assert_all_verified_offsets_exact(brief)


class TestEdgeCasesAndValidation:
    @pytest.mark.parametrize("bad_input", ["", "   ", "\n\t\r\n"])
    def test_empty_and_whitespace_input_raises_value_error(self, bad_input: str) -> None:
        with pytest.raises(ValueError):
            generate_initial_brief(bad_input)

    def test_oversized_input_raises_value_error(self) -> None:
        with pytest.raises(ValueError):
            generate_initial_brief("a" * (MAX_SOURCE_CHARS + 1))

    def test_very_short_input_does_not_confirm_weak_quote(self) -> None:
        brief = generate_initial_brief("App", brief_id=FIXED_ID, now=FIXED_TIME)
        assert len(brief.requirements) == 1
        assert brief.requirements[0].category != RequirementCategory.CONFIRMED
        _assert_all_verified_offsets_exact(brief)

    def test_duplicate_phrases_deduplicated_with_all_evidence_preserved(self) -> None:
        text = "Build a bakery website. Build a bakery website."
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        assert len(brief.requirements) == 1
        req = brief.requirements[0]
        assert req.category == RequirementCategory.CONFIRMED
        spans = [(ev.start_offset, ev.end_offset) for ev in req.evidence]
        assert spans == [(0, 23), (24, 47)]
        assert len(brief.deliverables) == 1
        assert brief.deliverables[0].related_req_codes == [req.req_code]
        _assert_all_verified_offsets_exact(brief)

    def test_similar_but_distinct_requirements_not_merged(self) -> None:
        text = "Build a bakery website. Build a bakery mobile app."
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        assert len(brief.requirements) == 2
        assert len(brief.deliverables) == 2
        assert brief.deliverables[0].related_req_codes != brief.deliverables[1].related_req_codes
        _assert_all_verified_offsets_exact(brief)

    def test_unrelated_negation_does_not_downgrade_affirmative_sentence(self) -> None:
        text = "Do not add online payments. The website must include a menu."
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        menu_reqs = [r for r in brief.requirements if "menu" in r.description.lower()]
        pay_reqs = [r for r in brief.requirements if "online payments" in r.description.lower()]
        assert menu_reqs and menu_reqs[0].category == RequirementCategory.CONFIRMED
        assert pay_reqs and pay_reqs[0].category == RequirementCategory.NEEDS_REVIEW
        _assert_all_verified_offsets_exact(brief)

    def test_unicode_marathi_and_hindi_with_inr(self) -> None:
        text = (
            "माझ्या बेकरीसाठी एक वेबसाइट पाहिजे. "
            "Online menu आणि order page चाहिए. "
            "Budget ₹30,000."
        )
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        assert brief.source_text == text
        assert brief.source_sha256 == hashlib.sha256(text.encode("utf-8")).hexdigest()
        _assert_all_verified_offsets_exact(brief)
        _assert_matches_json_schema(brief)
        assert len(brief.cues.budget_cues) == 1
        assert "₹30,000" in brief.cues.budget_cues[0].extracted_value

    def test_emoji_and_crlf_source_preserved_exactly(self) -> None:
        text = "🎂 Need a bakery website.\r\nMenu page should be included."
        brief = generate_initial_brief(text, brief_id=FIXED_ID, now=FIXED_TIME)
        assert brief.source_text == text
        assert "\r\n" in brief.source_text
        _assert_all_verified_offsets_exact(brief)

    def test_segment_source_text_offsets_are_exact(self) -> None:
        for seg in segment_source_text(BAKERY_REQUEST):
            assert BAKERY_REQUEST[seg.start_offset : seg.end_offset] == seg.text
