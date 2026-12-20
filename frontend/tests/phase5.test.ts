import { describe, it } from "node:test";
import assert from "node:assert/strict";

import {
  codePointToUtf16Range,
  sliceByCodePoints,
  extractVerifiedSpan,
} from "../src/lib/unicode.ts";
import {
  ApiClientError,
  checkHealth,
  createBrief,
  generateBrief,
  getBrief,
  getBriefGeneration,
  listBriefHistory,
  listBriefs,
} from "../src/lib/api.ts";
import { applyLocalEdit } from "../src/lib/draft-state.ts";
import { briefToJson, briefToMarkdown } from "../src/lib/exporters.ts";
import type { BriefResponse, EvidenceRecord } from "../src/lib/types.ts";

function makeSampleBrief(sourceText: string): BriefResponse {
  return {
    id: "11111111-1111-4111-8111-111111111111",
    title: "Bakery Website",
    status: "draft",
    source_text: sourceText,
    source_sha256: "a".repeat(64),
    overview: {
      project_name: "Bakery Website",
      purpose: "Build a bakery site.",
      intended_users: ["Customers"],
      summary: "Deterministic summary.",
    },
    requirements: [
      {
        id: "22222222-2222-4222-8222-222222222222",
        req_code: "REQ-001",
        category: "CONFIRMED",
        description: "Build a bakery website.",
        unclear_reason: null,
        clarification_needed: null,
        evidence: [
          {
            quote: "bakery website",
            start_offset: 10,
            end_offset: 24,
            verification_status: "VERIFIED",
            verification_note: "Exact match.",
          },
        ],
        human_edited: false,
        sort_order: 0,
      },
    ],
    missing_info: [
      {
        id: "MIS-001",
        category: "Hosting",
        description: "No hosting provider stated.",
        why_it_matters: "Affects launch.",
        consequence: "Delays deployment.",
        human_edited: false,
      },
    ],
    cues: { deadline_cues: [], budget_cues: [] },
    deliverables: [
      {
        id: "DEL-001",
        title: "Build a bakery website.",
        status: "confirmed",
        note: null,
        related_req_codes: ["REQ-001"],
        human_edited: false,
      },
    ],
    questions: [
      {
        id: "Q-001",
        related_id: "MIS-001",
        priority_tier: "P2",
        priority_category: "Hosting",
        question: "Which hosting provider?",
        reason: "Affects cost.",
        expected_impact: "Launch readiness.",
        human_edited: false,
      },
    ],
    verification_summary: {
      total_requirements: 1,
      confirmed_count: 1,
      unclear_count: 0,
      missing_count: 1,
      needs_review_count: 0,
      verified_evidence_count: 1,
      offset_corrected_count: 0,
      downgraded_count: 0,
      ambiguous_match_count: 0,
      unverified_quote_count: 0,
    },
    provider_metadata: {
      provider_name: "rules-engine",
      model_name: null,
      schema_version: "1.0.0",
    },
    created_at: "2026-12-20T12:00:00Z",
    updated_at: "2026-12-20T12:00:00Z",
    approved_at: null,
  };
}

function mockFetch(
  body: unknown,
  status = 200,
  isRawText = false
): typeof fetch {
  return async () =>
    new Response(isRawText ? String(body) : JSON.stringify(body), {
      status,
      headers: { "Content-Type": "application/json" },
    });
}

