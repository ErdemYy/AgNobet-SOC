import { isRec } from "./validate";

export const counterKeys = ["kernelDropped", "interfaceDropped", "featureCapacityDrops", "flowTableEvicted", "idsCapacityEvents", "idsErrors", "parseErrors"] as const;
export type Runtime = {
  startedAt: string | null;
  phase: string;
  health: string;
  coverageUncertain: boolean;
  providerFailures: number;
  sample: null | {
    measuredAt: string;
    resets?: string[];
    lastDataAt: string | null;
    dataAgeSeconds: number | null;
    intervalSeconds: number | null;
    counters: Record<typeof counterKeys[number], number | null>;
  };
};
const count = (v: unknown) => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const seconds = (v: unknown) => v === null || (typeof v === "number" && Number.isFinite(v) && v >= 0);
const date = (v: unknown) => typeof v === "string" && /(Z|\+00:00)$/.test(v) && Number.isFinite(Date.parse(v));

export function parseQuality(q: unknown, startedAt: unknown): Runtime | null {
  if (!isRec(q) || q.schema !== "agnobet-runtime-quality-v1" || q.physicalVerification !== "not_verified"
    || !["unknown","healthy","partial","stale","degraded","unavailable","failed"].includes(String(q.health))
    || !["idle","starting","running","stopping","stopped","failed"].includes(String(q.phase))
    || typeof q.phase !== "string" || typeof q.health !== "string" || typeof q.coverageUncertain !== "boolean"
    || !count(q.providerFailures)) return null;
  if (q.phase === "idle" ? startedAt !== null || q.source !== null || q.sample !== null
    : !date(startedAt) || (q.source !== "live" && q.source !== "lab_live")) return null;
  const s = q.sample;
  if (s !== null) {
    if (!isRec(s) || s.schema !== "agnobet-capture-quality-v1" || !date(s.measuredAt)
      || (s.lastDataAt !== null && !date(s.lastDataAt)) || !seconds(s.dataAgeSeconds) || !seconds(s.intervalSeconds)
      || !isRec(s.counters)) return null;
    const c = s.counters;
    if (s.resets !== undefined && (!Array.isArray(s.resets) ||
      !s.resets.every(k => typeof k === "string" && Object.hasOwn(c, k)))) return null;
    if (!counterKeys.every(k => c[k] === null || count(c[k]))) return null;
    const loss = q.captureLoss;
    if (c.featureCapacityDrops !== null && c.flowTableEvicted !== null) {
      if (!isRec(loss) || loss.measuredAt !== s.measuredAt || !counterKeys.slice(0,4).every(k => loss[k] === c[k])) return null;
    } else if (loss !== null) return null;
  } else if (q.captureLoss !== null) return null;
  return { ...q, startedAt } as Runtime;
}

export const fields = ["rawCandidates","flaggedWindows","candidateEpisodes","alertsCreated","mergedSignals","unassessedWindows",
  "observedSeconds","evaluableWindowSeconds","qualityExcludedWindowSeconds"] as const;
export type Measurement = Record<typeof fields[number], number | null> & {coverageUncertain: boolean};
export function parseMeasurement(v: unknown, detector: string): Measurement | null {
  if (!isRec(v) || v.schema !== "agnobet-measurement-preview-v3" || v.detector !== detector
    || v.label !== "assumed_benign" || v.independentReview !== "unavailable" || v.confirmedFalseAlerts !== null
    || v.confirmedFalseAlertsPerHour !== null || typeof v.coverageUncertain !== "boolean"
    || (v.coverageUncertain && (v.observedSeconds !== null || v.candidateEpisodes !== null))
    || !fields.every((k,i) => v[k] === null || (i < 6 ? count(v[k]) : seconds(v[k])))) return null;
  return v as Measurement;
}

type Model = {id: string; researchStatus: "experimental" | "unavailable"; artifactVerified: boolean | null;
  featureParity: string | null; datasetGatesPassed: false | null; testPrAuc: number | null};
export function parseResearch(v: unknown): Model[] | null {
  if (!isRec(v) || v.schema !== "agnobet-research-v1" || v.llmAnalyst !== "unavailable" || !Array.isArray(v.models)) return null;
  return v.models.every((m: unknown) => isRec(m) && m.schema === "agnobet-research-model-preview-v1"
    && typeof m.id === "string" && m.operationalActivation === "blocked"
    && (m.researchStatus === "experimental" ? m.datasetGatesPassed === false && typeof m.artifactVerified === "boolean"
      && typeof m.featureParity === "string" && typeof m.testPrAuc === "number" && m.testPrAuc >= 0 && m.testPrAuc <= 1
      : m.researchStatus === "unavailable" && m.datasetGatesPassed === null && m.artifactVerified === null
        && m.featureParity === null && m.testPrAuc === null)) ? v.models as Model[] : null;
}
