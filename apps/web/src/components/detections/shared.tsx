import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { Severity } from "@/lib/detections";

import { Chip } from "../ui/primitives";

type Labels = Dictionary["detections"];

const SEVERITY_TONE: Record<Severity, "muted" | "primary" | "warning" | "danger"> = {
  info: "muted",
  low: "primary",
  medium: "warning",
  high: "danger",
  critical: "danger",
};

export function SeverityChip({ severity, labels }: { severity: Severity; labels: Labels }) {
  return (
    <Chip tone={SEVERITY_TONE[severity]} testId="signal-severity" data={severity}>
      {labels.severity[severity]}
    </Chip>
  );
}

export function LabBadge({ labels }: { labels: Labels }) {
  return (
    <Chip tone="muted" testId="signal-lab" data="lab">
      {labels.labBadge}
    </Chip>
  );
}

export function detectorName(labels: Labels, id: string): string {
  return (labels.detectors as Record<string, string>)[id] ?? id;
}
