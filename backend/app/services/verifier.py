"""Deterministic evidence verification engine for BriefReady (Phase 2).

Pure Python module with zero AI, network, or database dependencies.

Indexing convention:
  Canonical offsets are zero-based, end-exclusive **Unicode code-point** indices
  into the immutable original `source_text` (matching Python `str` slicing):

      source_text[start_offset:end_offset] == quote

  JavaScript strings are indexed in UTF-16 code units, so surrogate-pair
  characters (such as many emoji) occupy 1 code point in Python and 2 code
  units in JavaScript. See `docs/UNICODE_OFFSETS.md` for conversion guidance.

Honesty boundary:
  Textual verification proves exact verbatim grounding and offset integrity.
  Context and weak-quote warnings are deterministic review heuristics — they do
  NOT prove semantic entailment or contradiction.
"""

from __future__ import annotations

import hashlib
import re
import unicodedata
from dataclasses import dataclass, field
from typing import Any, Mapping, Sequence

from app.schemas.brief import (
    EvidenceRecord,
    RequirementCategory,
    VerificationStatus,
)


# Heuristic thresholds & cue patterns (review warnings only, never semantic proof)
SHORT_QUOTE_MAX_LENGTH = 3
CONTEXT_WINDOW_RADIUS = 48

_NEGATION_LATIN_RE = re.compile(
    r"\b(?:no|not|without|don['’]t|dont|never|cannot|can['’]t|nahi|nahin|mat)\b",
    re.IGNORECASE,
)
_NEGATION_DEVANAGARI_TOKENS = ("नहीं", "मत", "ना")

_UNCERTAINTY_LATIN_RE = re.compile(
    r"\b(?:maybe|might|possibly|probably|perhaps|if|unless|whether|shayad)\b",
    re.IGNORECASE,
)

_SENTENCE_BOUNDARY_RE = re.compile(r"[.!?\u0964\r\n]")

_VERIFIED_STATUSES = frozenset(
    {VerificationStatus.VERIFIED, VerificationStatus.OFFSET_CORRECTED}
)


@dataclass(frozen=True)
class ContextWarning:
    """Deterministic review heuristic emitted separately from textual verification."""

    code: str
    message: str
    cue: str


@dataclass(frozen=True)
class CandidateEvidence:
    """Raw unverified evidence input (e.g. from rules engine, LLM, or tests)."""

    quote: Any
    start_offset: Any = None
    end_offset: Any = None
    human_reviewed: bool = False


@dataclass(frozen=True)
class VerificationResult:
    """Full verification outcome for one candidate evidence item."""

    quote: str
    start_offset: int | None
    end_offset: int | None
    verification_status: VerificationStatus
    verification_note: str | None
    match_count: int = 0
    warnings: tuple[ContextWarning, ...] = field(default_factory=tuple)

    @property
    def is_textually_verified(self) -> bool:
        return (
            self.verification_status in _VERIFIED_STATUSES
            and self.start_offset is not None
            and self.end_offset is not None
        )

    @property
    def needs_human_review(self) -> bool:
        return (not self.is_textually_verified) or bool(self.warnings)

    def to_evidence_record(self) -> EvidenceRecord:
        """Convert to the frozen API contract `EvidenceRecord`."""
        note_parts: list[str] = []
        if self.verification_note:
            note_parts.append(self.verification_note)
        for warning in self.warnings:
            note_parts.append(f"[{warning.code}] {warning.message}")
        combined_note = " ".join(note_parts) if note_parts else None
        return EvidenceRecord(
            quote=self.quote,
            start_offset=self.start_offset,
            end_offset=self.end_offset,
            verification_status=self.verification_status,
            verification_note=combined_note,
        )


@dataclass(frozen=True)
class RequirementVerificationResult:
    """Outcome of verifying all evidence items proposed for a single requirement."""

    proposed_category: RequirementCategory
    effective_category: RequirementCategory
    downgraded: bool
    downgrade_reason: str | None
    evidence_results: tuple[VerificationResult, ...]


