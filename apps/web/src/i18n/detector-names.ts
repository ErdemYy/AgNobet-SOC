import type { Locale } from "./config";

/** Names of the live engine's detectors. The key is the detector's own identity and never changes. */
export const DETECTOR_NAMES: Record<Locale, Record<string, string>> = {
  tr: { portscan_behavior: "Port taraması", auth_abuse_rate: "Tekrarlanan giriş denemeleri", beacon_periodicity: "Düzenli aralıklı bağlantılar",
        dns_anomaly: "Olağan dışı DNS soruları", outbound_volume: "Dışarıya büyük veri", single_source_flood: "Tek kaynaktan yoğun paket (DoS)",
        udp_icmp_flood: "Yoğun UDP/ICMP paketi", distributed_flood: "Çok kaynaktan yoğun paket (DDoS)", ddos_relative_window: "Çok kaynaklı artış denemesi (uyarı vermez)" },
  en: { portscan_behavior: "Port scan", auth_abuse_rate: "Repeated sign-in attempts", beacon_periodicity: "Connections at regular intervals",
        dns_anomaly: "Unusual DNS questions", outbound_volume: "Large upload", single_source_flood: "Many packets from one source (DoS)",
        udp_icmp_flood: "Many UDP/ICMP packets", distributed_flood: "Many packets from many sources (DDoS)", ddos_relative_window: "Rise from many sources, trial (no alerts)" },
};

/** The name of a live detector, or null when it is not one of them. */
export const liveDetectorName = (id: string, locale: string): string | null => {
  const names = DETECTOR_NAMES[locale === "en" ? "en" : "tr"];
  return Object.hasOwn(names, id) ? names[id]! : null;
};
