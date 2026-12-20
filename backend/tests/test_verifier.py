"""Comprehensive deterministic test suite for BriefReady Phase 2 evidence verifier."""

from __future__ import annotations

import hashlib
import pathlib
import sys
import uuid

import pytest

BACKEND_ROOT = pathlib.Path(__file__).resolve().parents[1]
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

from app.schemas.brief import (  # noqa: E402
    EvidenceRecord,
    RequirementCategory,
    RequirementItem,
    VerificationStatus,
)
from app.services.verifier import (  # noqa: E402
    CandidateEvidence,
    compute_source_sha256,
    detect_context_warnings,
    detect_weak_evidence,
    verify_evidence_batch,
    verify_evidence_item,
    verify_requirement_evidence,
    verify_source_sha256,
)

BAKERY_SOURCE = (
    "Need a modern website for my bakery. Keep it simple. "
    "It should have a menu and an order page. Budget around 30k. "
    "Need it ASAP. I will send the logo later."
)


class TestExactAndOffsetCorrection:
    @pytest.mark.parametrize(
        "quote",
        [
            "website for my bakery",
            "Keep it simple.",
            "a menu and an order page",
            "Budget around 30k.",
            "Need it ASAP.",
            "I will send the logo later.",
        ],
    )
    def test_exact_quote_and_offsets_verified(self, quote: str) -> None:
        start = BAKERY_SOURCE.index(quote)
        end = start + len(quote)
        result = verify_evidence_item(BAKERY_SOURCE, quote, start, end)

        assert result.verification_status == VerificationStatus.VERIFIED
        assert result.start_offset == start
        assert result.end_offset == end
        assert result.quote == quote
        assert BAKERY_SOURCE[result.start_offset : result.end_offset] == quote
        assert result.match_count == 1
        assert result.is_textually_verified is True

    @pytest.mark.parametrize(
        "bad_start,bad_end",
        [
            (0, 10),
            (5, 25),
            (None, None),
            (-5, 10),
            (30, 10),
            (0, 9999),
        ],
    )
    def test_unique_exact_quote_with_incorrect_offsets_corrected(
        self, bad_start: int | None, bad_end: int | None
    ) -> None:
        quote = "website for my bakery"
        expected_start = BAKERY_SOURCE.index(quote)
        expected_end = expected_start + len(quote)

        result = verify_evidence_item(BAKERY_SOURCE, quote, bad_start, bad_end)

        assert result.verification_status == VerificationStatus.OFFSET_CORRECTED
        assert result.start_offset == expected_start
        assert result.end_offset == expected_end
        assert result.quote == quote
        assert BAKERY_SOURCE[result.start_offset : result.end_offset] == quote
        assert result.is_textually_verified is True


class TestAmbiguousAndUnverified:
    def test_duplicate_quotation_marked_ambiguous(self) -> None:
        source = "Show a menu page and link to a menu page in the footer."
        result = verify_evidence_item(source, "menu page", 0, 5)

        assert result.verification_status == VerificationStatus.AMBIGUOUS_MATCH
        assert result.start_offset is None
        assert result.end_offset is None
        assert result.match_count == 2
        assert result.is_textually_verified is False

    def test_overlapping_duplicate_quotation_marked_ambiguous(self) -> None:
        result = verify_evidence_item("aaa", "aa", None, None)

        assert result.verification_status == VerificationStatus.AMBIGUOUS_MATCH
        assert result.match_count == 2
        assert result.start_offset is None
        assert result.end_offset is None

    def test_nonexistent_quotation_marked_unverified(self) -> None:
        result = verify_evidence_item(
            BAKERY_SOURCE, "customers must pay online by card", None, None
        )

        assert result.verification_status == VerificationStatus.UNVERIFIED_QUOTE
        assert result.start_offset is None
        assert result.end_offset is None
        assert result.match_count == 0
        assert result.is_textually_verified is False

    def test_empty_and_whitespace_quotation_rejected(self) -> None:
        for bad_quote in ("", "   ", "\n\t"):
            result = verify_evidence_item(BAKERY_SOURCE, bad_quote, 0, 1)
            assert result.verification_status == VerificationStatus.UNVERIFIED_QUOTE
            assert result.start_offset is None
            assert result.end_offset is None


