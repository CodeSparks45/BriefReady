/**
 * Centralized, typed API client for the BriefReady FastAPI backend (Phase 4).
 *
 * Uses `NEXT_PUBLIC_API_BASE_URL` (no hardcoded production URL).
 * Never silently falls back to fixture or mock data on failure.
 */

import type {
  ApiErrorResponse,
  BriefResponse,
  BriefStatus,
} from "@/lib/types";

export interface CreateBriefRequest {
  source_text: string;
  title?: string | null;
}

export interface BriefSummaryResponse {
  id: string;
  title: string | null;
  status: BriefStatus;
  source_sha256: string;
  generation_count: number;
  created_at: string;
  updated_at: string;
}

export interface BriefDetailResponse {
  id: string;
  title: string | null;
  status: BriefStatus;
  source_text: string;
  source_sha256: string;
  latest_brief: BriefResponse | null;
  generation_count: number;
  created_at: string;
  updated_at: string;
}

export interface GenerationHistoryItemResponse {
  id: string;
  brief_id: string;
  source_sha256: string;
  provider_name: string;
  generation_status: string;
  created_at: string;
}

export interface GenerationDetailResponse {
  id: string;
  brief_id: string;
  source_sha256: string;
  provider_name: string;
  generation_status: string;
  created_at: string;
  brief_response: BriefResponse;
}

export interface HealthResponse {
  status: string;
  database: string;
  engine: string;
  environment: string;
}

export class ApiClientError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiClientError";
    this.code = code;
    this.status = status;
  }
}

export interface ApiClientOptions {
  baseUrl?: string;
  fetchImpl?: typeof fetch;
  timeoutMs?: number;
}

const DEFAULT_TIMEOUT_MS = 15000;

export function getApiBaseUrl(): string {
  const configured = process.env.NEXT_PUBLIC_API_BASE_URL;
  if (!configured || !configured.trim()) {
    throw new ApiClientError(
      "API_BASE_URL_MISSING",
      "Backend API URL is not configured. Set NEXT_PUBLIC_API_BASE_URL in frontend/.env.local.",
      0
    );
  }
  return configured.trim().replace(/\/+$/, "");
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null && !Array.isArray(value);
}

function isString(value: unknown): value is string {
  return typeof value === "string";
}

function isValidBriefResponse(value: unknown): value is BriefResponse {
  if (!isObject(value)) return false;
  return (
    isString(value.id) &&
    isString(value.source_text) &&
    isString(value.source_sha256) &&
    isObject(value.overview) &&
    Array.isArray(value.requirements) &&
    Array.isArray(value.missing_info) &&
    isObject(value.cues) &&
    Array.isArray(value.deliverables) &&
    Array.isArray(value.questions) &&
    isObject(value.verification_summary) &&
    isObject(value.provider_metadata)
  );
}

function isValidBriefDetail(value: unknown): value is BriefDetailResponse {
  if (!isObject(value)) return false;
  if (
    !isString(value.id) ||
    !isString(value.source_text) ||
    !isString(value.source_sha256) ||
    typeof value.generation_count !== "number"
  ) {
    return false;
  }
  if (value.latest_brief !== null && !isValidBriefResponse(value.latest_brief)) {
    return false;
  }
  return true;
}

function isValidBriefSummaryList(value: unknown): value is BriefSummaryResponse[] {
  if (!Array.isArray(value)) return false;
  return value.every(
    (item) =>
      isObject(item) &&
      isString(item.id) &&
      isString(item.source_sha256) &&
      typeof item.generation_count === "number"
  );
}

function isValidHistoryList(
  value: unknown
): value is GenerationHistoryItemResponse[] {
  if (!Array.isArray(value)) return false;
  return value.every(
    (item) =>
      isObject(item) &&
      isString(item.id) &&
      isString(item.brief_id) &&
      isString(item.source_sha256) &&
      isString(item.provider_name)
  );
}

function isValidGenerationDetail(value: unknown): value is GenerationDetailResponse {
  if (!isObject(value)) return false;
  return (
    isString(value.id) &&
    isString(value.brief_id) &&
    isString(value.source_sha256) &&
    isString(value.provider_name) &&
    isValidBriefResponse(value.brief_response)
  );
}

function isValidHealth(value: unknown): value is HealthResponse {
  if (!isObject(value)) return false;
  return (
    isString(value.status) &&
    isString(value.database) &&
    isString(value.engine) &&
    isString(value.environment)
  );
}

