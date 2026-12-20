"use client";

import * as React from "react";
import {
  AlertCircle,
  ArrowLeft,
  Download,
  FileJson,
  FileText,
  History,
  Info,
  Layers,
  RefreshCw,
  RotateCcw,
} from "lucide-react";
import type {
  BriefResponse,
  ClarificationQuestion,
  DeliverableItem,
  EvidenceRecord,
  MissingInfoItem,
  RequirementCategory,
  RequirementItem,
  UpdateBriefRequest,
} from "@/lib/types";
import type { GenerationHistoryItemResponse } from "@/lib/api";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineEditableText } from "@/components/brief/InlineEditableText";
import { RequirementSection } from "@/components/brief/RequirementSection";
import { MissingInfoSection } from "@/components/brief/MissingInfoSection";
import { CuesSection } from "@/components/brief/CuesSection";
import { DeliverablesChecklist } from "@/components/brief/DeliverablesChecklist";
import { QuestionsSection } from "@/components/brief/QuestionsSection";
import { SourceTextViewer } from "@/components/brief/SourceTextViewer";
import { cn, formatIsoDate } from "@/lib/utils";

export interface BriefWorkspaceProps {
  brief: BriefResponse;
  onUpdateBrief: (patch: UpdateBriefRequest) => void | Promise<void>;
  onDiscardLocalEdits?: () => void;
  onRegenerate?: () => void | Promise<void>;
  onExport: (format: "md" | "json") => void;
  onBack?: () => void;
  history?: GenerationHistoryItemResponse[];
  activeGenerationId?: string | null;
  onSelectGeneration?: (generationId: string) => void | Promise<void>;
  isLoadingGeneration?: boolean;
  isRegenerating?: boolean;
  hasUnsavedLocalEdits?: boolean;
  error?: string | null;
}

const SECTION_LINKS = [
  { id: "overview", label: "Overview" },
  { id: "confirmed", label: "Confirmed" },
  { id: "unclear", label: "Unclear" },
  { id: "missing", label: "Missing" },
  { id: "review", label: "Needs Review" },
  { id: "cues", label: "Cues" },
  { id: "deliverables", label: "Deliverables" },
  { id: "questions", label: "Questions" },
] as const;

