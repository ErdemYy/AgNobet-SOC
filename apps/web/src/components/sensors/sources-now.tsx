"use client";

import { useCallback } from "react";

import { useSession } from "@/components/auth/session-provider";
import { useApi } from "@/components/command-center/use-api";
import { useDataSource } from "@/components/shell/topbar-tools";
import type { Locale } from "@/i18n/config";
import { feedUrl, parseFeed } from "@/lib/live-network";

const L = {
  tr: {
    capture: ["Canlı izleme", "Bu bilgisayarın gönderdiği ve aldığı paketlerin başlıkları. Siz başlatmadan çalışmaz."],
    npcap: ["Npcap", "Windows’ta paketleri okumayı sağlayan sürücü. Tek başına hiçbir şey izlemez."],
    suricata: ["Suricata", "Kayıtlı paketleri bilinen saldırı izleriyle karşılaştırır. Canlı izlemede kullanılmaz."],
    zeek: ["Zeek", "Kayıtlı paketlerden bağlantı özetleri çıkarır. Canlı izlemede kullanılmaz."],
    captureStates: { real_live: "Çalışıyor", isolated_lab: "Güvenli denemede çalışıyor", idle: "Kapalı", historical: "Kapalı", checking: "Soruluyor", unknown: "Bilinmiyor", demo: "Kapalı" } as Record<string, string>,
    ready: "Hazır", missing: "Hazır değil", blocked: "Kullanıma kapalı", unavailable: "Kurulu değil", unknown: "Bilinmiyor",
    tabs: { label: "Veri kaynağı bölümleri", engines: "Kayıt inceleyen motorlar", spool: "Paket kayıt hattı", list: "Kayıtlı kaynaklar" },
  },
  en: {
    capture: ["Live monitoring", "Headers of the packets this computer sends and receives. It does not run until you start it."],
    npcap: ["Npcap", "The driver that lets Windows read packets. By itself it monitors nothing."],
    suricata: ["Suricata", "Compares recorded packets with known attack traces. Not used in live monitoring."],
    zeek: ["Zeek", "Makes connection summaries from recorded packets. Not used in live monitoring."],
    captureStates: { real_live: "Running", isolated_lab: "Running in a safe test", idle: "Off", historical: "Off", checking: "Asking", unknown: "Unknown", demo: "Off" },
    ready: "Ready", missing: "Not ready", blocked: "Not in use", unavailable: "Not installed", unknown: "Unknown",
    tabs: { label: "Data source sections", engines: "Engines for recordings", spool: "Packet recording", list: "Registered sources" },
  },
} satisfies Record<Locale, unknown>;
export const sourcesNow = (locale: string) => L[locale === "en" ? "en" : "tr"];

/** Four sources, one line each: what it does and whether it is there. It reads one status and starts nothing. */
export function SourcesNow({ locale }: { locale: string }) {
  const t = sourcesNow(locale);
  const { request } = useSession();
  const live = useApi(useCallback((signal: AbortSignal) => request(feedUrl("snapshot"), { parse: parseFeed, signal }), [request]), 0);
  const capture = useDataSource(true), snap = live.status === "ready" ? live.data : null;
  const npcap = !snap || snap.authorization.npcap === null ? "unknown" : snap.authorization.npcap === "PASS" ? "ready" : "missing";
  const engine = (id: string) => { const s = snap?.engines[id]?.state; return s === "ready" || s === "blocked" || s === "unavailable" ? s : "unknown"; };
  const rows = [["capture", t.captureStates[capture as keyof typeof t.captureStates] ?? t.unknown, capture === "real_live" || capture === "isolated_lab"], ["npcap", t[npcap], npcap === "ready"],
    ["suricata", t[engine("suricata")], engine("suricata") === "ready"], ["zeek", t[engine("zeek")], engine("zeek") === "ready"]] as const;
  return <dl className="ak-lines" data-testid="sources-now">{rows.map(([id, state, on]) => <div key={id} data-testid={`source-now-${id}`}>
    <dt>{t[id][0]}</dt><dd>{t[id][1]}</dd><dd className="ak-line-state" data-on={on || undefined}>{state}</dd></div>)}</dl>;
}