function parseErrorPayload(raw: unknown, status: number): ApiClientError {
  if (isObject(raw) && isObject(raw.error)) {
    const err = (raw as unknown as ApiErrorResponse).error;
    const code = isString(err.code) ? err.code : `HTTP_${status}`;
    const message = isString(err.message)
      ? err.message
      : "The backend returned an error while processing your request.";
    return new ApiClientError(code, message, status);
  }
  if (status === 404) {
    return new ApiClientError("NOT_FOUND", "The requested resource was not found.", 404);
  }
  if (status >= 500) {
    return new ApiClientError(
      "SERVER_ERROR",
      "The backend encountered an unexpected error. Please try again.",
      status
    );
  }
  return new ApiClientError(
    `HTTP_${status}`,
    "The request could not be completed.",
    status
  );
}

async function requestJson<T>(
  path: string,
  init: RequestInit,
  validator: (value: unknown) => value is T,
  options?: ApiClientOptions
): Promise<T> {
  const baseUrl = (options?.baseUrl ?? getApiBaseUrl()).replace(/\/+$/, "");
  const fetchFn = options?.fetchImpl ?? fetch;
  const timeoutMs = options?.timeoutMs ?? DEFAULT_TIMEOUT_MS;

  const controller = new AbortController();
  const timer = setTimeout(() => controller.abort(), timeoutMs);

  let response: Response;
  try {
    response = await fetchFn(`${baseUrl}${path}`, {
      ...init,
      headers: {
        "Content-Type": "application/json",
        ...(init.headers ?? {}),
      },
      signal: controller.signal,
    });
  } catch (err) {
    clearTimeout(timer);
    if (err instanceof Error && err.name === "AbortError") {
      throw new ApiClientError(
        "TIMEOUT",
        "The request timed out while waiting for the backend server.",
        0
      );
    }
    throw new ApiClientError(
      "NETWORK_ERROR",
      "Could not reach the BriefReady backend. Check that the API server is running.",
      0
    );
  } finally {
    clearTimeout(timer);
  }

  let data: unknown;
  try {
    data = await response.json();
  } catch {
    if (!response.ok) {
      throw parseErrorPayload(null, response.status);
    }
    throw new ApiClientError(
      "INVALID_JSON",
      "The backend returned an unreadable response (invalid JSON).",
      response.status
    );
  }

  if (!response.ok) {
    throw parseErrorPayload(data, response.status);
  }

  if (!validator(data)) {
    throw new ApiClientError(
      "MALFORMED_RESPONSE",
      "The backend response did not match the expected BriefReady data contract.",
      response.status
    );
  }

  return data;
}

export function checkHealth(options?: ApiClientOptions): Promise<HealthResponse> {
  return requestJson("/api/health", { method: "GET" }, isValidHealth, options);
}

export function createBrief(
  payload: CreateBriefRequest,
  options?: ApiClientOptions
): Promise<BriefDetailResponse> {
  return requestJson(
    "/api/briefs",
    {
      method: "POST",
      body: JSON.stringify(payload),
    },
    isValidBriefDetail,
    options
  );
}

export function listBriefs(
  options?: ApiClientOptions
): Promise<BriefSummaryResponse[]> {
  return requestJson(
    "/api/briefs",
    { method: "GET" },
    isValidBriefSummaryList,
    options
  );
}

export function getBrief(
  briefId: string,
  options?: ApiClientOptions
): Promise<BriefDetailResponse> {
  return requestJson(
    `/api/briefs/${encodeURIComponent(briefId)}`,
    { method: "GET" },
    isValidBriefDetail,
    options
  );
}

export function generateBrief(
  briefId: string,
  options?: ApiClientOptions
): Promise<BriefResponse> {
  return requestJson(
    `/api/briefs/${encodeURIComponent(briefId)}/generate`,
    { method: "POST" },
    isValidBriefResponse,
    options
  );
}

export function listBriefHistory(
  briefId: string,
  options?: ApiClientOptions
): Promise<GenerationHistoryItemResponse[]> {
  return requestJson(
    `/api/briefs/${encodeURIComponent(briefId)}/history`,
    { method: "GET" },
    isValidHistoryList,
    options
  );
}

export function getBriefGeneration(
  briefId: string,
  generationId: string,
  options?: ApiClientOptions
): Promise<GenerationDetailResponse> {
  return requestJson(
    `/api/briefs/${encodeURIComponent(briefId)}/history/${encodeURIComponent(
      generationId
    )}`,
    { method: "GET" },
    isValidGenerationDetail,
    options
  );
}
