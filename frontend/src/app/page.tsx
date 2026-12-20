"use client";

import * as React from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import {
  AlertCircle,
  CheckCircle2,
  Clock,
  FileSearch,
  HelpCircle,
  Loader2,
  MessageSquareText,
  RefreshCw,
  ShieldCheck,
} from "lucide-react";
import type { GenerateBriefRequest } from "@/lib/types";
import {
  ApiClientError,
  createBrief,
  generateBrief,
  listBriefs,
  type BriefSummaryResponse,
} from "@/lib/api";
import { RequestInputForm } from "@/components/input/RequestInputForm";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { formatIsoDate } from "@/lib/utils";

export default function HomePage() {
  const router = useRouter();
  const [isSubmitting, setIsSubmitting] = React.useState(false);
  const [submitLabel, setSubmitLabel] = React.useState("Creating brief…");
  const [submitError, setSubmitError] = React.useState<string | null>(null);

  const [savedBriefs, setSavedBriefs] = React.useState<BriefSummaryResponse[]>([]);
  const [isLoadingList, setIsLoadingList] = React.useState(true);
  const [listError, setListError] = React.useState<string | null>(null);

  const loadSavedBriefs = React.useCallback(async () => {
    setIsLoadingList(true);
    setListError(null);
    try {
      const items = await listBriefs();
      setSavedBriefs(items);
    } catch (err) {
      setSavedBriefs([]);
      setListError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load saved briefs from the backend."
      );
    } finally {
      setIsLoadingList(false);
    }
  }, []);

  React.useEffect(() => {
    void loadSavedBriefs();
  }, [loadSavedBriefs]);

  async function handleGenerate(payload: GenerateBriefRequest) {
    if (isSubmitting) return;
    setSubmitError(null);
    setIsSubmitting(true);
    setSubmitLabel("Saving request…");

    try {
      const created = await createBrief({
        source_text: payload.source_text,
        title: payload.title ?? null,
      });

      setSubmitLabel("Generating & verifying brief…");
      await generateBrief(created.id);

      router.push(`/briefs/${encodeURIComponent(created.id)}`);
    } catch (err) {
      setSubmitError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to create and generate brief. Please try again."
      );
      // Refresh list in case create succeeded before generate failed
      void loadSavedBriefs();
    } finally {
      setIsSubmitting(false);
    }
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

          <Badge variant="outline" className="hidden sm:inline-flex">
            Rules Engine • v1.0.0
          </Badge>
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
            submitLabel={submitLabel}
            error={submitError}
          />
        </section>

        {/* Saved Briefs from FastAPI */}
        <section aria-label="Saved briefs" className="space-y-3">
          <div className="flex items-center justify-between gap-2">
            <h2 className="text-sm font-semibold text-foreground">
              Saved Briefs
            </h2>
            <Button
              variant="ghost"
              size="sm"
              onClick={() => void loadSavedBriefs()}
              disabled={isLoadingList}
            >
              <RefreshCw
                className={`h-3.5 w-3.5 ${isLoadingList ? "animate-spin" : ""}`}
              />
              Refresh
            </Button>
          </div>

          {isLoadingList ? (
            <div className="flex items-center justify-center gap-2 rounded-xl border border-border bg-surface px-4 py-8 text-xs text-subtle">
              <Loader2 className="h-4 w-4 animate-spin" />
              Loading saved briefs…
            </div>
          ) : listError ? (
            <div
              role="alert"
              className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3 rounded-xl border border-review-border bg-review-bg px-4 py-3.5 text-xs text-review"
            >
              <div className="flex items-start gap-2">
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{listError}</span>
              </div>
              <Button
                variant="outline"
                size="sm"
                onClick={() => void loadSavedBriefs()}
              >
                Retry
              </Button>
            </div>
          ) : savedBriefs.length === 0 ? (
            <div className="rounded-xl border border-dashed border-border-strong bg-surface px-4 py-8 text-center text-xs text-subtle">
              No saved briefs yet. Submit a project request above to create and verify your first brief.
            </div>
          ) : (
            <div className="grid gap-2.5 sm:grid-cols-2">
              {savedBriefs.map((item) => (
                <Link
                  key={item.id}
                  href={`/briefs/${encodeURIComponent(item.id)}`}
                  className="rounded-xl border border-border bg-surface p-4 transition-colors hover:border-border-strong hover:bg-slate-50 space-y-2"
                >
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-sm font-medium text-foreground truncate">
                      {item.title || "Untitled Project Brief"}
                    </span>
                    <Badge variant="neutral" className="shrink-0">
                      {item.generation_count} run{item.generation_count === 1 ? "" : "s"}
                    </Badge>
                  </div>
                  <div className="flex items-center gap-1.5 text-[11px] text-subtle">
                    <Clock className="h-3 w-3" />
                    <span>{formatIsoDate(item.updated_at)}</span>
                  </div>
                </Link>
              ))}
            </div>
          )}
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
