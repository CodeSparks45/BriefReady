import {
  AlertTriangle,
  CheckCircle2,
  HelpCircle,
  ShieldAlert,
  Wrench,
} from "lucide-react";
import type { VerificationStatus } from "@/lib/types";
import { Badge, type BadgeVariant } from "@/components/ui/badge";

interface StatusMeta {
  label: string;
  variant: BadgeVariant;
  icon: React.ComponentType<{ className?: string }>;
}

const META_MAP: Record<VerificationStatus, StatusMeta> = {
  VERIFIED: {
    label: "VERIFIED",
    variant: "confirmed",
    icon: CheckCircle2,
  },
  OFFSET_CORRECTED: {
    label: "OFFSET_CORRECTED",
    variant: "info",
    icon: Wrench,
  },
  AMBIGUOUS_MATCH: {
    label: "AMBIGUOUS_MATCH",
    variant: "review",
    icon: AlertTriangle,
  },
  UNVERIFIED_QUOTE: {
    label: "UNVERIFIED_QUOTE",
    variant: "review",
    icon: ShieldAlert,
  },
  INVALID_OFFSETS: {
    label: "INVALID_OFFSETS",
    variant: "review",
    icon: ShieldAlert,
  },
  HUMAN_REVIEWED: {
    label: "HUMAN_REVIEWED",
    variant: "neutral",
    icon: HelpCircle,
  },
};

export interface VerificationBadgeProps {
  status: VerificationStatus;
}

export function VerificationBadge({ status }: VerificationBadgeProps) {
  const meta = META_MAP[status];
  const Icon = meta.icon;
  return (
    <Badge variant={meta.variant} className="font-mono text-[10px]">
      <Icon className="h-3 w-3" />
      {meta.label}
    </Badge>
  );
}
