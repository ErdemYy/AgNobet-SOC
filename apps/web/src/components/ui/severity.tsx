import { Chip } from "./primitives";

export type Severity = "info" | "low" | "medium" | "high" | "critical";
const TONES = { info: "muted", low: "primary", medium: "warning", high: "danger", critical: "danger" } as const;
/** One semantic palette across signals and cases; the translated name always accompanies colour. */
export function SeverityMarker({severity, labels, testId}: {severity: Severity; labels: Record<Severity,string>; testId: string}) {
  return <Chip tone={TONES[severity]} testId={testId} data={severity}>{labels[severity]}</Chip>;
}