export function BriefWorkspace({
  brief,
  onUpdateBrief,
  onDiscardLocalEdits,
  onRegenerate,
  onExport,
  onBack,
  history = [],
  activeGenerationId = null,
  onSelectGeneration,
  isLoadingGeneration = false,
  isRegenerating = false,
  hasUnsavedLocalEdits = false,
  error = null,
}: BriefWorkspaceProps) {
  const [activeSelection, setActiveSelection] = React.useState<{
    evidence: EvidenceRecord;
    label: string;
    category: RequirementCategory | "CUE";
  } | null>(() => {
    const firstVerified = brief.requirements.find(
      (r) => r.category === "CONFIRMED" && r.evidence.length > 0
    );
    if (!firstVerified) return null;
    return {
      evidence: firstVerified.evidence[0],
      label: firstVerified.req_code,
      category: "CONFIRMED",
    };
  });

  const [mobilePane, setMobilePane] = React.useState<"brief" | "evidence">(
    "brief"
  );
  const [exportOpen, setExportOpen] = React.useState(false);

  const confirmed = brief.requirements.filter((r) => r.category === "CONFIRMED");
  const unclear = brief.requirements.filter((r) => r.category === "UNCLEAR");
  const needsReview = brief.requirements.filter(
    (r) => r.category === "NEEDS_REVIEW"
  );

  function handleSelectEvidence(
    evidence: EvidenceRecord,
    label: string,
    category: RequirementCategory | "CUE"
  ) {
    setActiveSelection({ evidence, label, category });
    // On mobile screens, switch straight to the evidence tab so feedback is immediate
    if (typeof window !== "undefined" && window.innerWidth < 1024) {
      setMobilePane("evidence");
    }
  }

  function handleUpdateRequirement(updated: RequirementItem) {
    const nextRequirements = brief.requirements.map((r) =>
      r.id === updated.id ? updated : r
    );
    onUpdateBrief({ requirements: nextRequirements });
  }

  function handleUpdateMissing(updated: MissingInfoItem) {
    const nextMissing = brief.missing_info.map((m) =>
      m.id === updated.id ? updated : m
    );
    onUpdateBrief({ missing_info: nextMissing });
  }

  function handleUpdateDeliverable(updated: DeliverableItem) {
    const nextDeliverables = brief.deliverables.map((d) =>
      d.id === updated.id ? updated : d
    );
    onUpdateBrief({ deliverables: nextDeliverables });
  }

  function handleUpdateQuestion(updated: ClarificationQuestion) {
    const nextQuestions = brief.questions.map((q) =>
      q.id === updated.id ? updated : q
    );
    onUpdateBrief({ questions: nextQuestions });
  }

  return (
    <div className="min-h-screen bg-background">
      {/* Top Action Header */}
      <header className="sticky top-0 z-30 border-b border-border bg-surface/95 backdrop-blur">
        <div className="mx-auto flex max-w-7xl flex-col gap-3 px-4 py-3 sm:px-6 lg:flex-row lg:items-center lg:justify-between">
          <div className="flex items-start gap-3 min-w-0">
            {onBack && (
              <Button
                variant="outline"
                size="sm"
                onClick={onBack}
                className="shrink-0 mt-0.5"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                New Brief
              </Button>
            )}
            <div className="min-w-0 flex-1">
              <div className="flex flex-wrap items-center gap-2">
                <InlineEditableText
                  label="brief title"
                  value={brief.title || brief.overview.project_name || "Untitled Brief"}
                  className="text-base font-semibold text-foreground tracking-tight"
                  onSave={(next) => onUpdateBrief({ title: next })}
                />
                <Badge variant="unclear">
                  {brief.status === "approved" ? "Approved" : "Draft"}
                </Badge>
                {hasUnsavedLocalEdits && (
                  <Badge variant="outline" className="text-[10px]">
                    Local edit — not persisted to server
                  </Badge>
                )}
              </div>
              <p className="mt-0.5 text-[11px] text-subtle truncate">
                ID: <span className="font-mono">{brief.id}</span> • Provider:{" "}
                <span className="font-mono">
                  {brief.provider_metadata.provider_name}
                </span>
                {activeGenerationId
                  ? ` • Generation: ${activeGenerationId.slice(0, 8)}`
                  : ""}
              </p>
            </div>
          </div>

          <div className="flex flex-wrap items-center gap-2 shrink-0">
            {hasUnsavedLocalEdits && onDiscardLocalEdits && (
              <Button
                variant="outline"
                size="sm"
                onClick={onDiscardLocalEdits}
              >
                <RotateCcw className="h-3.5 w-3.5" />
                Discard local edits
              </Button>
            )}

            {onRegenerate && (
              <Button
                variant="outline"
                size="sm"
                disabled={isRegenerating || isLoadingGeneration}
                onClick={onRegenerate}
              >
                <RefreshCw
                  className={cn("h-3.5 w-3.5", isRegenerating && "animate-spin")}
                />
                {isRegenerating ? "Regenerating…" : "Regenerate"}
              </Button>
            )}

            <div className="relative">
              <Button
                variant="default"
                size="sm"
                onClick={() => setExportOpen((prev) => !prev)}
                aria-expanded={exportOpen}
                aria-haspopup="menu"
              >
                <Download className="h-3.5 w-3.5" />
                Export
              </Button>
              {exportOpen && (
                <div
                  role="menu"
                  className="absolute right-0 mt-1.5 w-52 rounded-lg border border-border bg-surface p-1 shadow-lg z-40"
                >
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setExportOpen(false);
                      onExport("md");
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-xs font-medium text-foreground hover:bg-surface-muted cursor-pointer"
                  >
                    <FileText className="h-3.5 w-3.5 text-subtle" />
                    Export Markdown (.md)
                  </button>
                  <button
                    type="button"
                    role="menuitem"
                    onClick={() => {
                      setExportOpen(false);
                      onExport("json");
                    }}
                    className="flex w-full items-center gap-2 rounded-md px-3 py-2 text-xs font-medium text-foreground hover:bg-surface-muted cursor-pointer"
                  >
                    <FileJson className="h-3.5 w-3.5 text-subtle" />
                    Export JSON (.json)
                  </button>
                </div>
              )}
            </div>
          </div>
        </div>
      </header>

      <main className="mx-auto max-w-7xl px-4 py-5 sm:px-6 space-y-5">
        {/* Honest local-only edit notice */}
        {hasUnsavedLocalEdits && (
          <div className="flex items-start gap-2.5 rounded-xl border border-blue-200 bg-accent-soft px-4 py-3 text-xs text-slate-800">
            <Info className="mt-0.5 h-4 w-4 shrink-0 text-accent" />
            <div className="leading-relaxed">
              <strong className="font-semibold">
                Local edit — not persisted to server.
              </strong>{" "}
              Your edits exist only in this browser tab and do not modify the saved backend snapshot. Export to keep a copy, or click{" "}
              <em>Discard local edits</em> to restore the original server result.
            </div>
          </div>
        )}

        {/* Generation History Selector */}
        {history.length > 0 && (
          <section
            aria-label="Generation history"
            className="rounded-xl border border-border bg-surface px-4 py-3 flex flex-col gap-2.5 sm:flex-row sm:items-center sm:justify-between"
          >
            <div className="flex items-center gap-2 text-xs font-medium text-foreground">
              <History className="h-4 w-4 text-accent" />
              <span>Generation History ({history.length})</span>
            </div>
            <div className="flex flex-wrap items-center gap-1.5">
              {history.map((item, idx) => {
                const isSelected = activeGenerationId === item.id;
                const versionLabel =
                  idx === 0 ? "Latest" : `Run #${history.length - idx}`;
                return (
                  <button
                    key={item.id}
                    type="button"
                    disabled={isLoadingGeneration}
                    onClick={() => onSelectGeneration?.(item.id)}
                    className={cn(
                      "rounded-md border px-2.5 py-1 text-[11px] font-medium transition-colors cursor-pointer disabled:opacity-50",
                      isSelected
                        ? "border-primary bg-primary text-white"
                        : "border-border bg-slate-50 text-muted hover:text-foreground hover:bg-surface-muted"
                    )}
                    title={`Generation ${item.id} • ${formatIsoDate(item.created_at)}`}
                  >
                    {versionLabel} • {formatIsoDate(item.created_at)}
                  </button>
                );
              })}
            </div>
          </section>
        )}

        {error && (
          <div
            role="alert"
            className="flex items-start gap-2 rounded-xl border border-review-border bg-review-bg px-4 py-3 text-xs text-review"
          >
            <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
            <span>{error}</span>
          </div>
        )}

        {/* Verification Summary Strip */}
        <section
          aria-label="Verification summary"
          className="grid grid-cols-2 gap-2.5 sm:grid-cols-3 lg:grid-cols-6"
        >
          {[
            {
              label: "Confirmed",
              value: brief.verification_summary.confirmed_count,
              tone: "text-confirmed",
            },
            {
              label: "Unclear",
              value: brief.verification_summary.unclear_count,
              tone: "text-unclear",
            },
            {
              label: "Missing",
              value: brief.verification_summary.missing_count,
              tone: "text-missing",
            },
            {
              label: "Needs Review",
              value: brief.verification_summary.needs_review_count,
              tone: "text-review",
            },
            {
              label: "Verified Spans",
              value: brief.verification_summary.verified_evidence_count,
              tone: "text-foreground",
            },
            {
              label: "Offset Corrected",
              value: brief.verification_summary.offset_corrected_count,
              tone: "text-accent",
            },
          ].map((stat) => (
            <div
              key={stat.label}
              className="rounded-xl border border-border bg-surface px-3.5 py-3"
            >
              <div className="text-[11px] font-medium text-subtle">
                {stat.label}
              </div>
              <div className={cn("mt-0.5 font-mono text-xl font-semibold", stat.tone)}>
                {stat.value}
              </div>
            </div>
          ))}
        </section>

        {/* Mobile Pane Toggle */}
        <div className="flex items-center gap-2 lg:hidden">
          <button
            type="button"
            onClick={() => setMobilePane("brief")}
            className={cn(
              "flex-1 rounded-lg border py-2 text-xs font-medium cursor-pointer",
              mobilePane === "brief"
                ? "border-primary bg-primary text-white"
                : "border-border bg-surface text-muted"
            )}
          >
            Project Brief
          </button>
          <button
            type="button"
            onClick={() => setMobilePane("evidence")}
            className={cn(
              "flex-1 rounded-lg border py-2 text-xs font-medium cursor-pointer",
              mobilePane === "evidence"
                ? "border-primary bg-primary text-white"
                : "border-border bg-surface text-muted"
            )}
          >
            Source Evidence
          </button>
        </div>

        {/* Section Jump Nav */}
        <nav
          aria-label="Brief sections"
          className={cn(
            "flex items-center gap-1.5 overflow-x-auto pb-1",
            mobilePane === "evidence" && "hidden lg:flex"
          )}
        >
          {SECTION_LINKS.map((link) => (
            <a
              key={link.id}
              href={`#${link.id}`}
              className="shrink-0 rounded-full border border-border bg-surface px-3 py-1 text-xs font-medium text-muted transition-colors hover:border-border-strong hover:text-foreground"
            >
              {link.label}
            </a>
          ))}
        </nav>

        {/* Split Workspace */}
        <div className="grid gap-6 lg:grid-cols-12 lg:items-start">
          {/* Left / Main Brief Content */}
          <div
            className={cn(
              "space-y-5 lg:col-span-7 xl:col-span-8 min-w-0",
              mobilePane === "evidence" && "hidden lg:block"
            )}
          >
            {/* Overview */}
            <Card id="overview" className="scroll-mt-24">
              <CardHeader>
                <div className="flex items-center gap-2">
                  <Layers className="h-4 w-4 text-accent" />
                  <CardTitle>Project Overview</CardTitle>
                </div>
              </CardHeader>
              <CardContent className="space-y-4">
                <div className="grid gap-4 sm:grid-cols-2">
                  <div>
                    <div className="text-[11px] font-medium text-subtle mb-1">
                      Project Name
                    </div>
                    <InlineEditableText
                      label="project name"
                      value={brief.overview.project_name ?? ""}
                      placeholder="Not specified"
                      className="text-sm font-medium text-foreground"
                      onSave={(next) =>
                        onUpdateBrief({
                          overview: { ...brief.overview, project_name: next },
                        })
                      }
                    />
                  </div>
                  <div>
                    <div className="text-[11px] font-medium text-subtle mb-1">
                      Intended Users
                    </div>
                    <InlineEditableText
                      label="intended users"
                      value={brief.overview.intended_users.join(", ")}
                      placeholder="Not specified"
                      className="text-sm text-foreground"
                      onSave={(next) =>
                        onUpdateBrief({
                          overview: {
                            ...brief.overview,
                            intended_users: next
                              .split(",")
                              .map((s) => s.trim())
                              .filter(Boolean),
                          },
                        })
                      }
                    />
                  </div>
                </div>

                <div>
                  <div className="text-[11px] font-medium text-subtle mb-1">
                    Purpose
                  </div>
                  <InlineEditableText
                    label="project purpose"
                    value={brief.overview.purpose}
                    multiline
                    className="text-sm text-foreground leading-relaxed"
                    onSave={(next) =>
                      onUpdateBrief({
                        overview: { ...brief.overview, purpose: next },
                      })
                    }
                  />
                </div>

                <div>
                  <div className="text-[11px] font-medium text-subtle mb-1">
                    Summary
                  </div>
                  <InlineEditableText
                    label="project summary"
                    value={brief.overview.summary}
                    multiline
                    className="text-sm text-muted leading-relaxed"
                    onSave={(next) =>
                      onUpdateBrief({
                        overview: { ...brief.overview, summary: next },
                      })
                    }
                  />
                </div>
              </CardContent>
            </Card>

            <RequirementSection
              id="confirmed"
              title="Confirmed Requirements"
              description="Explicitly stated requirements backed by verified verbatim quotes and zero-based end-exclusive character offsets."
              category="CONFIRMED"
              items={confirmed}
              activeReqCode={activeSelection?.label}
              activeQuote={activeSelection?.evidence.quote}
              onSelectEvidence={handleSelectEvidence}
              onUpdateItem={handleUpdateRequirement}
            />

            <RequirementSection
              id="unclear"
              title="Unclear Requirements"
              description="Mentioned in the request, but too vague or subjective to implement without client clarification."
              category="UNCLEAR"
              items={unclear}
              activeReqCode={activeSelection?.label}
              activeQuote={activeSelection?.evidence.quote}
              onSelectEvidence={handleSelectEvidence}
              onUpdateItem={handleUpdateRequirement}
            />

            <MissingInfoSection
              id="missing"
              items={brief.missing_info}
              onUpdateItem={handleUpdateMissing}
            />

            <RequirementSection
              id="review"
              title="Needs Review"
              description="Unverified quotes, ambiguous matches, or uncertain interpretations flagged for human judgment instead of being marked confirmed."
              category="NEEDS_REVIEW"
              items={needsReview}
              activeReqCode={activeSelection?.label}
              activeQuote={activeSelection?.evidence.quote}
              onSelectEvidence={handleSelectEvidence}
              onUpdateItem={handleUpdateRequirement}
            />

            <CuesSection
              id="cues"
              cues={brief.cues}
              onSelectEvidence={handleSelectEvidence}
            />

            <DeliverablesChecklist
              id="deliverables"
              items={brief.deliverables}
              onUpdateItem={handleUpdateDeliverable}
            />

            <QuestionsSection
              id="questions"
              items={brief.questions}
              onUpdateItem={handleUpdateQuestion}
            />
          </div>

          {/* Right / Sticky Evidence Viewer */}
          <aside
            className={cn(
              "lg:col-span-5 xl:col-span-4 lg:sticky lg:top-24 min-w-0",
              mobilePane === "brief" && "hidden lg:block"
            )}
          >
            <SourceTextViewer
              sourceText={brief.source_text}
              activeEvidence={activeSelection?.evidence ?? null}
              activeLabel={activeSelection?.label ?? null}
              activeCategory={activeSelection?.category ?? null}
              onClearSelection={() => setActiveSelection(null)}
            />
          </aside>
        </div>

        <footer className="border-t border-border pt-4 pb-8 text-center text-[11px] text-subtle">
          BriefReady does not turn assumptions into facts. It turns uncertainty into questions.
        </footer>
      </main>
    </div>
  );
}
