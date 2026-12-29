import type { Locale } from "./config";

/** MASTER-17: the short answers below the button of the start page. */
const tr = {
  traffic: "Trafik", trafficIdle: "İzleme başlayınca gelen ve giden trafik burada çizilir.", lasted: "Süre", packets: "Paket", volume: "Veri", addresses: "Farklı adres",
  alerts: "Uyarılar", alertsNone: "Kararınızı bekleyen uyarı yok.", notSafe: "Bu, ağın güvenli olduğunu göstermez.", all: "Tümü", open: "Aç", map: "Haritayı aç",
  severity: { critical: "Çok yüksek önem", high: "Yüksek önem", medium: "Orta önem", low: "Düşük önem", info: "Bilgi" } as Record<string, string>,
  moves: "Son ağ hareketleri", movesNone: "Henüz bağlantı görülmedi.", place: { local: "yerel ağ", internet: "internet" }, source: { live: "gerçek ağ", lab_live: "güvenli deneme", offline_replay: "kayıttan deneme" } as Record<string, string>, port: "Kapı {p}", otherService: "Diğer",
  service: { 443: "Güvenli web", 80: "Web", 53: "Ad sorgusu (DNS)", 853: "Güvenli ad sorgusu", 123: "Saat ayarı", 22: "Uzak kabuk (SSH)", 3389: "Uzak masaüstü", 445: "Dosya paylaşımı", 5353: "Yerel cihaz duyurusu", 1900: "Yerel cihaz duyurusu", 993: "E-posta", 587: "E-posta", 67: "Adres dağıtımı", 68: "Adres dağıtımı" } as Record<string, string>,
  devices: "Gördüğüm cihazlar", observed: "cihaz gözlemlendi",
  ai: "Yapay zekâ", aiNote: "Deneysel analiz · Modeller alarm üretmez", aiAdmin: "Model puanlarını yalnız bilgisayardaki yönetici görebilir.", aiUnread: "Modellerin durumu okunamadı.",
  aiReady: "Hazır, kapalı", aiOff: "Canlı kullanılamaz", aiWarming: "Isınıyor", aiFailed: "Durduruldu", aiOver: "Çalışıyor · eşiğin üstünde", aiUnder: "Çalışıyor · eşiğin altında",
  needs: "Yetki gerekiyor", needsNote: "Bu bilgisayarda ağ izlemeye henüz izin verilmedi. İnternet bağlantınız devam ediyor.",
  watched: "İzlenen bağlantı: {n}",
};
const en: typeof tr = {
  traffic: "Traffic", trafficIdle: "Once monitoring runs, incoming and outgoing traffic is drawn here.", lasted: "Duration", packets: "Packets", volume: "Data", addresses: "Different addresses",
  alerts: "Alerts", alertsNone: "No alert waits for your decision.", notSafe: "This does not show that the network is safe.", all: "All", open: "Open", map: "Open the map",
  severity: { critical: "Very high importance", high: "High importance", medium: "Medium importance", low: "Low importance", info: "Information" },
  moves: "Latest network activity", movesNone: "No connection seen yet.", place: { local: "local network", internet: "internet" }, source: { live: "real network", lab_live: "safe test", offline_replay: "from a recording" }, port: "Port {p}", otherService: "Other",
  service: { 443: "Secure web", 80: "Web", 53: "Name lookup (DNS)", 853: "Secure name lookup", 123: "Clock setting", 22: "Remote shell (SSH)", 3389: "Remote desktop", 445: "File sharing", 5353: "Local device notice", 1900: "Local device notice", 993: "E-mail", 587: "E-mail", 67: "Address assignment", 68: "Address assignment" },
  devices: "Devices I see", observed: "devices observed",
  ai: "Artificial intelligence", aiNote: "Experimental analysis · The models raise no alarm", aiAdmin: "Only the administrator at the computer can see the scores of the models.", aiUnread: "The state of the models could not be read.",
  aiReady: "Ready, off", aiOff: "Not available live", aiWarming: "Warming up", aiFailed: "Stopped", aiOver: "Running · above its threshold", aiUnder: "Running · below its threshold",
  needs: "Permission needed", needsNote: "Monitoring is not permitted on this computer yet. Your internet connection goes on.",
  watched: "Monitored connection: {n}",
};
export const homeLabels: Record<Locale, typeof tr> = { tr, en };
