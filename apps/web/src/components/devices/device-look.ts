import type { AnyIcon } from "@/components/shell/icons";
import type { AkisLabels } from "@/i18n/akis";
import { fill } from "@/i18n/command-center";
import type { Locale } from "@/i18n/config";
import type { DeviceLabels } from "@/i18n/device-inventory";
import type { DeviceKind, DeviceRecord } from "@/lib/device-memory";
import { shortTag, type Confidence, type DeviceRow, type KindBasis, type SectionId } from "@/lib/inventory";
import { byteParts } from "@/lib/monitor-state";

/** Bytes measured between the last two readings. `toUs`: what the other side sent to this computer; null when the way was not measured. */
export interface Growth { all: number; toUs: number | null }

export type L = AkisLabels["devices"];
export type D = DeviceLabels;
export type ViewId = keyof L["views"];
export const SECTION: Record<ViewId, SectionId> = { devices: "networkDevices", internet: "internetEndpoints", local: "localEndpoints", other: "otherNetworks" };
export const KIND_ICON: Record<DeviceKind | "unknown", AnyIcon> = { phone: "phone", computer: "laptop", tablet: "tablet", tv: "tv", printer: "printer", router: "router", smart_home: "plug", other: "box", unknown: "question" };

/** How a row is shown. The kind is what the person wrote, else what evidence says; a guess stays "unknown" and is told beside it. */
export interface Look { row: DeviceRow; record: DeviceRecord | null; name: string; kind: DeviceKind | "unknown"; basis: KindBasis | null; confidence: Confidence | null; fresh: boolean; alerts: number }
/** The person's word first, then what is seen now, then what was seen before. Sources that disagree now outweigh an old finding. */
function kindOf(row: DeviceRow, record: DeviceRecord | null): Pick<Look, "kind" | "basis" | "confidence"> {
  const now = row.classification, told = record?.kind ? { kind: record.kind, basis: record.kindBasis, confidence: record.kindConfidence } : null;
  if (told?.basis === "person") return told;
  if (now?.kind) return { kind: now.kind, basis: now.basis[0]!, confidence: now.confidence };
  if (told && !now?.conflict) return told;
  return row.roles.includes("gateway") ? { kind: "router", basis: "gateway", confidence: "certain" } : { kind: "unknown", basis: null, confidence: null };
}
export function lookOf(row: DeviceRow, record: DeviceRecord | null, alerts: number, t: L, view: ViewId): Look {
  const gateway = row.roles.includes("gateway");
  return { row, record, alerts, ...kindOf(row, record), fresh: record?.review === "new",
    name: record?.name || (gateway ? t.gateway : fill(view === "devices" ? t.device : t.address, { tag: shortTag(row) })) };
}

export const bytes = (n: number, locale: Locale) => { const p = byteParts(n, locale); return `${p.value} ${p.unit}`; };
export const clock = (at: string | number, locale: Locale) => new Date(at).toLocaleTimeString(locale, { hour: "2-digit", minute: "2-digit", second: "2-digit" });
export const day = (at: string, locale: Locale) => new Date(at).toLocaleString(locale, { day: "numeric", month: "long", hour: "2-digit", minute: "2-digit" });
