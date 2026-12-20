"use client";

import { FileQuestion } from "lucide-react";
import type { MissingInfoItem } from "@/lib/types";
import { Badge } from "@/components/ui/badge";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { InlineEditableText } from "@/components/brief/InlineEditableText";

export interface MissingInfoSectionProps {
  id?: string;
  items: MissingInfoItem[];
  onUpdateItem: (updated: MissingInfoItem) => void;
}

export function MissingInfoSection({
  id,
  items,
  onUpdateItem,
}: MissingInfoSectionProps) {
  return (
    <Card id={id} className="scroll-mt-24">
      <CardHeader>
        <div className="flex items-center justify-between gap-2">
          <div className="flex items-center gap-2">
            <FileQuestion className="h-4 w-4 text-missing" />
            <CardTitle>Missing Information</CardTitle>
          </div>
          <Badge variant="missing">{items.length}</Badge>
        </div>
        <CardDescription>
          Critical implementation details absent from the client request. These intentionally carry no source quotes.
        </CardDescription>
      </CardHeader>

      <CardContent className="space-y-3">
        {items.length === 0 ? (
          <p className="rounded-lg border border-dashed border-border-strong bg-surface-muted/40 px-4 py-5 text-center text-xs text-subtle">
            No missing information gaps recorded.
          </p>
        ) : (
          <div className="grid gap-3 md:grid-cols-2">
            {items.map((item) => (
              <div
                key={item.id}
                className="rounded-lg border border-missing-border/70 bg-missing-bg/35 p-4 space-y-2.5"
              >
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-1.5">
                    <span className="font-mono text-[11px] font-semibold text-missing bg-surface border border-missing-border rounded px-1.5 py-0.5">
                      {item.id}
                    </span>
                    <Badge variant="missing">MISSING</Badge>
                  </div>
                  {item.human_edited && (
                    <Badge variant="outline" className="text-[10px]">
                      Edited
                    </Badge>
                  )}
                </div>

                <div className="text-sm font-semibold text-foreground">
                  {item.category}
                </div>

                <InlineEditableText
                  label={`${item.id} description`}
                  value={item.description}
                  multiline
                  className="text-xs text-foreground leading-relaxed"
                  onSave={(next) =>
                    onUpdateItem({
                      ...item,
                      description: next,
                      human_edited: true,
                    })
                  }
                />

                <div className="space-y-1.5 border-t border-missing-border/60 pt-2 text-[11px] text-muted">
                  <p>
                    <strong className="font-medium text-foreground">
                      Why it matters:{" "}
                    </strong>
                    {item.why_it_matters}
                  </p>
                  <p>
                    <strong className="font-medium text-foreground">
                      Consequence:{" "}
                    </strong>
                    {item.consequence}
                  </p>
                </div>
              </div>
            ))}
          </div>
        )}
      </CardContent>
    </Card>
  );
}
