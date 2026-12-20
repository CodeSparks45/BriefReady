/**
 * Python Unicode code-point offset <-> JavaScript UTF-16 code-unit helpers.
 *
 * Backend (`verifier.py`) emits zero-based, end-exclusive **Unicode code-point**
 * indices (Python `str` indexing). JavaScript `string.slice()` indexes UTF-16
 * code units, where supplementary-plane characters (e.g., many emoji) occupy
 * 1 code point in Python and 2 code units in JavaScript.
 */

import type { EvidenceRecord } from "@/lib/types";

export interface Utf16Range {
  startUtf16: number;
  endUtf16: number;
}

export interface VerifiedHighlightSpan {
  before: string;
  match: string;
  after: string;
  startUtf16: number;
  endUtf16: number;
}

/**
 * Convert a zero-based, end-exclusive Unicode code-point range into UTF-16
 * indices for safe JS string slicing. Returns `null` if out of bounds or invalid.
 */
export function codePointToUtf16Range(
  text: string,
  startCodePoint: number,
  endCodePoint: number
): Utf16Range | null {
  if (
    !Number.isInteger(startCodePoint) ||
    !Number.isInteger(endCodePoint) ||
    startCodePoint < 0 ||
    endCodePoint <= startCodePoint
  ) {
    return null;
  }

  let cpIndex = 0;
  let utf16Index = 0;
  let startUtf16: number | null = null;
  let endUtf16: number | null = null;

  while (utf16Index < text.length) {
    if (cpIndex === startCodePoint) {
      startUtf16 = utf16Index;
    }
    const cp = text.codePointAt(utf16Index);
    if (cp === undefined) break;
    const width = cp > 0xffff ? 2 : 1;
    utf16Index += width;
    cpIndex += 1;
    if (cpIndex === endCodePoint) {
      endUtf16 = utf16Index;
      break;
    }
  }

  if (startUtf16 === null || endUtf16 === null) {
    return null;
  }

  return { startUtf16, endUtf16 };
}

/**
 * Slice `text` using backend Python Unicode code-point offsets without mutating
 * or normalizing `text`.
 */
export function sliceByCodePoints(
  text: string,
  startCodePoint: number,
  endCodePoint: number
): string | null {
  const range = codePointToUtf16Range(text, startCodePoint, endCodePoint);
  if (!range) return null;
  return text.slice(range.startUtf16, range.endUtf16);
}

/**
 * Validate and resolve an EvidenceRecord into exact highlightable UTF-16 slices.
 * Returns `null` if offsets are missing, out of bounds, or do not match `quote`
 * verbatim — never highlights the wrong substring.
 */
export function extractVerifiedSpan(
  sourceText: string,
  evidence: EvidenceRecord | null
): VerifiedHighlightSpan | null {
  if (
    !evidence ||
    evidence.start_offset === null ||
    evidence.end_offset === null
  ) {
    return null;
  }

  const range = codePointToUtf16Range(
    sourceText,
    evidence.start_offset,
    evidence.end_offset
  );
  if (!range) {
    return null;
  }

  const match = sourceText.slice(range.startUtf16, range.endUtf16);
  if (match !== evidence.quote) {
    return null;
  }

  return {
    before: sourceText.slice(0, range.startUtf16),
    match,
    after: sourceText.slice(range.endUtf16),
    startUtf16: range.startUtf16,
    endUtf16: range.endUtf16,
  };
}