class TestInvalidOffsetsAndMalformedInput:
    @pytest.mark.parametrize(
        "quote,start,end",
        [
            ("nonexistent text", -1, 5),
            ("nonexistent text", 10, 5),
            ("nonexistent text", 0, len(BAKERY_SOURCE) + 50),
            ("website for my bakery", 14, None),
            ("website for my bakery", None, 35),
            ("website for my bakery", "14", "35"),
            ("website for my bakery", True, 35),
            ("website for my bakery", 14.0, 35.0),
        ],
    )
    def test_invalid_offsets_never_crash(
        self, quote: str, start: object, end: object
    ) -> None:
        result = verify_evidence_item(BAKERY_SOURCE, quote, start, end)

        assert result.verification_status == VerificationStatus.INVALID_OFFSETS
        assert result.start_offset is None
        assert result.end_offset is None
        assert result.is_textually_verified is False

    def test_non_string_source_and_quote_handled_safely(self) -> None:
        r1 = verify_evidence_item(None, "hello", 0, 5)  # type: ignore[arg-type]
        r2 = verify_evidence_item(BAKERY_SOURCE, 12345, 0, 5)
        assert r1.verification_status == VerificationStatus.INVALID_OFFSETS
        assert r2.verification_status == VerificationStatus.UNVERIFIED_QUOTE


class TestWeakQuotesAndWordBoundaries:
    def test_very_short_quote_flagged_for_review(self) -> None:
        source = "Need an app for my gym."
        quote = "app"
        start = source.index(quote)
        end = start + len(quote)

        result = verify_evidence_item(source, quote, start, end)

        assert result.verification_status == VerificationStatus.VERIFIED
        codes = {w.code for w in result.warnings}
        assert "VERY_SHORT_QUOTE" in codes
        assert result.needs_human_review is True

    def test_mid_word_match_or_inside_for_flagged(self) -> None:
        source = "Website for my bakery."
        quote = "or"
        start = source.index(quote)
        end = start + len(quote)

        warnings = detect_weak_evidence(source, quote, start, end)
        codes = {w.code for w in warnings}
        assert "MID_WORD_MATCH" in codes
        assert "VERY_SHORT_QUOTE" in codes

    def test_mid_word_match_menu_inside_menus_flagged(self) -> None:
        source = "Display seasonal menus online."
        quote = "menu"
        start = source.index(quote)
        end = start + len(quote)

        warnings = detect_weak_evidence(source, quote, start, end)
        assert any(w.code == "MID_WORD_MATCH" for w in warnings)


class TestUnicodeAndNewlines:
    def test_emoji_before_evidence_uses_code_point_offsets(self) -> None:
        source = "🎂🍰 Need a bakery website with menu."
        quote = "bakery website"
        start = source.index(quote)
        end = start + len(quote)
        assert start == 10  # 2 emoji code points, not 4 UTF-16 code units

        result = verify_evidence_item(source, quote, start, end)
        assert result.verification_status == VerificationStatus.VERIFIED
        assert source[result.start_offset : result.end_offset] == quote

    def test_devanagari_quotation(self) -> None:
        source = "मुझे अपनी बेकरी के लिए एक आधुनिक वेबसाइट चाहिए।"
        quote = "आधुनिक वेबसाइट"
        start = source.index(quote)
        end = start + len(quote)

        result = verify_evidence_item(source, quote, start, end)
        assert result.verification_status == VerificationStatus.VERIFIED
        assert source[result.start_offset : result.end_offset] == quote

    def test_mixed_hindi_english_source(self) -> None:
        source = "Hamari bakery ke liye simple website chahiye with online menu और budget ₹30,000."
        quote = "online menu और budget ₹30,000"
        start = source.index(quote)
        end = start + len(quote)

        result = verify_evidence_item(source, quote, start, end)
        assert result.verification_status == VerificationStatus.VERIFIED
        assert source[result.start_offset : result.end_offset] == quote

    def test_non_ascii_punctuation(self) -> None:
        source = "Client says: “Make it clean — fast, simple, and mobile-ready.”"
        quote = "“Make it clean — fast, simple, and mobile-ready.”"
        start = source.index(quote)
        end = start + len(quote)

        result = verify_evidence_item(source, quote, start, end)
        assert result.verification_status == VerificationStatus.VERIFIED
        assert source[result.start_offset : result.end_offset] == quote

    def test_crlf_input_preserved_without_normalization(self) -> None:
        source = "Line one.\r\nNeed order page.\r\nBudget 30k."
        quote = "Need order page."
        start = source.index(quote)
        end = start + len(quote)

        result = verify_evidence_item(source, quote, start, end)
        assert result.verification_status == VerificationStatus.VERIFIED
        assert source[result.start_offset : result.end_offset] == quote
        assert "\r\n" in source

    def test_nfc_nfd_difference_not_silently_normalized(self) -> None:
        nfc_source = "Need a café ordering site."
        nfd_quote = "cafe\u0301 ordering"
        assert nfc_source != nfc_source.replace("café", "cafe\u0301")

        result = verify_evidence_item(nfc_source, nfd_quote, None, None)
        assert result.verification_status == VerificationStatus.UNVERIFIED_QUOTE
        assert result.start_offset is None
        assert "no silent normalization" in (result.verification_note or "").lower()


