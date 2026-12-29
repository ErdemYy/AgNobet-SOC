import type { Dictionary } from "@/i18n/dictionaries/tr";
import { format, formatDateTime } from "@/lib/format";
import { MODE_CAPABILITIES, type Sensor, type SensorCapability, type SensorStatus, type SourceHealth } from "@/lib/sensors";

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
  const template = Object.hasOwn(map, reason) ? map[reason]! : labels.reasons.unknown;
  return format(template, { minutes: windowMinutes });
}

/** Whether the connection log could be read. Shown beside the sensor status: neither replaces the other. */
export function SourceHealthNote({ health, labels, never }: { health: SourceHealth; labels: SensorLabels["sourceHealth"]; never: string }) {
  return (
    <div className="min-w-0 space-y-1 text-xs leading-relaxed" data-testid="source-health" data-state={health.state}>
      <Chip tone={health.warning ? "warning" : health.state === "ok" ? "success" : "muted"}>{labels.title}: {labels.states[health.state]}</Chip>
      <p className="max-w-md text-muted">{labels.notes[health.state]}</p>
      {health.warning && <p className="text-muted">
        {health.since && <>{labels.since}: {formatDateTime(health.since, never)} · </>}{labels.lastOk}: {formatDateTime(health.lastOkAt, never)}
      </p>}
    </div>
  );
}

export function SensorCapabilities({ mode, capabilities, labels }: {
  mode: Sensor["mode"]; capabilities?: readonly SensorCapability[]; labels: SensorLabels;
}) {
  if (mode === "remote" && process.env.NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE === "1") return null;
  return <ul className="flex min-w-0 flex-wrap gap-1" aria-label={labels.panel.source}>
    {(capabilities ?? MODE_CAPABILITIES[mode]).map(capability =>
      <li key={capability}><Chip tone="muted">{labels.panel.capabilities[capability]}</Chip></li>
    )}
  </ul>;
}
