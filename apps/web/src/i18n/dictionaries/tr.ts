/** Turkish (default) UI strings. This file defines the dictionary shape. */
export const tr = {
  meta: {
    title: "AğNöbet — Ağ Tespit ve Müdahale Platformu",
    description:
      "AğNöbet, ağ trafiğini izlemek, tehditleri keşfetmek ve analist onaylı müdahale için geliştirilen bir NDR platformudur.",
  },
  nav: {
    label: "Ana gezinme",
    platform: "Platform",
    status: "Sistem durumu",
    roadmap: "Yol haritası",
    openMenu: "Menüyü aç",
    closeMenu: "Menüyü kapat",
    skipToContent: "İçeriğe geç",
  },
  language: {
    label: "Dil",
    tr: "Türkçe",
    en: "English",
  },
  hero: {
    eyebrow: "Ağ Tespit ve Müdahale · Faz 0",
    titleLines: ["Ağını izle.", "Tehditleri keşfet.", "Güvende kal."],
    lead: "AğNöbet; Suricata ve Zeek gözlemlerini, davranışsal tespiti ve tehdit istihbaratını tek bir analist iş akışında birleştirmek için geliştirilen bir NDR platformudur.",
    primaryCta: "Sistem durumunu gör",
    secondaryCta: "Yol haritası",
    disclaimer:
      "Geliştirme aşamasında: bu sürüm henüz ağ trafiği işlemez ve tespit üretmez.",
  },
  platform: {
    index: "S.01",
    label: "Mimari",
    title: "Gözlem, sinyal ve olay — birbirine karışmayan üç katman.",
    lead: "Veri modeli, ham gözlemleri, türetilmiş tespit sinyallerini ve analist incelemesindeki olayları baştan ayırır.",
    layers: [
      {
        code: "L1",
        title: "Gözlem",
        body: "Sensörlerin gördüğü ham ağ olayları. Yargı içermez; kaynağı ve zamanı açıkça kayıtlıdır.",
      },
      {
        code: "L2",
        title: "Sinyal",
        body: "Kural, davranış, istihbarat veya ML tabanlı bir hipotez. Tek başına doğrulanmış saldırı anlamına gelmez.",
      },
      {
        code: "L3",
        title: "Olay",
        body: "İlişkilendirilmiş sinyallerden oluşan vaka. Kesin hükmü yalnızca bir analist verebilir.",
      },
    ],
  },
  status: {
    index: "S.02",
    label: "Sistem durumu",
    title: "Canlı bağlantı durumu",
    lead: "Bu panel, API'nin hazır olma uç noktasını tarayıcıdan doğrudan sorgular. Gösterilen her değer gerçek bir yanıttan gelir.",
    indicatorLabel: "Arka uç bağlantısı",
    states: {
      checking: "Kontrol ediliyor",
      connected: "Bağlı",
      degraded: "Kısıtlı",
      disconnected: "Bağlantı yok",
    },
    stateHints: {
      checking: "API'ye ulaşılmaya çalışılıyor…",
      connected: "API ve tüm bağımlılıklar hazır.",
      degraded: "API yanıt veriyor ancak en az bir bağımlılık hazır değil.",
      disconnected: "API'ye ulaşılamıyor. Sunucunun çalıştığından emin olun.",
    },
    components: {
      api: "API",
      database: "PostgreSQL",
      redis: "Redis",
    },
    componentStates: {
      up: "Hazır",
      degraded: "Kısıtlı",
      down: "Erişilemiyor",
      unknown: "Bilinmiyor",
    },
    lastChecked: "Son kontrol",
    never: "—",
    retry: "Yeniden dene",
    noTraffic: "Trafik akışı yok: Faz 0'da gerçek veya sahte olay akışı gösterilmez.",
  },
  roadmap: {
    index: "S.03",
    label: "Yol haritası",
    title: "Aşamalı geliştirme",
    current: "Şu an",
    planned: "Planlandı",
    phases: [
      { id: "0", title: "Temel mimari, geliştirme ortamı ve sağlık kontrolleri" },
      { id: "1", title: "Sensör kaydı ve Suricata/Zeek veri alımı" },
      { id: "2", title: "Redis Streams olay hattı ve normalleştirme" },
      { id: "3", title: "Davranışsal tespit ve tehdit istihbaratı zenginleştirme" },
      { id: "4", title: "Olay ilişkilendirme, MITRE ATT&CK eşlemesi ve SOC paneli" },
      { id: "5", title: "ML sinyalleri, analist onaylı müdahale ve 3B tehdit haritası" },
    ],
  },
  footer: {
    tagline: "Ağını izle. Tehditleri keşfet. Güvende kal.",
    build: "Sürüm",
    notice: "Yerel geliştirme yapısı · Üretim kullanımına hazır değildir.",
  },
};

export type Dictionary = typeof tr;
