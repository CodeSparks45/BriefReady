"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import {
  AlertCircle,
  ArrowLeft,
  Loader2,
  Play,
  RefreshCw,
} from "lucide-react";
import type { BriefResponse, UpdateBriefRequest } from "@/lib/types";
import {
  ApiClientError,
  generateBrief,
  getBrief,
  getBriefGeneration,
  listBriefHistory,
  type BriefDetailResponse,
  type GenerationHistoryItemResponse,
} from "@/lib/api";
import { applyLocalEdit } from "@/lib/draft-state";
import { exportBrief } from "@/lib/exporters";
import { BriefWorkspace } from "@/components/brief/BriefWorkspace";
import { Button } from "@/components/ui/button";
import { Card, CardContent } from "@/components/ui/card";

export default function BriefDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const briefId = params?.id ?? "";

  const [detail, setDetail] = React.useState<BriefDetailResponse | null>(null);
  const [history, setHistory] = React.useState<GenerationHistoryItemResponse[]>([]);
  const [activeGenerationId, setActiveGenerationId] = React.useState<string | null>(
    null
  );
  const [serverSnapshot, setServerSnapshot] = React.useState<BriefResponse | null>(
    null
  );
  const [draftBrief, setDraftBrief] = React.useState<BriefResponse | null>(null);
  const [hasLocalEdits, setHasLocalEdits] = React.useState(false);

  const [isLoading, setIsLoading] = React.useState(true);
  const [loadError, setLoadError] = React.useState<string | null>(null);
  const [actionError, setActionError] = React.useState<string | null>(null);
  const [isGenerating, setIsGenerating] = React.useState(false);
  const [isLoadingGeneration, setIsLoadingGeneration] = React.useState(false);

  const loadBriefAndHistory = React.useCallback(async () => {
    if (!briefId) return;
    setIsLoading(true);
    setLoadError(null);
    setActionError(null);

    try {
      const [briefDetail, histItems] = await Promise.all([
        getBrief(briefId),
        listBriefHistory(briefId),
      ]);
      setDetail(briefDetail);
      setHistory(histItems);
      setServerSnapshot(briefDetail.latest_brief);
      setDraftBrief(briefDetail.latest_brief);
      setActiveGenerationId(histItems[0]?.id ?? null);
      setHasLocalEdits(false);
    } catch (err) {
      setDetail(null);
      setServerSnapshot(null);
      setDraftBrief(null);
      setHistory([]);
      setLoadError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load this brief from the backend."
      );
    } finally {
      setIsLoading(false);
    }
  }, [briefId]);

  React.useEffect(() => {
    void loadBriefAndHistory();
  }, [loadBriefAndHistory]);

  async function handleGenerate() {
    if (!briefId || isGenerating) return;
    setIsGenerating(true);
    setActionError(null);
    try {
      const generated = await generateBrief(briefId);
      const [updatedDetail, histItems] = await Promise.all([
        getBrief(briefId),
        listBriefHistory(briefId),
      ]);
      setDetail(updatedDetail);
      setHistory(histItems);
      setServerSnapshot(generated);
      setDraftBrief(generated);
      setActiveGenerationId(histItems[0]?.id ?? null);
      setHasLocalEdits(false);
    } catch (err) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : "Failed to generate brief. Please try again."
      );
    } finally {
      setIsGenerating(false);
    }
  }

  async function handleSelectGeneration(generationId: string) {
    if (!briefId || isLoadingGeneration) return;
    setIsLoadingGeneration(true);
    setActionError(null);
    try {
      const genDetail = await getBriefGeneration(briefId, generationId);
      setServerSnapshot(genDetail.brief_response);
      setDraftBrief(genDetail.brief_response);
      setActiveGenerationId(genDetail.id);
      setHasLocalEdits(false);
    } catch (err) {
      setActionError(
        err instanceof ApiClientError
          ? err.message
          : "Could not load the selected generation snapshot."
      );
    } finally {
      setIsLoadingGeneration(false);
    }
  }

  function handleUpdateLocal(patch: UpdateBriefRequest) {
    setDraftBrief((current) => {
      if (!current) return current;
      return applyLocalEdit(current, patch);
    });
    setHasLocalEdits(true);
  }

  function handleDiscardLocalEdits() {
    if (!serverSnapshot) return;
    setDraftBrief(serverSnapshot);
    setHasLocalEdits(false);
  }

  if (isLoading) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <div className="flex items-center gap-2.5 text-sm text-muted">
          <Loader2 className="h-4 w-4 animate-spin" />
          Loading brief from backend…
        </div>
      </div>
    );
  }

  if (loadError || !detail) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <Card className="max-w-md w-full">
          <CardContent className="p-6 text-center space-y-4">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-review-bg text-review">
              <AlertCircle className="h-5 w-5" />
            </div>
            <div className="space-y-1.5">
              <h1 className="text-base font-semibold text-foreground">
                Could not load brief
              </h1>
              <p className="text-xs text-muted leading-relaxed">
                {loadError || "The requested brief could not be found."}
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-2 justify-center pt-1">
              <Button
                variant="outline"
                size="sm"
                onClick={() => void loadBriefAndHistory()}
              >
                <RefreshCw className="h-3.5 w-3.5" />
                Retry
              </Button>
              <Link
                href="/"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-primary-hover"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Home
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  if (!draftBrief) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <Card className="max-w-lg w-full">
          <CardContent className="p-6 space-y-4">
            <div className="space-y-1">
              <h1 className="text-base font-semibold text-foreground">
                {detail.title || "Saved Brief (Not Generated Yet)"}
              </h1>
              <p className="text-xs text-muted leading-relaxed">
                Your original client request is saved safely. Generate the initial evidence-backed brief to inspect requirements, gaps, and questions.
              </p>
            </div>
            <div className="rounded-lg border border-border bg-slate-50 p-3 text-xs text-foreground whitespace-pre-wrap break-words max-h-48 overflow-y-auto">
              {detail.source_text}
            </div>
            {actionError && (
              <div
                role="alert"
                className="flex items-start gap-2 rounded-lg border border-review-border bg-review-bg px-3 py-2 text-xs text-review"
              >
                <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" />
                <span>{actionError}</span>
              </div>
            )}
            <div className="flex flex-col sm:flex-row gap-2 justify-end">
              <Link
                href="/"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-border-strong bg-surface px-4 py-2 text-xs font-medium text-foreground hover:bg-surface-muted"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Home
              </Link>
              <Button
                size="sm"
                disabled={isGenerating}
                onClick={() => void handleGenerate()}
              >
                {isGenerating ? (
                  <>
                    <Loader2 className="h-3.5 w-3.5 animate-spin" />
                    Generating…
                  </>
                ) : (
                  <>
                    <Play className="h-3.5 w-3.5" />
                    Generate Brief Now
                  </>
                )}
              </Button>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <BriefWorkspace
      brief={draftBrief}
      onUpdateBrief={handleUpdateLocal}
      onDiscardLocalEdits={handleDiscardLocalEdits}
      onRegenerate={() => void handleGenerate()}
      onExport={(format) =>
        exportBrief(draftBrief, format, {
          hasLocalEdits,
          generationId: activeGenerationId,
        })
      }
      onBack={() => router.push("/")}
      history={history}
      activeGenerationId={activeGenerationId}
      onSelectGeneration={(genId) => void handleSelectGeneration(genId)}
      isLoadingGeneration={isLoadingGeneration}
      isRegenerating={isGenerating}
      hasUnsavedLocalEdits={hasLocalEdits}
      error={actionError}
    />
  );
}