describe("Unicode code-point to UTF-16 conversion", () => {
  it("handles plain ASCII", () => {
    const text = "Need a bakery website.";
    assert.equal(sliceByCodePoints(text, 7, 21), "bakery website");
  });

  it("handles emoji before the span (non-BMP surrogate pairs)", () => {
    // Python code points: 🎂(0) 🍰(1) ' '(2) N(3)e(4)e(5)d(6) ' '(7) a(8) ' '(9) bakery(10..16)
    const text = "🎂🍰 Need a bakery website.";
    const range = codePointToUtf16Range(text, 10, 24);
    assert.ok(range !== null);
    assert.equal(range.startUtf16, 12); // +2 UTF-16 units for 2 emoji
    assert.equal(sliceByCodePoints(text, 10, 24), "bakery website");

    const ev: EvidenceRecord = {
      quote: "bakery website",
      start_offset: 10,
      end_offset: 24,
      verification_status: "VERIFIED",
      verification_note: null,
    };
    const resolved = extractVerifiedSpan(text, ev);
    assert.ok(resolved !== null);
    assert.equal(resolved.match, "bakery website");
    assert.equal(resolved.before, "🎂🍰 Need a ");
    assert.equal(resolved.after, ".");
  });

  it("handles Marathi / Devanagari text", () => {
    const text = "मला एक साधी वेबसाइट हवी आहे.";
    const target = "साधी वेबसाइट";
    const startCp = Array.from(text).slice(0, text.indexOf(target)).length;
    const endCp = startCp + Array.from(target).length;
    assert.equal(sliceByCodePoints(text, startCp, endCp), target);
  });

  it("handles mixed English, Marathi, and INR symbol", () => {
    const text = "🎂 Website पाहिजे budget ₹30,000.";
    const cps = Array.from(text);
    const start = cps.indexOf("प");
    const end = start + Array.from("पाहिजे budget ₹30,000").length;
    assert.equal(sliceByCodePoints(text, start, end), "पाहिजे budget ₹30,000");
  });

  it("handles quotes containing non-BMP characters and CRLF", () => {
    const text = "Line 1\r\n🎂🍰 Bakery order page\r\nLine 3";
    const quote = "🎂🍰 Bakery";
    const start = 8; // L(0)i(1)n(2)e(3) (4)1(5)\r(6)\n(7)
    const end = start + Array.from(quote).length;
    assert.equal(sliceByCodePoints(text, start, end), quote);
  });

  it("returns null on invalid, out-of-bounds, or mismatched spans", () => {
    const text = "Need a bakery website.";
    assert.equal(codePointToUtf16Range(text, -1, 5), null);
    assert.equal(codePointToUtf16Range(text, 10, 5), null);
    assert.equal(codePointToUtf16Range(text, 0, 999), null);
    assert.equal(
      extractVerifiedSpan(text, {
        quote: "wrong quote",
        start_offset: 7,
        end_offset: 21,
        verification_status: "VERIFIED",
        verification_note: null,
      }),
      null
    );
  });
});

