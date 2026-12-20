"use client";

import * as React from "react";
import { AlertCircle, ArrowRight, FileText, Loader2 } from "lucide-react";
import type { GenerateBriefRequest } from "@/lib/types";
import {
  MAX_SOURCE_CHARS,
  SAMPLE_PROMPTS,
  type SamplePrompt,
} from "@/lib/samples";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Textarea } from "@/components/ui/textarea";
import { cn } from "@/lib/utils";

export interface RequestInputFormProps {
  onSubmit: (payload: GenerateBriefRequest) => void | Promise<void>;
  isSubmitting: boolean;
  submitLabel?: string;
  error: string | null;
  maxChars?: number;
}

export function RequestInputForm({
  onSubmit,
  isSubmitting,
  submitLabel = "Creating & Generating Brief…",
  error,
  maxChars = MAX_SOURCE_CHARS,
}: RequestInputFormProps) {
  const [title, setTitle] = React.useState("");
  const [sourceText, setSourceText] = React.useState("");
  const [validationError, setValidationError] = React.useState<string | null>(
    null
  );

  const charCount = sourceText.length;
  const isOverLimit = charCount > maxChars;
  const displayError = validationError || error;

  function applySample(sample: SamplePrompt) {
    setTitle(sample.title);
    setSourceText(sample.text);
    setValidationError(null);
  }

  async function handleSubmit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSubmitting) return;
    const trimmed = sourceText.trim();
    if (!trimmed) {
      setValidationError(
        "Paste or enter a client project request before generating a brief."
      );
      return;
    }
    if (trimmed.length < 15) {
      setValidationError(
        "Please provide a little more detail (at least 15 characters) so requirements can be analyzed."
      );
      return;
    }
    if (isOverLimit) {
      setValidationError(
        `Request exceeds the ${maxChars.toLocaleString()} character limit.`
      );
      return;
    }
    setValidationError(null);
    await onSubmit({
      source_text: sourceText,
      title: title.trim() || null,
    });
  }

  return (
    <form
      onSubmit={handleSubmit}
      className="rounded-2xl border border-border bg-surface p-5 sm:p-6 shadow-[0_2px_8px_rgba(15,23,42,0.04)]"
      noValidate
    >
      <div className="mb-4 flex flex-col gap-2 sm:flex-row sm:items-center sm:justify-between">
        <span className="text-xs font-medium text-muted">
          Try a sample request:
        </span>
        <div className="flex flex-wrap gap-2">
          {SAMPLE_PROMPTS.map((sample) => (
            <button
              key={sample.id}
              type="button"
              onClick={() => applySample(sample)}
              disabled={isSubmitting}
              className="inline-flex items-center gap-1.5 rounded-full border border-border-strong bg-surface-muted px-3 py-1 text-xs font-medium text-foreground transition-colors hover:border-slate-400 hover:bg-slate-200/70 disabled:opacity-50 cursor-pointer"
            >
              <FileText className="h-3.5 w-3.5 text-subtle" />
              {sample.label}
            </button>
          ))}
        </div>
      </div>

      <div className="space-y-4">
        <div>
          <label
            htmlFor="project-title"
            className="mb-1.5 block text-xs font-medium text-foreground"
          >
            Project title <span className="font-normal text-subtle">(optional)</span>
          </label>
          <Input
            id="project-title"
            name="title"
            value={title}
            onChange={(e) => setTitle(e.target.value)}
            placeholder="e.g., Bakery Website & Online Order Page"
            maxLength={200}
            disabled={isSubmitting}
          />
        </div>

        <div>
          <div className="mb-1.5 flex items-center justify-between gap-2">
            <label
              htmlFor="source-text"
              className="block text-xs font-medium text-foreground"
            >
              Client project request
            </label>
            <span
              className={cn(
                "font-mono text-[11px]",
                isOverLimit ? "text-review font-semibold" : "text-subtle"
              )}
              aria-live="polite"
            >
              {charCount.toLocaleString()} / {maxChars.toLocaleString()}
            </span>
          </div>
          <Textarea
            id="source-text"
            name="source_text"
            rows={7}
            value={sourceText}
            onChange={(e) => {
              setSourceText(e.target.value);
              if (validationError) setValidationError(null);
            }}
            placeholder='Example: "Need a modern website for my bakery. Keep it simple. It should have a menu and an order page. Budget around 30k. Need it ASAP. I will send the logo later."'
            disabled={isSubmitting}
            aria-invalid={Boolean(displayError)}
            aria-describedby={displayError ? "request-form-error" : "request-form-hint"}
          />
          <p id="request-form-hint" className="mt-1.5 text-[11px] text-subtle">
            Original text is preserved verbatim and never altered when you edit the generated brief.
          </p>
        </div>

        {displayError && (
          <div
            id="request-form-error"
            role="alert"
            className="flex items-start gap-2 rounded-lg border border-review-border bg-review-bg px-3.5 py-2.5 text-xs text-review"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{displayError}</span>
          </div>
        )}

        <div className="flex flex-col-reverse gap-3 pt-1 sm:flex-row sm:items-center sm:justify-between">
          <p className="text-[11px] text-subtle">
            Creates a persisted brief via FastAPI and runs deterministic evidence verification.
          </p>
          <Button
            type="submit"
            size="lg"
            disabled={isSubmitting || isOverLimit}
            className="w-full sm:w-auto"
          >
            {isSubmitting ? (
              <>
                <Loader2 className="h-4 w-4 animate-spin" />
                {submitLabel}
              </>
            ) : (
              <>
                Generate Project Brief
                <ArrowRight className="h-4 w-4" />
              </>
            )}
          </Button>
        </div>
      </div>
    </form>
  );
}