@dataclass(frozen=True)
class HashCheckResult:
    """Result of comparing a supplied SHA-256 digest against the authoritative hash."""

    computed_sha256: str
    supplied_sha256: str | None
    is_valid: bool
    reason: str | None


def compute_source_sha256(source_text: str) -> str:
    """Compute the authoritative lowercase hex SHA-256 of exact UTF-8 source text."""
    if not isinstance(source_text, str):
        raise TypeError("source_text must be a str.")
    return hashlib.sha256(source_text.encode("utf-8")).hexdigest()


def verify_source_sha256(
    source_text: str,
    supplied_hash: Any,
) -> HashCheckResult:
    """Compare a supplied hash against the server-computed UTF-8 SHA-256.

    Never mutates or normalizes `source_text`. Never treats supplied hashes as
    authoritative.
    """
    computed = compute_source_sha256(source_text)
    if supplied_hash is None:
        return HashCheckResult(
            computed_sha256=computed,
            supplied_sha256=None,
            is_valid=False,
            reason="Missing supplied SHA-256 hash.",
        )
    if not isinstance(supplied_hash, str) or not supplied_hash.strip():
        return HashCheckResult(
            computed_sha256=computed,
            supplied_sha256=None if not isinstance(supplied_hash, str) else supplied_hash,
            is_valid=False,
            reason="Supplied SHA-256 hash is empty or not a string.",
        )
    normalized = supplied_hash.strip().lower()
    if not re.fullmatch(r"[a-f0-9]{64}", normalized):
        return HashCheckResult(
            computed_sha256=computed,
            supplied_sha256=supplied_hash,
            is_valid=False,
            reason="Supplied SHA-256 hash is not a valid 64-character hex digest.",
        )
    if normalized != computed:
        return HashCheckResult(
            computed_sha256=computed,
            supplied_sha256=supplied_hash,
            is_valid=False,
            reason="Supplied SHA-256 hash does not match authoritative source hash.",
        )
    return HashCheckResult(
        computed_sha256=computed,
        supplied_sha256=supplied_hash,
        is_valid=True,
        reason=None,
    )


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def find_exact_occurrences(source_text: str, quote: str) -> list[tuple[int, int]]:
    """Return all zero-based end-exclusive exact matches (including overlaps)."""
    if not quote:
        return []
    matches: list[tuple[int, int]] = []
    pos = source_text.find(quote, 0)
    while pos != -1:
        matches.append((pos, pos + len(quote)))
        pos = source_text.find(quote, pos + 1)
    return matches


def _has_unicode_normalization_only_match(source_text: str, quote: str) -> bool:
    """Diagnostic-only check for NFC/NFD-equivalent text that differs at code points.

    Never used to promote or verify a quote.
    """
    src_nfc = unicodedata.normalize("NFC", source_text)
    q_nfc = unicodedata.normalize("NFC", quote)
    return q_nfc in src_nfc and quote not in source_text


def detect_weak_evidence(
    source_text: str,
    quote: str,
    start_offset: int,
    end_offset: int,
) -> list[ContextWarning]:
    """Flag short or mid-word partial quotes for human review.

    Does NOT reject legitimate short evidence outright and does NOT prove
    semantic correctness.
    """
    warnings: list[ContextWarning] = []
    stripped = quote.strip()
    if len(stripped) <= SHORT_QUOTE_MAX_LENGTH:
        warnings.append(
            ContextWarning(
                code="VERY_SHORT_QUOTE",
                message=(
                    f"Quote '{quote}' is very short ({len(stripped)} code points); "
                    "confirm it genuinely supports the requirement."
                ),
                cue=quote,
            )
        )

    left_char = source_text[start_offset - 1] if start_offset > 0 else ""
    right_char = source_text[end_offset] if end_offset < len(source_text) else ""
    quote_starts_alnum = bool(quote) and quote[0].isalnum()
    quote_ends_alnum = bool(quote) and quote[-1].isalnum()

    if (quote_starts_alnum and left_char.isalnum()) or (
        quote_ends_alnum and right_char.isalnum()
    ):
        warnings.append(
            ContextWarning(
                code="MID_WORD_MATCH",
                message=(
                    f"Quote '{quote}' cuts inside a larger word in the source text; "
                    "verify exact boundary meaning."
                ),
                cue=quote,
            )
        )

    return warnings