describe("Typed API client", () => {
  const opts = { baseUrl: "http://test.local" };
  const sampleBrief = makeSampleBrief("🎂🍰 Need a bakery website.");

  it("handles successful health, create, list, get, generate, and history calls", async () => {
    const health = await checkHealth({
      ...opts,
      fetchImpl: mockFetch({
        status: "ok",
        database: "ok",
        engine: "rules-engine",
        environment: "test",
      }),
    });
    assert.equal(health.engine, "rules-engine");

    const detail = {
      id: sampleBrief.id,
      title: sampleBrief.title,
      status: "draft",
      source_text: sampleBrief.source_text,
      source_sha256: sampleBrief.source_sha256,
      latest_brief: sampleBrief,
      generation_count: 1,
      created_at: sampleBrief.created_at,
      updated_at: sampleBrief.updated_at,
    };

    const created = await createBrief(
      { source_text: sampleBrief.source_text, title: "Bakery" },
      { ...opts, fetchImpl: mockFetch(detail, 201) }
    );
    assert.equal(created.id, sampleBrief.id);

    const list = await listBriefs({
      ...opts,
      fetchImpl: mockFetch([
        {
          id: sampleBrief.id,
          title: "Bakery",
          status: "draft",
          source_sha256: sampleBrief.source_sha256,
          generation_count: 1,
          created_at: sampleBrief.created_at,
          updated_at: sampleBrief.updated_at,
        },
      ]),
    });
    assert.equal(list.length, 1);

    const fetched = await getBrief(sampleBrief.id, {
      ...opts,
      fetchImpl: mockFetch(detail),
    });
    assert.equal(fetched.generation_count, 1);

    const gen = await generateBrief(sampleBrief.id, {
      ...opts,
      fetchImpl: mockFetch(sampleBrief),
    });
    assert.equal(gen.provider_metadata.provider_name, "rules-engine");

    const hist = await listBriefHistory(sampleBrief.id, {
      ...opts,
      fetchImpl: mockFetch([
        {
          id: "33333333-3333-4333-8333-333333333333",
          brief_id: sampleBrief.id,
          source_sha256: sampleBrief.source_sha256,
          provider_name: "rules-engine",
          generation_status: "completed",
          created_at: sampleBrief.created_at,
        },
      ]),
    });
    assert.equal(hist.length, 1);

    const one = await getBriefGeneration(sampleBrief.id, hist[0].id, {
      ...opts,
      fetchImpl: mockFetch({
        ...hist[0],
        brief_response: sampleBrief,
      }),
    });
    assert.equal(one.id, hist[0].id);
  });

  it("maps non-2xx ApiErrorResponse cleanly", async () => {
    await assert.rejects(
      () =>
        getBrief("missing-id", {
          ...opts,
          fetchImpl: mockFetch(
            {
              error: {
                code: "BRIEF_NOT_FOUND",
                message: "Requested brief does not exist.",
                details: null,
              },
            },
            404
          ),
        }),
      (err: unknown) =>
        err instanceof ApiClientError &&
        err.code === "BRIEF_NOT_FOUND" &&
        err.status === 404
    );
  });

  it("handles network failures, invalid JSON, and malformed responses", async () => {
    await assert.rejects(
      () =>
        listBriefs({
          ...opts,
          fetchImpl: async () => {
            throw new TypeError("Failed to fetch");
          },
        }),
      (err: unknown) => err instanceof ApiClientError && err.code === "NETWORK_ERROR"
    );

    await assert.rejects(
      () =>
        listBriefs({
          ...opts,
          fetchImpl: mockFetch("{not json", 200, true),
        }),
      (err: unknown) => err instanceof ApiClientError && err.code === "INVALID_JSON"
    );

    await assert.rejects(
      () =>
        getBrief("x", {
          ...opts,
          fetchImpl: mockFetch({ unexpected: true }, 200),
        }),
      (err: unknown) =>
        err instanceof ApiClientError && err.code === "MALFORMED_RESPONSE"
    );
  });
});

describe("Local-only draft editing and exporters", () => {
  it("applies local edits without mutating original server snapshot", () => {
    const original = makeSampleBrief("🎂🍰 Need a bakery website.");
    const edited = applyLocalEdit(original, {
      title: "Locally Renamed Brief",
      requirements: [
        {
          ...original.requirements[0],
          description: "Locally edited description.",
          human_edited: true,
        },
      ],
    });

    assert.equal(original.title, "Bakery Website");
    assert.equal(original.requirements[0].description, "Build a bakery website.");
    assert.equal(edited.title, "Locally Renamed Brief");
    assert.equal(edited.source_text, original.source_text);
    assert.equal(edited.source_sha256, original.source_sha256);
  });

  it("exports valid JSON and readable Markdown noting local unsaved edits", () => {
    const brief = makeSampleBrief("🎂🍰 Need a bakery website.");
    const jsonText = briefToJson(brief, {
      hasLocalEdits: true,
      generationId: "gen-123",
    });
    const parsed = JSON.parse(jsonText);
    assert.equal(parsed.id, brief.id);
    assert.equal(parsed._client_export_metadata.includes_unsaved_local_edits, true);
    assert.equal(parsed._client_export_metadata.generation_id, "gen-123");

    const md = briefToMarkdown(brief, {
      hasLocalEdits: true,
      generationId: "gen-123",
    });
    assert.match(md, /Includes local unsaved UI edits/);
    assert.match(md, /## Confirmed Requirements/);
    assert.match(md, /## Missing Information/);
    assert.match(md, /## Client Clarification Questions/);
    assert.match(md, /🎂🍰 Need a bakery website\./);
  });
});
