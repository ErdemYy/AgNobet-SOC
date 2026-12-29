import { codeText } from "@/lib/code-text";

import { liveDetectorName } from "./detector-names";
import { sourceNames } from "./source-names";

type SourceName = keyof (typeof sourceNames)["tr"];

/** Readable names for the alert types of the Windows engine. A candidate stays a candidate: nothing here confirms an attack.
 * A type without a name is said to be another type; its code stays in the page's data. */
const names: Record<string, { tr: string; en: string }> = {
  PortScan: { tr: "Port taraması", en: "Port scan" },
  suspected_auth_abuse: { tr: "Çok sayıda giriş denemesi şüphesi", en: "Many sign-in attempts" },
  periodic_beacon_candidate: { tr: "Düzenli aralıklarla bağlantı", en: "Connections at regular intervals" },
  dns_anomaly: { tr: "Olağan dışı DNS soruları", en: "Unusual DNS questions" },
  large_outbound_transfer: { tr: "Dışarıya büyük veri aktarımı", en: "Large upload" },
  single_source_dos_candidate: { tr: "Tek kaynaktan yoğun paket (DoS adayı)", en: "Many packets from one source (DoS candidate)" },
  udp_icmp_flood_candidate: { tr: "Yoğun UDP/ICMP paketi", en: "Many UDP/ICMP packets" },
  DoS_DDoS_shadow_candidate: { tr: "DoS/DDoS araştırma adayı", en: "DoS/DDoS research candidate" },
  Botnet: { tr: "Botnet araştırma adayı", en: "Botnet research candidate" },
  signature: { tr: "İmza eşleşmesi", en: "Signature match" },
  volumetric_flood: { tr: "Yoğun trafik adayı", en: "Heavy traffic candidate" },
  protocol_logs: { tr: "Protokol kaydı", en: "Protocol record" },
  distributed_dos_candidate: { tr: "Çok kaynaktan yoğun paket (DDoS adayı)", en: "Many packets from many sources (DDoS candidate)" },
};

const categories: Record<string, { tr: string; en: string }> = {
  reconnaissance: { tr: "Keşif", en: "Reconnaissance" },
  credential_access: { tr: "Kimlik erişimi", en: "Credential access" },
  command_and_control: { tr: "Komuta-kontrol", en: "Command and control" },
  dns: { tr: "DNS", en: "DNS" },
  exfiltration: { tr: "Veri sızdırma", en: "Exfiltration" },
  availability: { tr: "Erişilebilirlik", en: "Availability" },
  signature: { tr: "İmza eşleşmesi", en: "Signature match" },
  protocol_analysis: { tr: "Protokol analizi", en: "Protocol analysis" },
};

const labels: Record<string, SourceName> = {
  live: "live", canlı: "live", "offline replay": "offline_replay", "çevrimdışı replay": "offline_replay",
  "isolated virtual lab": "lab_live", "izole sanal laboratuvar": "lab_live",
};

const lang = (locale: string) => (locale === "en" ? "en" : "tr");

export const alertName = (type: string, locale: string) => Object.hasOwn(names, type) ? names[type]![lang(locale)] : lang(locale) === "tr" ? "Diğer uyarı türü" : "Other alert type";

export const categoryName = (code: string, locale: string) =>
  codeText(Object.fromEntries(Object.entries(categories).map(([k, v]) => [k, v[lang(locale)]])), code, lang(locale) === "tr" ? "Diğer kategori" : "Other category");

/** The API already writes a phrase for some types; only a bare code needs a name. */
const typeText = (type: string, locale: string) => (/\s/.test(type) ? type : alertName(type, locale));

/** The API writes "type (source alert)". The same facts are shown with the names the rest of the interface uses; any other title is unchanged. */
export function alertTitle(title: string, locale: string): string {
  // The title of a case opened from an alert: "Live: <type> from <address>" / "Canlı: <address> kaynağından <type>".
  const en = /^(Live|Offline replay|Isolated virtual lab): (.+?) from (.+)$/.exec(title);
  if (en) return `${sourceNames[lang(locale)][labels[en[1]!.toLowerCase()]!]}: ${typeText(en[2]!, locale)} from ${en[3]}`;
  const tr = /^(Canlı|Çevrimdışı replay|İzole sanal laboratuvar): (.+) kaynağından (.+)$/.exec(title);
  if (tr) return `${sourceNames[lang(locale)][labels[tr[1] === "Canlı" ? "canlı" : tr[1]!.replace(/^Ç/, "ç").replace(/^İ/, "i")]!]}: ${tr[2]} kaynağından ${typeText(tr[3]!, locale)}`;
  const m = /^(.+) \((.+) (?:alert|alarm)\)$/.exec(title);
  const source = m && labels[m[2]!];
  return m && source ? `${typeText(m[1]!, locale)} · ${sourceNames[lang(locale)][source]}` : title;
}

const severities: Record<string, { tr: string; en: string }> = {
  info: { tr: "Bilgi", en: "Info" }, low: { tr: "Düşük", en: "Low" }, medium: { tr: "Orta", en: "Medium" },
  high: { tr: "Yüksek", en: "High" }, critical: { tr: "Kritik", en: "Critical" },
};

/** The server's sentence about a case opened from an alert, with names instead of codes. Every other summary is unchanged. */
export function caseSummary(text: string, locale: string): string {
  const l = lang(locale);
  const m = l === "en"
    ? /^Opened by rule live_alert_escalation from a (?<severity>\w+) (?<source>\w+) alert \((?<detector>\w+) (?<version>\S+)\)\.$/.exec(text)
    : /^live_alert_escalation kuralıyla (?<source>\w+) kaynaklı (?<severity>\w+) alarmdan açıldı \((?<detector>\w+) (?<version>\S+)\)\.$/.exec(text);
  if (!m?.groups) return text;
  const { severity, source, detector, version } = m.groups as Record<"severity" | "source" | "detector" | "version", string>;
  const from = codeText(sourceNames[l], source, l === "tr" ? "diğer kaynak" : "another source");
  const level = severities[severity]?.[l] ?? (l === "tr" ? "bilinmeyen" : "unknown");
  const by = `${liveDetectorName(detector, l) ?? (l === "tr" ? "Diğer kontrol" : "Another check")} ${version}`;
  return l === "tr" ? `Bir uyarıdan açıldı. Önem: ${level} · Kaynak: ${from} · Kontrol: ${by}`
    : `Opened from an alert. Severity: ${level} · Source: ${from} · Check: ${by}`;
}
