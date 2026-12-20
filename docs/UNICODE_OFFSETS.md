# BriefReady — Unicode Offset Convention

> Companion note to the frozen v1.0.0 API contract (`docs/API_CONTRACT.md`). No breaking changes to the JSON Schema, Pydantic models, or TypeScript types.

## Canonical Representation (Backend)

All `start_offset` and `end_offset` values in BriefReady are **zero-based, end-exclusive Unicode code-point indices** into the immutable original `source_text`, matching standard Python `str` slicing:

```python
source_text[start_offset:end_offset] == quote
```

### Rules
1. `source_text` is preserved verbatim — **no NFC/NFD normalization, no CRLF→LF conversion, no whitespace stripping.**
2. Authoritative `source_sha256` is computed over `source_text.encode("utf-8")` as lowercase hex.
3. Canonically equivalent Unicode strings whose raw code-point sequences differ (e.g., NFC `"café"` vs. NFD `"cafe\u0301"`) are **not** silently fuzzy-matched. They fail exact verification and receive a diagnostic note for human review.

## Important Frontend Interop Note (Python → JavaScript)

JavaScript `string.slice(start, end)` indexes **UTF-16 code units**, not Unicode code points:
- BMP characters (ASCII, Latin accents, Devanagari, `₹`, curly quotes `“”`) take **1** Python code point and **1** UTF-16 code unit.
- Non-BMP characters (many emoji such as `🎂`, `🚀`) take **1** Python code point and **2** UTF-16 code units (a surrogate pair).

Therefore, **do not pass Python offsets directly into JavaScript `sourceText.slice()` when non-BMP characters precede the span.** When Phase 5 integrates the frontend with the backend, convert code-point offsets using a small helper such as:

```ts
export function codePointSlice(
  text: string,
  startCodePoint: number,
  endCodePoint: number
): string {
  return Array.from(text).slice(startCodePoint, endCodePoint).join("");
}
```

Or map `(start_offset, end_offset)` to UTF-16 indices before rendering `<mark>` spans.

## Honesty Boundary

Textual grounding verifies that a quotation matches exact code points at `[start_offset, end_offset)` in `source_text`. It does **not** prove full semantic entailment or absence of contradiction.
