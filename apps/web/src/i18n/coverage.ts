/**
 * The 13 threat classes in plain words: what a rule looks for, what it cannot see, and which harmless
 * activity looks the same. States and detectors come from the API; these texts never add a claim to them.
 */
export const COVERAGE_CLASSES = [
  "dos", "ddos", "port_scan", "auth_abuse", "dns_tunnel", "dga", "botnet", "c2_beacon", "exfiltration",
  "arp_spoofing", "mitm", "lateral_movement", "unusual_behaviour",
] as const;
export const COVERAGE_STATES = ["supported", "partial", "research", "unsupported"] as const;
export type CoverageClass = (typeof COVERAGE_CLASSES)[number];
export type CoverageState = (typeof COVERAGE_STATES)[number];

type ClassText = { name: string; sees: string; blind: string; normal: string };

const tr = {
  title: "13 tehdit sınıfında kapsam",
  lead: "Hangi olay türü için kural çalışıyor, kural neyi göremiyor? Bu tablo bir başarı oranı değildir: hiçbir sınıfta bağımsız etiketli ölçüm yok.",
  profile: { windows_local: "Bu Windows kurulumu" },
  failed: "Kapsam tablosu okunamadı.",
  counts: "Sınıf sayıları",
  state: { supported: "Doğrudan aranır", partial: "Kısmi gösterge", research: "Araştırma", unsupported: "Desteklenmiyor" },
  stateHint: {
    supported: "Etkin kural bu olayı doğrudan arar.",
    partial: "Etkin kural olayın yalnız bir belirtisini görür.",
    research: "Kod var; bu kurulumda uyarı üretmez.",
    unsupported: "Kural veya gerekli görünürlük yok.",
  },
  columns: { name: "Sınıf", state: "Durum", rule: "Uyarı üreten kural", sees: "Neye bakar" },
  noRule: "Kural yok",
  indirect: "Dolaylı belirti (sayılmaz)",
  shares: "Aynı sinyali paylaşır; iki ayrı bulgu değildir",
  blind: "Göremediği",
  normal: "Aynı görünen normal etkinlik",
  details: "Sınırlar",
  noAlarm: "Uyarı olmaması, olayın yaşanmadığını göstermez.",
  classes: {
    dos: {
      name: "DoS", sees: "Tek adresten çok yoğun trafik ve bağlantı denemesi; yanıtsız UDP/ICMP yoğunluğu.",
      blind: "Hizmetin gerçekten aksayıp aksamadığı; düşük hızlı uygulama saldırıları.", normal: "Aynı adrese çok sayıda yeni bağlantı açan programlar, yanıt beklemeyen tek yönlü akış.",
    },
    ddos: {
      name: "DDoS", sees: "Tek hedefe, daha önce konuşmadığı çok sayıda kaynaktan gelen istenmeyen trafik.",
      blind: "Tek gözlem noktası bütün kaynakları görmez; NAT ve sahte adres kaynak sayısını bozar.", normal: "Aniden kalabalıklaşan yayın veya etkinlik.",
    },
    port_scan: {
      name: "Port taraması", sees: "10 saniyede en az 20 port veya 20 adrese hızlı TCP yoklaması.",
      blind: "Yavaş tarama, UDP taraması.", normal: "İzinli envanter ve zafiyet taraması.",
    },
    auth_abuse: {
      name: "Kimlik doğrulama suistimali", sees: "60 saniyede aynı hizmete en az 10 bağlantı; açık FTP'de en az 5 ret.",
      blind: "SSH ve RDP giriş sonucu şifrelidir. Sayılan bağlantıdır, başarısız giriş değil.", normal: "Betikler, izleme araçları, dosya eşitleme.",
    },
    dns_tunnel: {
      name: "DNS tünelleme", sees: "Aynı alan adı altında 60 saniyede en az 15 uzun ve rastgele görünen ad.",
      blind: "Şifreli DNS (DoH, DoT) içeriği; kesilmiş adlar.", normal: "Bulut ve CDN hizmetlerinin uzun adları.",
    },
    dga: {
      name: "DGA", sees: "60 saniyede en az 10 farklı, var olmayan alan adı (olağan dışı DNS soruları).",
      blind: "Zararlı yazılım ailesi. Kural aile adı veremez.", normal: "Yanlış yazılmış arama son eki, kapanmış hizmet adları.",
    },
    botnet: {
      name: "Botnet", sees: "Tek bilgisayardan üyelik belirlenemez.",
      blind: "Diğer cihazlar ve bağımsız işaretler.", normal: "Düzenli bağlantı üyelik göstergesi değildir.",
    },
    c2_beacon: {
      name: "C2 beaconing", sees: "Aynı hedefe düzenli aralıkla en az 8 bağlantı (7 aralık).",
      blind: "Düzensiz veya uzun aralıklı bağlantı; kısa oturum. 7 aralık dolmadan karar verilmez.", normal: "Güncelleme, saat eşitleme ve izleme servisleri.",
    },
    exfiltration: {
      name: "Veri sızdırma", sees: "60 saniyede tek dış hedefe en az 8 MiB ve en az 20 kat asimetrik yükleme.",
      blind: "Gönderilen içerik ve izin durumu.", normal: "Bulut yedeklemesi, video yükleme.",
    },
    arp_spoofing: {
      name: "ARP sahteciliği", sees: "İzleme süzgeci yalnız IP trafiğini alır; ARP çerçeveleri görülmez.",
      blind: "Bu sınıfın tamamı.", normal: "DHCP yenilemesi, yedek ağ geçidine geçiş.",
    },
    mitm: {
      name: "Şüpheli MITM", sees: "Sertifika ve ağ geçidi geçmişi toplanmaz.",
      blind: "Bu sınıfın tamamı.", normal: "Sertifika yenileme, kurumsal vekil sunucu, ağ değişikliği.",
    },
    lateral_movement: {
      name: "Yanal hareket", sees: "Keşiften sonra SSH ilişkisi yalnız ana sistemde aranır.",
      blind: "Diğer cihazların birbirine trafiği bu bilgisayardan geçmez.", normal: "Yönetici bakımı, uzaktan kurulum.",
    },
    unusual_behaviour: {
      name: "Olağandışı davranış", sees: "Haftalarca normal geçmiş ister; bu kurulumda yeterli geçmiş yok.",
      blind: "Kısa oturumdan kalıcı davranış profili çıkarılamaz.", normal: "Yeni uygulama, yeni çalışma düzeni.",
    },
  } satisfies Record<CoverageClass, ClassText>,
};