class TestContextWarnings:
    @pytest.mark.parametrize(
        "source,quote,expected_cue",
        [
            ("Please do not add online payment.", "online payment", "not"),
            ("Website without login required.", "login", "without"),
            ("Don't build a mobile app yet.", "mobile app", "Don't"),
            ("Online payment nahi chahiye abhi.", "Online payment", "nahi"),
            ("Admin panel mat banana.", "Admin panel", "mat"),
            ("अभी ऑनलाइन पेमेंट नहीं चाहिए।", "ऑनलाइन पेमेंट", "नहीं"),
        ],
    )
    def test_negation_cue_detection(
        self, source: str, quote: str, expected_cue: str
    ) -> None:
        start = source.index(quote)
        end = start + len(quote)
        warnings = detect_context_warnings(source, quote, start, end)
        neg_warnings = [w for w in warnings if w.code == "NEGATION_CUE"]

        assert neg_warnings, f"Expected NEGATION_CUE for: {source}"
        assert expected_cue.lower() in neg_warnings[0].cue.lower()

    @pytest.mark.parametrize(
        "source,quote",
        [
            ("Maybe we can add WhatsApp reminders later.", "WhatsApp reminders"),
            ("If budget allows, include blog posts.", "blog posts"),
            ("Should customers create an account?", "create an account"),
            ("Payment gateway might be needed.", "Payment gateway"),
        ],
    )
    def test_uncertainty_cue_detection(self, source: str, quote: str) -> None:
        start = source.index(quote)
        end = start + len(quote)
        warnings = detect_context_warnings(source, quote, start, end)
        assert any(w.code == "UNCERTAINTY_CUE" for w in warnings)

    def test_negation_prevents_silent_confirmed_promotion(self) -> None:
        source = "We do not need online payment for the bakery site."
        outcome = verify_requirement_evidence(
            source,
            RequirementCategory.CONFIRMED,
            [CandidateEvidence(quote="online payment")],
        )
        assert outcome.effective_category == RequirementCategory.NEEDS_REVIEW
        assert outcome.downgraded is True
        assert "NEGATION_CUE" in (outcome.downgrade_reason or "")

    @pytest.mark.parametrize(
        "source,affirmative_quote",
        [
            ("Do not add login. Build a bakery website.", "Build a bakery website."),
            ("Do not add online payments. The website must include a menu.", "The website must include a menu."),
            ("Actually, no online payments. Customers should order through WhatsApp.", "Customers should order through WhatsApp."),
            ("Do not add login! Build a bakery website.", "Build a bakery website."),
            ("Do not add login? Build a bakery website.", "Build a bakery website."),
            ("Do not add login। Build a bakery website.", "Build a bakery website."),
            ("Do not add login.\nBuild a bakery website.", "Build a bakery website."),
        ],
    )
    def test_sentence_boundary_prevents_negation_bleed(
        self, source: str, affirmative_quote: str
    ) -> None:
        start = source.index(affirmative_quote)
        end = start + len(affirmative_quote)
        warnings = detect_context_warnings(source, affirmative_quote, start, end)
        assert not any(w.code == "NEGATION_CUE" for w in warnings)

        outcome = verify_requirement_evidence(
            source,
            RequirementCategory.CONFIRMED,
            [CandidateEvidence(quote=affirmative_quote, start_offset=start, end_offset=end)],
        )
        assert outcome.effective_category == RequirementCategory.CONFIRMED
        assert outcome.downgraded is False

    @pytest.mark.parametrize(
        "source,quote",
        [
            ("The website must not include online payments.", "online payments"),
            ("Do not include authentication in the website.", "authentication"),
        ],
    )
    def test_same_sentence_negation_still_detected(self, source: str, quote: str) -> None:
        start = source.index(quote)
        end = start + len(quote)
        warnings = detect_context_warnings(source, quote, start, end)
        assert any(w.code == "NEGATION_CUE" for w in warnings)


