import type { Dictionary } from "@/i18n/dictionaries/tr";
import type { Severity, SignalOrigin } from "@/lib/detections";

import { Chip } from "../ui/primitives";
import { SeverityMarker } from "../ui/severity";

type Labels = Dictionary["detections"];

export function SeverityChip({ severity, labels }: { severity: Severity; labels: Labels }) {
  return (
    <SeverityMarker severity={severity} labels={labels.severity} testId="signal-severity" />
  );
}

export function LabBadge({ labels }: { labels: Labels }) {
  return (
    <Chip tone="muted" testId="signal-lab" data="lab">
      {labels.labBadge}
    </Chip>
  );
}

/** Every signal shows where it came from; real recordings (`derived`) carry no badge. */
export function OriginBadge({ origin, labels }: { origin: SignalOrigin; labels: Labels }) {
  if (origin === "derived") return null;
  if (origin === "lab_simulation") return <LabBadge labels={labels} />;
  return (
    <Chip tone={origin === "live" ? "primary" : "muted"} testId="signal-origin" data={origin}>
      {labels.origin[origin]}
    </Chip>
  );
}

export function detectorName(labels: Labels, id: string): string {
  return (labels.detectors as Record<string, string>)[id] ?? id;
}
