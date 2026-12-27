import type { ScanStatus } from "@bodyscript/api-client";

import { cn } from "@/lib/utils";

/** Admin wording for each step of the scan pipeline, in the order a scan moves through it. */
export const STATUS_LABEL: Record<ScanStatus, string> = {
  uploaded: "Uploaded",
  preprocessing: "Preparing image",
  extracting: "Reading values",
  needs_confirmation: "Waiting for the user",
  calculating: "Calculating targets",
  planning: "Building plan",
  completed: "Completed",
  failed: "Failed",
  expired: "Expired",
};

export const STATUSES = Object.keys(STATUS_LABEL) as ScanStatus[];

const TONE: Record<ScanStatus, string> = {
  uploaded: "bg-secondary text-forest",
  preprocessing: "bg-secondary text-forest",
  extracting: "bg-secondary text-forest",
  needs_confirmation: "bg-warning-soft text-warning",
  calculating: "bg-secondary text-forest",
  planning: "bg-secondary text-forest",
  completed: "bg-primary/12 text-primary",
  failed: "bg-danger-soft text-destructive",
  expired: "border border-border text-muted-foreground",
};

export function ScanStatusBadge({ status }: { status: ScanStatus }) {
  return (
    <span className={cn("inline-flex h-6 items-center rounded-full px-2.5 text-xs font-medium whitespace-nowrap", TONE[status])}>
      {STATUS_LABEL[status]}
    </span>
  );
}
