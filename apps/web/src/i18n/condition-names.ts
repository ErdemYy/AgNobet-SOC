import type { Locale } from "./config";

/** What each condition of the eight rules measures (`deploy/professional-live/live_ids.py`), in words. The exact name stays in the technical part. */
const NAMES: Record<string, readonly [tr: string, en: string]> = {
  connection_attempts: ["Oturum açma bağlantısı denemesi", "Sign-in connection attempts"],
  connection_starts: ["Başlatılan bağlantı", "Connections started"],
  distinct_nxdomain_names: ["Var olmayan farklı ad sorgusu", "Different names that do not exist"],
  distinct_source_tuples: ["Farklı kaynak adresi ve kapı", "Different source addresses and ports"],
  encoded_long_label_queries: ["Kodlanmış gibi görünen uzun ad sorgusu", "Long name lookups that look encoded"],
  ftp_530_replies: ["Reddedilen FTP girişi", "Refused FTP sign-ins"],
  interval_cv: ["Aralıkların düzensizliği (0 tam düzenli)", "Irregularity of the intervals (0 is exact)"],
  mean_interval_seconds: ["Ortalama aralık, saniye", "Mean interval, seconds"],
  mean_interval_seconds_max: ["Ortalama aralık, saniye", "Mean interval, seconds"],
  mean_label_entropy: ["Ad sorgularındaki karışıklık (entropi)", "Disorder in the names asked for (entropy)"],
  new_tcp_connections: ["Yeni TCP bağlantısı", "New TCP connections"],
  outbound_inbound_ratio: ["Gidenin gelene oranı", "Outgoing to incoming"],
  outbound_ip_bytes: ["Dışarı giden bayt", "Bytes sent out"],
  packets_per_second: ["Saniyedeki paket", "Packets per second"],
  packets_per_window: ["Ölçüm süresindeki paket", "Packets in the measurement"],
  payload_answered_share: ["Yanıt alan paketlerin payı", "Share of packets that were answered"],
  protocol_share: ["Bu protokolün payı", "Share of this protocol"],
  reply_ratio: ["Yanıt oranı", "Reply ratio"],
  single_suffix_share: ["Tek alan adına giden sorguların payı", "Share of lookups under one domain"],
  top_source_share: ["En yoğun kaynağın payı", "Share of the busiest source"],
  unsolicited_packets_per_window: ["Ölçüm süresindeki istenmemiş paket", "Unrequested packets in the measurement"],
  unsolicited_share: ["İstenmemiş paketlerin payı", "Share of unrequested packets"],
  visible_sources: ["Görünen kaynak adresi", "Visible source addresses"],
  distinct_probed_ports: ["Denenen farklı kapı", "Different ports tried"],
  distinct_probed_hosts: ["Denenen farklı adres", "Different addresses tried"],
};

/** null for a condition without words: it is then left to the technical part. */
export const conditionName = (metric: string, locale: Locale) => (Object.hasOwn(NAMES, metric) ? NAMES[metric]![locale === "tr" ? 0 : 1] : null);
/** A share is told in percent; everything else as it was measured. */
export const conditionValue = (metric: string, value: number, locale: Locale) => (metric.endsWith("_share") && value <= 1
  ? value.toLocaleString(locale, { style: "percent", maximumFractionDigits: 1 }) : value.toLocaleString(locale, { maximumFractionDigits: 2 }));
