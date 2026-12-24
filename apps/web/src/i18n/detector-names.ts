import type { Locale } from "./config";

/** Names of the live engine's detectors. The key is the detector's own identity and never changes. */
export const DETECTOR_NAMES: Record<Locale, Record<string, string>> = {
  tr: { portscan_behavior: "Port tarama", auth_abuse_rate: "Kimlik doğrulama kötüye kullanımı", beacon_periodicity: "Beacon / C2",
        dns_anomaly: "DNS anomalisi", outbound_volume: "Dışa veri yükleme", single_source_flood: "Tek kaynak flood (DoS)",
        udp_icmp_flood: "UDP/ICMP flood", distributed_flood: "Dağıtık flood (DDoS)", ddos_relative_window: "Göreli DDoS penceresi (gölge)" },
  en: { portscan_behavior: "Port scan", auth_abuse_rate: "Authentication abuse", beacon_periodicity: "Beacon / C2",
        dns_anomaly: "DNS anomaly", outbound_volume: "Outbound upload", single_source_flood: "Single-source flood (DoS)",
        udp_icmp_flood: "UDP/ICMP flood", distributed_flood: "Distributed flood (DDoS)", ddos_relative_window: "Relative DDoS window (shadow)" },
};

/** The name of a live detector, or null when it is not one of them. */
export const liveDetectorName = (id: string, locale: string): string | null => {
  const names = DETECTOR_NAMES[locale === "en" ? "en" : "tr"];
  return Object.hasOwn(names, id) ? names[id]! : null;
};
