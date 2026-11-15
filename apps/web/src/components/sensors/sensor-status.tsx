import type { Dictionary } from "@/i18n/dictionaries/tr";
import { format } from "@/lib/format";
import type { Sensor, SensorStatus } from "@/lib/sensors";

import { Chip } from "../ui/primitives";

export type SensorLabels = Dictionary["sensors"];

const TONE: Record<SensorStatus, "success" | "warning" | "danger" | "muted" | "primary"> = {
  active: "success",
  inactive: "warning",
  error: "danger",
  disabled: "muted",
  registered: "primary",
};

export function SensorStatusChip({ sensor, labels }: { sensor: Pick<Sensor, "status">; labels: SensorLabels }) {
  return (
    <Chip tone={TONE[sensor.status]} testId="sensor-status" data={sensor.status}>
      {labels.statuses[sensor.status]}
    </Chip>
  );
}

/** Plain-language explanation of the backend's `status_reason` (never implies a live connection). */
export function reasonText(reason: string, labels: SensorLabels, windowMinutes: number): string {
  const map = labels.reasons as Record<string, string>;
  const template = map[reason];
  if (template === undefined || reason === "unknown") return format(labels.reasons.unknown, { code: reason });
  return format(template, { minutes: windowMinutes });
}