def detect_context_warnings(
    source_text: str,
    quote: str,
    start_offset: int,
    end_offset: int,
    window_radius: int = CONTEXT_WINDOW_RADIUS,
) -> list[ContextWarning]:
    """Detect negation and uncertainty cues around or inside a matched span.

    These are deterministic review heuristics — NOT a semantic reasoning engine
    or proof of contradiction.
    """
    warnings: list[ContextWarning] = []
    left_start = max(0, start_offset - window_radius)
    right_end = min(len(source_text), end_offset + window_radius)

    prefix = source_text[left_start:start_offset]
    suffix = source_text[end_offset:right_end]
    # Clip context window at sentence and line boundaries (., !, ?, ।, \r, \n)
    # so cues from adjacent sentences do not contaminate the current span.
    prefix = _SENTENCE_BOUNDARY_RE.split(prefix)[-1]
    if quote and _SENTENCE_BOUNDARY_RE.search(quote[-1]):
        suffix = ""
    else:
        suffix_match = _SENTENCE_BOUNDARY_RE.search(suffix)
        if suffix_match:
            suffix = suffix[: suffix_match.end()]
    context_text = f"{prefix}{quote}{suffix}"

    # Negation cues (Latin / Hinglish + Devanagari)
    neg_match = _NEGATION_LATIN_RE.search(context_text)
    if neg_match:
        cue = neg_match.group(0)
        warnings.append(
            ContextWarning(
                code="NEGATION_CUE",
                message=(
                    f"Negation cue '{cue}' detected near evidence span; "
                    "verify whether context reverses the requirement."
                ),
                cue=cue,
            )
        )
    else:
        for token in _NEGATION_DEVANAGARI_TOKENS:
            if re.search(rf"(?<!\w){re.escape(token)}(?!\w)", context_text):
                warnings.append(
                    ContextWarning(
                        code="NEGATION_CUE",
                        message=(
                            f"Negation cue '{token}' detected near evidence span; "
                            "verify whether context reverses the requirement."
                        ),
                        cue=token,
                    )
                )
                break

    # Uncertainty / conditional cues
    unc_match = _UNCERTAINTY_LATIN_RE.search(context_text)
    if unc_match:
        cue = unc_match.group(0)
        warnings.append(
            ContextWarning(
                code="UNCERTAINTY_CUE",
                message=(
                    f"Uncertainty or conditional cue '{cue}' detected near evidence span; "
                    "review before confirming."
                ),
                cue=cue,
            )
        )
    elif "?" in context_text:
        warnings.append(
            ContextWarning(
                code="UNCERTAINTY_CUE",
                message=(
                    "Question mark '?' detected near evidence span; "
                    "verify whether statement is a question rather than a requirement."
                ),
                cue="?",
            )
        )

    return warnings


