"use client";

import * as React from "react";
import Link from "next/link";
import { useParams, useRouter } from "next/navigation";
import { ArrowLeft, Database } from "lucide-react";
import type { BriefResponse, UpdateBriefRequest } from "@/lib/types";
import {
  PREVIEW_BRIEF_ID,
  buildBakeryPresentationBrief,
  computeVerificationSummary,
} from "@/lib/sample-presentation-data";
import { exportBrief } from "@/lib/exporters";
import { BriefWorkspace } from "@/components/brief/BriefWorkspace";
import { Card, CardContent } from "@/components/ui/card";

export default function BriefDetailPage() {
  const params = useParams<{ id: string }>();
  const router = useRouter();
  const id = params?.id;

  const isSamplePreview = id === PREVIEW_BRIEF_ID;

  const [brief, setBrief] = React.useState<BriefResponse | null>(() =>
    isSamplePreview ? buildBakeryPresentationBrief() : null
  );
  const [hasUnsavedLocalEdits, setHasUnsavedLocalEdits] = React.useState(false);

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

  if (!brief) {
    return (
      <div className="min-h-screen bg-background flex items-center justify-center p-4">
        <Card className="max-w-md w-full">
          <CardContent className="p-6 text-center space-y-4">
            <div className="mx-auto flex h-10 w-10 items-center justify-center rounded-full bg-surface-muted text-subtle">
              <Database className="h-5 w-5" />
            </div>
            <div className="space-y-1.5">
              <h1 className="text-base font-semibold text-foreground">
                Brief persistence is not connected yet
              </h1>
              <p className="text-xs text-muted leading-relaxed">
                This is the Phase 1 UI preview. Loading arbitrary brief IDs (
                <code className="font-mono text-[11px]">{id}</code>) will be enabled when the FastAPI backend and database connect in Phases 2–6.
              </p>
            </div>
            <div className="flex flex-col sm:flex-row gap-2 justify-center pt-1">
              <Link
                href="/"
                className="inline-flex items-center justify-center gap-1.5 rounded-lg border border-border-strong bg-surface px-4 py-2 text-xs font-medium text-foreground hover:bg-surface-muted"
              >
                <ArrowLeft className="h-3.5 w-3.5" />
                Back to Home
              </Link>
              <Link
                href={`/briefs/${PREVIEW_BRIEF_ID}`}
                className="inline-flex items-center justify-center rounded-lg bg-primary px-4 py-2 text-xs font-medium text-white hover:bg-primary-hover"
              >
                Open Sample Brief
              </Link>
            </div>
          </CardContent>
        </Card>
      </div>
    );
  }

  return (
    <BriefWorkspace
      brief={brief}
      onUpdateBrief={handleUpdateBrief}
      onApprove={handleApprove}
      onExport={(format) => exportBrief(brief, format)}
      onBack={() => router.push("/")}
      isPreviewMode
      hasUnsavedLocalEdits={hasUnsavedLocalEdits}
    />
  );
}
