import { isRec, num, oneOf, str } from "@/lib/validate";

const statuses = ["INSUFFICIENT_BASELINE", "NO_ATTACK_OBSERVED", "SHADOW_CANDIDATE_OBSERVED"] as const;
const evaluationStates = ["warming_up", "ready_awaiting_evaluation", "evaluated"] as const;
const milestones = ["first_warmup", "baseline_ready", "first_evaluated", "first_candidate", "peak_score"] as const;
export const SHADOW_BASELINE_WINDOWS = 12;
/** `lab_live` windows come from the isolated virtual lab and are never a physical live capture. */
export type ShadowSource = "live" | "lab_live" | "offline_replay";
const SHADOW_CAPABILITY = {live: "live_research_shadow", lab_live: "lab_research_shadow", offline_replay: "offline_research"} as const;

function readObservation(raw: unknown, source: ShadowSource) {
  if (!isRec(raw) || raw.shadowMode !== true || raw.detectionSource !== source) return [];
  const eventId = str(raw.eventId), timestamp = str(raw.timestamp);
  if (!eventId || !timestamp) return [];
  const evidence = isRec(raw.evidenceRef) ? raw.evidenceRef : {};
  const quality = isRec(raw.dataQuality) ? raw.dataQuality : {};
  return [{
    eventId, timestamp, score: num(raw.score), abstentionReason: str(raw.abstentionReason),
    targets: Array.isArray(raw.maskedEndpoints) ? raw.maskedEndpoints.filter((value): value is string => typeof value === "string") : [],
    evidenceId: str(evidence.id), windowSha256: str(evidence.windowSha256), inputSha256: str(evidence.inputSha256),
    incomplete: quality.incompleteObservation === true, natUncertain: quality.natSourceCountUncertain === true,
  }];
}

function readTransitions(raw: unknown) {
  if (!Array.isArray(raw)) return [];
  return raw.flatMap(item => {
    if (!isRec(item)) return [];
    const sequence = num(item.sequence), milestone = oneOf(item.milestone, milestones);
    const timestamp = str(item.timestamp), target = str(item.target), threshold = num(item.threshold);
    if (sequence === null || !Number.isSafeInteger(sequence) || sequence < 1 || !milestone || !timestamp || !target || threshold === null) return [];
    const baseline = isRec(item.baselineReadiness) ? item.baselineReadiness : {};
    const evidence = isRec(item.evidenceRef) ? item.evidenceRef : {};
    return [{ sequence, milestone, timestamp, target, threshold, score: num(item.score),
      baselineCount: num(baseline.count), ready: baseline.ready === true, candidate: item.candidate === true,
      abstentionReason: str(item.abstentionReason), evidenceId: str(evidence.id),
      windowSha256: str(evidence.windowSha256), inputSha256: str(evidence.inputSha256) }];
  }).sort((a, b) => a.sequence - b.sequence);
}

export function readDdosShadow(raw: unknown, source: ShadowSource, replayTransitions?: unknown) {
  if (!isRec(raw) || raw.shadowMode !== true || raw.source !== source) return null;
  const status = oneOf(raw.status, statuses), threshold = num(raw.threshold);
  if (!status || threshold === null) return null;
  const minWarmupWindows = num(raw.minWarmupWindows);
  const expectedCapability = SHADOW_CAPABILITY[source];
  const baselines = Object.entries(isRec(raw.baselines) ? raw.baselines : {}).flatMap(([target, data]) => {
    if (!isRec(data) || typeof data.ready !== "boolean") return [];
    const count = num(data.count);
    return count === null ? [] : [{ target, count, ready: data.ready, frozen: data.frozen === true, reliability: str(data.reliability) }];
  });
  return {
    source, status, threshold, maxScore: num(raw.maxScore),
    minWarmupWindows: minWarmupWindows !== null && Number.isSafeInteger(minWarmupWindows) && minWarmupWindows > 0
      ? minWarmupWindows : SHADOW_BASELINE_WINDOWS,
    evaluationState: oneOf(raw.evaluationState, evaluationStates),
    capability: raw.capabilityStatus === expectedCapability ? expectedCapability : null,
    transitions: readTransitions(raw.transitions ?? replayTransitions),
    detectorName: str(raw.detectorName), modelVersion: str(raw.modelVersion),
    calibrationStatus: str(raw.calibrationStatus), validation: str(raw.modelValidationStatus),
    alertsGenerated: num(raw.alertsGenerated), incidentsGenerated: num(raw.incidentsGenerated),
    warmupWindows: num(raw.warmupWindows), evaluatedWindows: num(raw.evaluatedWindows),
    abstainedWindows: num(raw.abstainedWindows), candidates: num(raw.aboveThresholdCandidates),
    duplicates: num(raw.duplicateWindowsSkipped), baselines,
    observations: Array.isArray(raw.recentObservations) ? raw.recentObservations.flatMap(row => readObservation(row, source)) : [],
  };
}

export type DdosShadow = NonNullable<ReturnType<typeof readDdosShadow>>;

export type TargetWindow = {
  target: string; start_utc: number; packets_per_second: number;
  visibly_distinct_sources: number | null; distinct_inbound_tuples: number | null;
  protocol_packets: Record<string, number>; incomplete_transport_headers: number;
  flow_limit_hit: boolean; source_limit_hit: boolean;
};

export type CapacityTelemetry = {
  maxFlows: number; flowTableEvicted: number; featureCapacityDrops: number;
  observationPolicy: string; natSourceCountUncertain: boolean;
};