def verify_evidence_item(
    source_text: str,
    quote: Any,
    start_offset: Any = None,
    end_offset: Any = None,
    *,
    human_reviewed: bool = False,
) -> VerificationResult:
    """Verify a single candidate evidence quote and optional offsets deterministically.

    Never modifies `source_text`, never fabricates replacement quotes, and never
    crashes on malformed inputs.
    """
    if not isinstance(source_text, str):
        return VerificationResult(
            quote=quote if isinstance(quote, str) else "",
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.INVALID_OFFSETS,
            verification_note="Source text must be a valid string.",
        )

    if not isinstance(quote, str) or not quote.strip():
        return VerificationResult(
            quote=quote if isinstance(quote, str) else "",
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.UNVERIFIED_QUOTE,
            verification_note="Evidence quote is empty, whitespace-only, or not a string.",
        )

    # Validate offset types & pairing strictly (reject bool/float/str/partial pairs)
    has_start = start_offset is not None
    has_end = end_offset is not None
    offsets_supplied = has_start or has_end

    if has_start != has_end:
        return VerificationResult(
            quote=quote,
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.INVALID_OFFSETS,
            verification_note="Both start_offset and end_offset must be provided together or omitted.",
        )

    if offsets_supplied and (
        not _is_strict_int(start_offset) or not _is_strict_int(end_offset)
    ):
        return VerificationResult(
            quote=quote,
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.INVALID_OFFSETS,
            verification_note="Offsets must be integers (booleans, floats, and strings are rejected).",
        )

    offsets_structurally_valid = False
    offset_issue: str | None = None
    if offsets_supplied:
        if start_offset < 0 or end_offset < 0:
            offset_issue = f"Negative offset supplied: [{start_offset}, {end_offset})."
        elif start_offset >= end_offset:
            offset_issue = (
                f"Start offset must be less than end offset: [{start_offset}, {end_offset})."
            )
        elif end_offset > len(source_text):
            offset_issue = (
                f"End offset {end_offset} exceeds source length {len(source_text)}."
            )
        else:
            offsets_structurally_valid = True

    # Fast path: valid offsets with exact verbatim match
    if offsets_structurally_valid and source_text[start_offset:end_offset] == quote:
        warnings = tuple(
            detect_weak_evidence(source_text, quote, start_offset, end_offset)
            + detect_context_warnings(source_text, quote, start_offset, end_offset)
        )
        status = (
            VerificationStatus.HUMAN_REVIEWED
            if human_reviewed
            else VerificationStatus.VERIFIED
        )
        return VerificationResult(
            quote=quote,
            start_offset=start_offset,
            end_offset=end_offset,
            verification_status=status,
            verification_note=(
                "Quote verified by human review against exact source span."
                if human_reviewed
                else "Exact quote verified at supplied Unicode code-point span."
            ),
            match_count=1,
            warnings=warnings,
        )

    # Search exact verbatim occurrences (no normalization, no fuzzy matching)
    matches = find_exact_occurrences(source_text, quote)

    if len(matches) == 1:
        match_start, match_end = matches[0]
        warnings = tuple(
            detect_weak_evidence(source_text, quote, match_start, match_end)
            + detect_context_warnings(source_text, quote, match_start, match_end)
        )
        if human_reviewed:
            return VerificationResult(
                quote=quote,
                start_offset=match_start,
                end_offset=match_end,
                verification_status=VerificationStatus.HUMAN_REVIEWED,
                verification_note=(
                    "Unique exact quote located and marked human-reviewed."
                ),
                match_count=1,
                warnings=warnings,
            )
        note = (
            f"Exact quote verified; supplied offsets corrected from "
            f"[{start_offset}, {end_offset}) to [{match_start}, {match_end})."
            if offsets_supplied
            else f"Exact quote uniquely located at [{match_start}, {match_end})."
        )
        if offset_issue:
            note = f"{offset_issue} {note}"
        return VerificationResult(
            quote=quote,
            start_offset=match_start,
            end_offset=match_end,
            verification_status=VerificationStatus.OFFSET_CORRECTED,
            verification_note=note,
            match_count=1,
            warnings=warnings,
        )

    if len(matches) > 1:
        detail = (
            f"Quote occurs {len(matches)} times in source text; "
            "refusing to guess an occurrence. Human review required."
        )
        if offset_issue:
            detail = f"{offset_issue} {detail}"
        return VerificationResult(
            quote=quote,
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.AMBIGUOUS_MATCH,
            verification_note=detail,
            match_count=len(matches),
        )

    # Zero exact matches
    if offset_issue:
        note = f"{offset_issue} Additionally, quote was not found verbatim in source text."
        if _has_unicode_normalization_only_match(source_text, quote):
            note += (
                " Canonical Unicode form matches, but code-point sequence differs; "
                "no silent normalization was performed."
            )
        return VerificationResult(
            quote=quote,
            start_offset=None,
            end_offset=None,
            verification_status=VerificationStatus.INVALID_OFFSETS,
            verification_note=note,
            match_count=0,
        )

    note = "Quote does not appear verbatim in original source text."
    if _has_unicode_normalization_only_match(source_text, quote):
        note += (
            " Canonically equivalent Unicode sequence exists, but code points differ; "
            "no silent normalization was performed."
        )
    return VerificationResult(
        quote=quote,
        start_offset=None,
        end_offset=None,
        verification_status=VerificationStatus.UNVERIFIED_QUOTE,
        verification_note=note,
        match_count=0,
    )


