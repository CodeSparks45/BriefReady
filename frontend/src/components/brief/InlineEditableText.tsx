"use client";

import * as React from "react";
import { Check, Pencil, X } from "lucide-react";
import { Button } from "@/components/ui/button";
import { cn } from "@/lib/utils";

export interface InlineEditableTextProps {
  value: string;
  onSave: (nextValue: string) => void;
  label: string;
  multiline?: boolean;
  className?: string;
  inputClassName?: string;
  placeholder?: string;
  disabled?: boolean;
}

export function InlineEditableText({
  value,
  onSave,
  label,
  multiline = false,
  className,
  inputClassName,
  placeholder,
  disabled = false,
}: InlineEditableTextProps) {
  const [editing, setEditing] = React.useState(false);
  const [draft, setDraft] = React.useState(value);

  React.useEffect(() => {
    setDraft(value);
  }, [value]);

  function commit() {
    const trimmed = draft.trim();
    if (trimmed && trimmed !== value) {
      onSave(trimmed);
    } else {
      setDraft(value);
    }
    setEditing(false);
  }

  function cancel() {
    setDraft(value);
    setEditing(false);
  }

  if (editing) {
    return (
      <div className="flex flex-col gap-1.5">
        {multiline ? (
          <textarea
            aria-label={label}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") cancel();
              if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) commit();
            }}
            rows={3}
            autoFocus
            className={cn(
              "w-full rounded-md border border-accent bg-surface px-2.5 py-1.5 text-sm text-foreground leading-relaxed",
              inputClassName
            )}
          />
        ) : (
          <input
            aria-label={label}
            value={draft}
            onChange={(e) => setDraft(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Escape") cancel();
              if (e.key === "Enter") commit();
            }}
            autoFocus
            className={cn(
              "w-full rounded-md border border-accent bg-surface px-2.5 py-1 text-sm text-foreground",
              inputClassName
            )}
          />
        )}
        <div className="flex items-center gap-1.5">
          <Button type="button" size="sm" onClick={commit}>
            <Check className="h-3.5 w-3.5" />
            Save
          </Button>
          <Button type="button" size="sm" variant="ghost" onClick={cancel}>
            <X className="h-3.5 w-3.5" />
            Cancel
          </Button>
          {multiline && (
            <span className="text-[10px] text-subtle ml-1">Ctrl+Enter to save</span>
          )}
        </div>
      </div>
    );
  }

  return (
    <div className={cn("group flex items-start gap-2", className)}>
      <span className={cn("flex-1 min-w-0", !value && "italic text-subtle")}>
        {value || placeholder || "Not specified"}
      </span>
      {!disabled && (
        <button
          type="button"
          onClick={() => setEditing(true)}
          aria-label={`Edit ${label}`}
          className="mt-0.5 shrink-0 rounded p-1 text-subtle opacity-60 transition-all hover:bg-surface-muted hover:text-foreground group-hover:opacity-100 cursor-pointer"
        >
          <Pencil className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}