const en: typeof tr = {
  title: "Coverage of 13 threat classes",
  lead: "Which kinds of events have a running rule, and what can that rule not see? This table is not a success rate: no class has an independently labelled measurement.",
  profile: { windows_local: "This Windows installation" },
  failed: "The coverage table could not be read.",
  counts: "Classes by state",
  state: { supported: "Looked for directly", partial: "Partial indicator", research: "Research", unsupported: "Not supported" },
  stateHint: {
    supported: "A running rule looks for this event directly.",
    partial: "A running rule sees only one sign of the event.",
    research: "Code exists; it raises no alert in this installation.",
    unsupported: "There is no rule, or the needed traffic is not visible.",
  },
  columns: { name: "Class", state: "State", rule: "Alerting rule", sees: "What it looks at" },
  noRule: "No rule",
  indirect: "Side effect only (not counted)",
  shares: "Shares one signal; these are not two findings",
  blind: "Cannot see",
  normal: "Normal activity that looks the same",
  details: "Limits",
  noAlarm: "No alert does not mean that nothing happened.",
  classes: {
    dos: {
      name: "DoS", sees: "Very heavy traffic and connection attempts from one address; unanswered UDP/ICMP volume.",
      blind: "Whether the service really suffered; slow application-level attacks.", normal: "Programs that open very many connections to one address; one-way streams that expect no answer.",
    },
    ddos: {
      name: "DDoS", sees: "Unrequested traffic to one target from many sources it has not talked to before.",
      blind: "One observation point does not see every source; NAT and forged addresses distort the source count.", normal: "A broadcast or event that suddenly gets busy.",
    },
    port_scan: {
      name: "Port scan", sees: "Fast TCP probing of at least 20 ports or 20 hosts within 10 seconds.",
      blind: "Slow scans, UDP scans.", normal: "Permitted inventory and vulnerability scans.",
    },
    auth_abuse: {
      name: "Repeated sign-in attempts", sees: "At least 10 connections to one service in 60 seconds; at least 5 refusals on clear-text FTP.",
      blind: "SSH and RDP login results are encrypted. Connections are counted, not failed logins.", normal: "Scripts, monitoring tools, file sync.",
    },
    dns_tunnel: {
      name: "DNS tunneling", sees: "At least 15 long, random-looking names under one domain in 60 seconds.",
      blind: "Encrypted DNS (DoH, DoT) content; truncated names.", normal: "Long names of cloud and CDN services.",
    },
    dga: {
      name: "DGA", sees: "At least 10 different non-existent names in 60 seconds (unusual DNS questions).",
      blind: "The malware family. The rule cannot name one.", normal: "A mistyped search suffix, names of retired services.",
    },
    botnet: {
      name: "Botnet", sees: "Membership cannot be established from one computer.",
      blind: "Other devices and independent indicators.", normal: "A regular connection is not a sign of membership.",
    },
    c2_beacon: {
      name: "C2 beaconing", sees: "At least 8 connections to one destination at regular intervals (7 intervals).",
      blind: "Irregular or long intervals; short sessions. There is no decision before 7 intervals.", normal: "Update, time sync and monitoring services.",
    },
    exfiltration: {
      name: "Data exfiltration", sees: "At least 8 MiB to one external destination in 60 seconds, at least 20 times more out than in.",
      blind: "The content that was sent, and whether it was permitted.", normal: "Cloud backup, video upload.",
    },
    arp_spoofing: {
      name: "ARP spoofing", sees: "The capture filter takes IP traffic only; ARP frames are not seen.",
      blind: "This whole class.", normal: "DHCP renewal, failover to a standby gateway.",
    },
    mitm: {
      name: "Suspected MITM", sees: "No certificate or gateway history is collected.",
      blind: "This whole class.", normal: "Certificate renewal, a company proxy, a network change.",
    },
    lateral_movement: {
      name: "Lateral movement", sees: "Reconnaissance followed by SSH is looked for on the main system only.",
      blind: "Traffic between other devices does not pass through this computer.", normal: "Administrator maintenance, remote installation.",
    },
    unusual_behaviour: {
      name: "Unusual behaviour", sees: "Needs weeks of normal history; this installation does not have enough.",
      blind: "A short session cannot give a lasting behaviour profile.", normal: "A new application, a new way of working.",
    },
  },
};

export const coverageText = { tr, en };
