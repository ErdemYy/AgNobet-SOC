import { isRec } from "./validate";

/** AI-03: read-only view of the shadow path (`GET /api/v1/ml/shadow`, contract `agnobet-shadow-v1`). */
export const SHADOW = "/api/v1/ml/shadow";
export const SHADOW_STATES = ["unsupported", "off", "waiting", "excluded", "starting", "running", "finished", "stopped", "failed"] as const;
export type ShadowState = (typeof SHADOW_STATES)[number];
const RESULT_STATES = ["candidate", "clear", "abstained", "error"] as const;
export type ShadowResult = {
  id: string; version: string; kind: "rule" | "model"; scoreType: string; state: (typeof RESULT_STATES)[number]; reason: string | null;
  score: number | null; values: Record<string, number | null> | null; threshold: number | Record<string, number> | null;
};
export type ShadowWindow = {
  start: string; device: number; quality: { flags: string[]; coveredSeconds: number; packets: number }; missing: number;
  results: ShadowResult[]; evaluationMs: number; latencyMs: number | null; late: boolean;
};
export type ShadowEvaluator = { id: string | null; version: string | null; kind: "rule" | "model"; scoreType: string | null; state: "ready" | "refused" | "no_model"; reason: string | null };
type Spread = { p50: number | null; p95: number | null; max: number | null };
export type ShadowSession = {
  session: { id: string; origin: "live" | "lab_live"; startedAt: string };
  featureSchema: string | null; featureCount: number | null; evaluators: ShadowEvaluator[];
  coverage: Record<"observations" | "accepted" | "windows" | "candidate" | "clear" | "abstained" | "error", number>
    & { skipped: Record<string, number>; gaps: Record<string, number>; reasons: Record<string, number>; missing: Record<string, number> };
  queue: { capacity: number; depth: number; high: number; full: boolean };
  timing: { evaluationMs: Spread; latencyMs: Spread };
  comparison: null | Record<"judged" | "both" | "shadowOnly" | "v1Only" | "v1NotJudged", number>;
  latest: ShadowWindow[];
};
export type Shadow = { supported: boolean; enabled: boolean; state: ShadowState; reason: string | null; run: ShadowSession | null };

const count = (v: unknown): v is number => typeof v === "number" && Number.isSafeInteger(v) && v >= 0;
const num = (v: unknown): v is number => typeof v === "number" && Number.isFinite(v);
const text = (v: unknown): v is string => typeof v === "string";
const orNull = (v: unknown, ok: (v: unknown) => boolean) => v === null || ok(v);
const tally = (v: unknown) => isRec(v) && Object.values(v).every(count);
const spread = (v: unknown) => isRec(v) && ["p50", "p95", "max"].every(k => orNull(v[k], num));
const has = (v: unknown, keys: readonly string[], ok: (v: unknown) => boolean) => isRec(v) && keys.every(k => ok(v[k]));

function result(v: unknown): boolean {
  return isRec(v) && text(v.id) && text(v.version) && (v.kind === "rule" || v.kind === "model") && text(v.scoreType)
    && (RESULT_STATES as readonly unknown[]).includes(v.state) && orNull(v.reason, text) && orNull(v.score, num)
    && orNull(v.values, x => isRec(x) && Object.values(x).every(y => orNull(y, num)))
    && orNull(v.threshold, x => num(x) || (isRec(x) && Object.values(x).every(num)));
}
function window(v: unknown): boolean {
  return isRec(v) && text(v.start) && Number.isFinite(Date.parse(v.start)) && count(v.device) && count(v.missing) && num(v.evaluationMs)
    && orNull(v.latencyMs, num) && typeof v.late === "boolean" && isRec(v.quality) && Array.isArray(v.quality.flags) && v.quality.flags.every(text)
    && num(v.quality.coveredSeconds) && count(v.quality.packets) && Array.isArray(v.results) && v.results.every(result);
}

/** null for anything that is not exactly this contract: the page then says that it could not be read. */
export function parseShadow(v: unknown): Shadow | null {
  if (!isRec(v) || v.schema !== "agnobet-shadow-v1" || typeof v.supported !== "boolean" || typeof v.enabled !== "boolean"
    || v.default !== "off" || v.effects !== "none" || !(SHADOW_STATES as readonly unknown[]).includes(v.state) || !orNull(v.reason, text)) return null;
  const head = { supported: v.supported, enabled: v.enabled, state: v.state as ShadowState, reason: v.reason as string | null };
  if (v.supported === (v.state === "unsupported")) return null;
  if (v.session === null || v.session === undefined) return { ...head, run: null };
  const s = v.session, c = v.coverage;
  if (!isRec(s) || !text(s.id) || (s.origin !== "live" && s.origin !== "lab_live") || !text(s.startedAt)
    || !orNull(v.featureSchema, text) || !orNull(v.featureCount, count)
    || !Array.isArray(v.evaluators) || !v.evaluators.every(e => isRec(e) && orNull(e.id, text) && orNull(e.version, text)
      && (e.kind === "rule" || e.kind === "model") && ["ready", "refused", "no_model"].includes(String(e.state)) && orNull(e.reason, text))
    || !has(c, ["observations", "accepted", "windows", "candidate", "clear", "abstained", "error"], count)
    || !has(c, ["skipped", "gaps", "reasons", "missing"], tally)
    || !has(v.queue, ["capacity", "depth", "high"], count) || !has(v.queue, ["full"], x => typeof x === "boolean")
    || !has(v.timing, ["evaluationMs", "latencyMs"], spread)
    || !orNull(v.comparison, x => has(x, ["judged", "both", "shadowOnly", "v1Only", "v1NotJudged"], count))
    || !Array.isArray(v.latest) || !v.latest.every(window)) return null;
  return { ...head, run: v as unknown as ShadowSession };
}
export const parseSwitch = (v: unknown) => isRec(v) && typeof v.enabled === "boolean" ? { enabled: v.enabled } : null;