def verify_evidence_batch(
    source_text: str,
    candidates: Sequence[CandidateEvidence | Mapping[str, Any]],
) -> list[VerificationResult]:
    """Verify multiple candidate evidence items against the same immutable source text."""
    results: list[VerificationResult] = []
    for item in candidates:
        if isinstance(item, CandidateEvidence):
            results.append(
                verify_evidence_item(
                    source_text,
                    item.quote,
                    item.start_offset,
                    item.end_offset,
                    human_reviewed=item.human_reviewed,
                )
            )
        elif isinstance(item, Mapping):
            results.append(
                verify_evidence_item(
                    source_text,
                    item.get("quote"),
                    item.get("start_offset"),
                    item.get("end_offset"),
                    human_reviewed=bool(item.get("human_reviewed", False)),
                )
            )
        else:
            results.append(
                VerificationResult(
                    quote="",
                    start_offset=None,
                    end_offset=None,
                    verification_status=VerificationStatus.INVALID_OFFSETS,
                    verification_note="Malformed evidence entry; expected CandidateEvidence or mapping.",
                )
            )
    return results


def verify_requirement_evidence(
    source_text: str,
    proposed_category: RequirementCategory,
    candidates: Sequence[CandidateEvidence | Mapping[str, Any]],
) -> RequirementVerificationResult:
    """Verify all evidence for a requirement and enforce the CONFIRMED invariant.

    A requirement proposed as CONFIRMED stays CONFIRMED only if at least one
    evidence item is textually verified (VERIFIED or OFFSET_CORRECTED) with no
    review warnings (weak quote, mid-word match, negation, or uncertainty cues).
    Otherwise it is downgraded to NEEDS_REVIEW.
    """
    results = tuple(verify_evidence_batch(source_text, candidates))

    if proposed_category != RequirementCategory.CONFIRMED:
        return RequirementVerificationResult(
            proposed_category=proposed_category,
            effective_category=proposed_category,
            downgraded=False,
            downgrade_reason=None,
            evidence_results=results,
        )

    clean_verified = any(
        res.is_textually_verified and not res.warnings for res in results
    )
    if clean_verified:
        return RequirementVerificationResult(
            proposed_category=proposed_category,
            effective_category=RequirementCategory.CONFIRMED,
            downgraded=False,
            downgrade_reason=None,
            evidence_results=results,
        )

    if not results:
        reason = "CONFIRMED requirement had no evidence items; downgraded to NEEDS_REVIEW."
    elif any(res.is_textually_verified and res.warnings for res in results):
        codes = sorted(
            {w.code for res in results if res.is_textually_verified for w in res.warnings}
        )
        reason = (
            "Textually matched evidence triggered review warning(s) "
            f"({', '.join(codes)}); downgraded to NEEDS_REVIEW."
        )
    else:
        statuses = sorted({res.verification_status.value for res in results})
        reason = (
            "No evidence item passed verbatim verification "
            f"(statuses: {', '.join(statuses)}); downgraded to NEEDS_REVIEW."
        )

    return RequirementVerificationResult(
        proposed_category=proposed_category,
        effective_category=RequirementCategory.NEEDS_REVIEW,
        downgraded=True,
        downgrade_reason=reason,
        evidence_results=results,
    )
