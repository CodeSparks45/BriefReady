"use client";

import * as React from "react";
import Link from "next/link";
import {
  CheckCircle2,
  FileSearch,
  HelpCircle,
  MessageSquareText,
  ShieldCheck,
} from "lucide-react";
import type {
  BriefResponse,
  GenerateBriefRequest,
  UpdateBriefRequest,
} from "@/lib/types";
import {
  PREVIEW_BRIEF_ID,
  buildGenericPresentationBrief,
  computeVerificationSummary,
} from "@/lib/sample-presentation-data";
import { exportBrief } from "@/lib/exporters";
import { RequestInputForm } from "@/components/input/RequestInputForm";
import { BriefWorkspace } from "@/components/brief/BriefWorkspace";
import { Badge } from "@/components/ui/badge";

export default function HomePage() {
  const [brief, setBrief] = React.useState<BriefResponse | null>(null);
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [error, setError] = React.useState<string | null>(null);
  const [hasUnsavedLocalEdits, setHasUnsavedLocalEdits] = React.useState(false);

  async function handleGenerate(payload: GenerateBriefRequest) {
    setError(null);
    setIsSubmitting(true);
    try {
      // Phase 1 UI preview ONLY — no backend, Gemini, or DB call is made here.
      await new Promise((resolve) => setTimeout(resolve, 250));
      const preview = buildGenericPresentationBrief(
        payload.source_text,
        payload.title
      );
      setBrief(preview);
      setHasUnsavedLocalEdits(false);
      window.scrollTo({ top: 0, behavior: "smooth" });
    } catch {
      setError("Could not build the UI preview brief. Please try again.");
    } finally {
      setIsSubmitting(false);
    }
  }

  function handleUpdateBrief(patch: UpdateBriefRequest) {
    setBrief((current) => {
      if (!current) return current;
      const nextRequirements = patch.requirements ?? current.requirements;
      const nextMissing = patch.missing_info ?? current.missing_info;
      return {
        ...current,
        ...patch,
        requirements: nextRequirements,
        missing_info: nextMissing,
        verification_summary: computeVerificationSummary(
          nextRequirements,
          nextMissing.length
        ),
        updated_at: new Date().toISOString(),
      };
    });
    setHasUnsavedLocalEdits(true);
  }

  function handleApprove() {
    setBrief((current) => {
      if (!current) return current;
      const now = new Date().toISOString();
      return {
        ...current,
        status: "approved",
        approved_at: now,
        updated_at: now,
      };
    });
    setHasUnsavedLocalEdits(true);
  }

  if (brief) {
    return (
      <BriefWorkspace
        brief={brief}
        onUpdateBrief={handleUpdateBrief}
        onApprove={handleApprove}
        onExport={(format) => exportBrief(brief, format)}
        onBack={() => {
          setBrief(null);
          setHasUnsavedLocalEdits(false);
        }}
        isPreviewMode
        hasUnsavedLocalEdits={hasUnsavedLocalEdits}
      />
    );
  }

  return (
    <div className="min-h-screen flex flex-col bg-background">
      {/* Header */}
      <header className="border-b border-border bg-surface">
        <div className="mx-auto flex max-w-6xl items-center justify-between gap-4 px-4 py-3.5 sm:px-6">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-primary text-white">
              <ShieldCheck className="h-4 w-4" />
            </div>
            <div>
              <div className="text-sm font-semibold tracking-tight text-foreground leading-none">
                BriefReady
              </div>
              <div className="text-[11px] text-subtle mt-0.5">
                Evidence-Backed Project Briefs
              </div>
            </div>
          </div>

          <div className="flex items-center gap-2.5">
            <Badge variant="info" className="hidden sm:inline-flex">
              Phase 1 UI Preview
            </Badge>
            <Link
              href={`/briefs/${PREVIEW_BRIEF_ID}`}
              className="rounded-md border border-border-strong bg-surface px-3 py-1.5 text-xs font-medium text-foreground transition-colors hover:bg-surface-muted whitespace-nowrap"
            >
              Open Sample Brief
            </Link>
          </div>
        </div>
      </header>

      {/* Main Hero + Input */}
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-10 sm:px-6 sm:py-14 space-y-10">
        <section className="text-center space-y-4">
          <Badge variant="outline" className="text-xs px-3 py-1">
            CodeWarriors India 2026 • BuildX
          </Badge>
          <h1 className="text-3xl font-semibold tracking-tight text-foreground sm:text-4xl lg:text-5xl leading-[1.15]">
            Turn vague project requests into clear, actionable briefs.
          </h1>
          <p className="mx-auto max-w-2xl text-sm sm:text-base text-muted leading-relaxed">
            BriefReady separates verified client statements from ambiguity and missing scope — backing every confirmed requirement with an exact quote and character span.
          </p>
        </section>

        <section aria-label="Generate project brief">
          <RequestInputForm
            onSubmit={handleGenerate}
            isSubmitting={isSubmitting}
            error={error}
          />
        </section>

        {/* Four core pillars */}
        <section
          aria-label="How BriefReady works"
          className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4"
        >
          {[
            {
              icon: CheckCircle2,
              title: "Confirmed",
              desc: "Explicit requirements grounded by exact verbatim quotes and character offsets.",
              tone: "text-confirmed",
            },
            {
              icon: HelpCircle,
              title: "Unclear",
              desc: "Vague phrasing flagged with explanations of what needs client precision.",
              tone: "text-unclear",
            },
            {
              icon: FileSearch,
              title: "Evidence Review",
              desc: "Unverified or ambiguous quotes downgraded to NEEDS_REVIEW instead of assumed.",
              tone: "text-review",
            },
            {
              icon: MessageSquareText,
              title: "P1 / P2 / P3 Questions",
              desc: "Structured clarification questions covering blockers, details, and polish.",
              tone: "text-accent",
            },
          ].map((item) => {
            const Icon = item.icon;
            return (
              <div
                key={item.title}
                className="rounded-xl border border-border bg-surface p-4 space-y-2"
              >
                <Icon className={`h-4 w-4 ${item.tone}`} />
                <h2 className="text-xs font-semibold text-foreground">
                  {item.title}
                </h2>
                <p className="text-xs text-subtle leading-relaxed">
                  {item.desc}
                </p>
              </div>
            );
          })}
        </section>
      </main>

      <footer className="border-t border-border bg-surface py-4 px-4 text-center text-xs text-subtle">
        BriefReady does not turn assumptions into facts. It turns uncertainty into questions.
      </footer>
    </div>
  );
}