class TestHashIntegrityAndImmutability:
    def test_source_hash_correct_and_unicode_safe(self) -> None:
        source = "🎂 बेकरी वेबसाइट — Budget ₹30,000\r\nLine 2."
        expected = hashlib.sha256(source.encode("utf-8")).hexdigest()

        assert compute_source_sha256(source) == expected
        check = verify_source_sha256(source, expected)
        assert check.is_valid is True
        assert check.computed_sha256 == expected

    def test_incorrect_and_missing_hash_rejected(self) -> None:
        wrong = "0" * 64
        r_wrong = verify_source_sha256(BAKERY_SOURCE, wrong)
        r_missing = verify_source_sha256(BAKERY_SOURCE, None)
        r_malformed = verify_source_sha256(BAKERY_SOURCE, "not-a-hash")

        assert r_wrong.is_valid is False
        assert r_missing.is_valid is False
        assert r_malformed.is_valid is False
        assert r_wrong.computed_sha256 == compute_source_sha256(BAKERY_SOURCE)

    def test_original_source_never_mutated(self) -> None:
        source = "  Keep spaces\r\n🎂 café  "
        snapshot = source
        before_hash = compute_source_sha256(source)

        verify_evidence_item(source, "Keep spaces", 0, 5)
        verify_evidence_item(source, "cafe\u0301", None, None)
        verify_source_sha256(source, "bad")

        assert source == snapshot
        assert compute_source_sha256(source) == before_hash


class TestRequirementGateAndBatchAndContract:
    def test_fabricated_quote_cannot_stay_confirmed(self) -> None:
        outcome = verify_requirement_evidence(
            BAKERY_SOURCE,
            RequirementCategory.CONFIRMED,
            [CandidateEvidence(quote="accept credit card payments")],
        )
        assert outcome.effective_category == RequirementCategory.NEEDS_REVIEW
        assert outcome.downgraded is True
        assert (
            outcome.evidence_results[0].verification_status
            == VerificationStatus.UNVERIFIED_QUOTE
        )

    def test_multiple_evidence_items_in_one_batch(self) -> None:
        candidates = [
            CandidateEvidence(quote="website for my bakery", start_offset=14, end_offset=35),
            CandidateEvidence(quote="Budget around 30k.", start_offset=0, end_offset=5),
            CandidateEvidence(quote="it", start_offset=None, end_offset=None),
            {"quote": "not in source", "start_offset": None, "end_offset": None},
        ]
        results = verify_evidence_batch(BAKERY_SOURCE, candidates)
        assert [r.verification_status for r in results] == [
            VerificationStatus.VERIFIED,
            VerificationStatus.OFFSET_CORRECTED,
            VerificationStatus.AMBIGUOUS_MATCH,
            VerificationStatus.UNVERIFIED_QUOTE,
        ]

    def test_human_reviewed_status_supported(self) -> None:
        quote = "website for my bakery"
        start = BAKERY_SOURCE.index(quote)
        end = start + len(quote)
        result = verify_evidence_item(
            BAKERY_SOURCE, quote, start, end, human_reviewed=True
        )
        assert result.verification_status == VerificationStatus.HUMAN_REVIEWED

    def test_to_evidence_record_matches_frozen_pydantic_contract(self) -> None:
        quote = "website for my bakery"
        res = verify_evidence_item(BAKERY_SOURCE, quote, None, None)
        ev = res.to_evidence_record()
        assert isinstance(ev, EvidenceRecord)
        assert ev.verification_status == VerificationStatus.OFFSET_CORRECTED

        req = RequirementItem(
            id=uuid.uuid4(),
            req_code="REQ-001",
            category=RequirementCategory.CONFIRMED,
            description="Build a bakery website.",
            evidence=[ev],
            sort_order=0,
        )
        assert req.category == RequirementCategory.CONFIRMED
