import type { Locale } from "./config";

/** UI-03 introduction. Every sentence describes what this version does; nothing here is a measurement. */
const tr = {
  title: "Tanıtım ve hazırlık", steps: ["Başlangıç", "Sistem durumu", "Gizlilik", "Bitiş"], progress: "Adım {n} / {total}: {name}",
  back: "Geri", next: "Devam", later: "Sonra", finish: "Komuta Merkezi'ni aç", finishTo: "İstenen sayfayı aç",
  start: {
    title: "AğNöbet'e hoş geldiniz", lead: "Bu kısa tanıtım dört adımdır. İzleme başlatmaz ve ağ yetkisi vermez.",
    language: "Dil", role: "Rolünüz",
    roles: {
      admin: "Yönetici. İzlemeyi başlatıp durdurabilir, sensörleri ve hesapları yönetebilirsiniz.",
      analyst: "Analist. Sinyalleri ve olayları inceleyebilirsiniz. İzleme ve hesap ayarları yöneticidedir.",
    },
    sees: "Ne görür", seesText: "Ağ trafiğinin özetini, kurallara uyan şüpheli davranışları ve bunlardan oluşan olayları.",
    limits: "Ne göremez", limitsText: "Şifreli içeriği ve bu bilgisayara ya da sensöre ulaşmayan trafiği. Alarm olmaması ağın güvende olduğunu göstermez.",
  },
  system: {
    title: "Sistem durumu", lead: "Bu adım yalnız durumu okur. Hiçbir şeyi açmaz, Windows izni istemez.", refresh: "Yeniden denetle",
    service: "Uygulama hizmeti", capture: "Windows yakalama", npcap: "Npcap", permission: "Fiziksel izleme", sensors: "Kayıtlı sensörler",
    states: { checking: "Denetleniyor", ready: "Hazır", missing: "Eksik", unreachable: "Ulaşılamıyor", unsupported: "Bu kurulumda yok", off: "Kapalı", unchecked: "Denetlenmedi" },
    serviceReady: "Sunucu yanıt veriyor.", serviceDown: "Sunucu yanıt vermiyor ya da bir bileşeni çalışmıyor.",
    captureReady: "Kullanılabilir ağ bağdaştırıcısı bulundu.", captureUnscanned: "Bağdaştırıcılar henüz taranmadı. Yönetici, Canlı trafik sayfasından tarayabilir.",
    captureMissing: "Kullanılabilir bağdaştırıcı bulunamadı.", captureUnsupported: "Paket yakalama yalnız Windows sürümünde bulunur.",
    npcapReady: "Kurulu ve yalnız yöneticiye açık.", npcapMissing: "Kurulu değil ya da güvenlik denetiminden geçmedi. Kayıtlı veriler yine incelenebilir.",
    permissionOn: "Ayar açık. Her oturum yine ayrı ağ onayı ister.", permissionOff: "Ayar kapalı. İsterseniz yönetici daha sonra açabilir.",
    sensorsActive: "{active} / {total} sensör etkin.", sensorsIdle: "{total} sensör kayıtlı, etkin olan yok.", sensorsNone: "Kayıtlı sensör yok. Windows yakalama sensör kaydı gerektirmez.",
    sensorsNoneServer: "Kayıtlı sensör yok. Yönetici, Sensörler sayfasından ekleyebilir.",
    unreadable: "Durum okunamadı.",
  },
  privacy: {
    title: "Gizlilik ve kayıtlar", lead: "Neyin toplandığı ve nerede kaldığı.",
    collected: "Toplanan", collectedWindows: "Paketlerin yalnız ilk 128 baytı okunur: zaman, protokol, port ve boyut. Fiziksel izleme paketleri diske yazmaz.",
    collectedServer: "Suricata ve Zeek kayıtlarından gelen olay bilgileri.",
    masking: "Adresler", maskingWindows: "Canlı izlemede adresler maskeli etiket olarak gösterilir.", maskingServer: "Adresler sensörün bildirdiği biçimde saklanır.",
    retention: "Saklama", retentionText: "Sinyaller ve olaylar bu kurulumda kalır. Otomatik olarak silinmez.",
    source: "Veri kaynağı", sourceText: "Her kayıt kaynağını taşır: canlı ağ, laboratuvar ya da çevrimdışı dosya. Bunlar birbirine karıştırılmaz.",
    editable: "Değiştirebilecekleriniz", editableAdmin: "Fiziksel izleme ayarı ve tabletle takip. İkisi de siz açmadıkça kapalıdır.",
    editableAdminServer: "Sensör kayıtları ve kullanıcı hesapları.", editableAnalyst: "Yalnız arayüz dili. Diğer ayarlar yöneticidedir.",
    links: { live: "Canlı trafik", tablet: "Tablet ile takip", sensors: "Sensörler", users: "Kullanıcılar" },
  },
  finishStep: {
    title: "Hazırsınız", lead: "Bu tanıtımı Ayarlar bölümünden yeniden açabilirsiniz.", guide: "Kısa kılavuz (isteğe bağlı)",
    items: [
      { href: "/command-center", name: "Komuta Merkezi", text: "Güncel durum, trafik ve öncelikli incelemeler." },
      { href: "/detections", name: "Tehdit merkezi", text: "Tek tek sinyaller ve her birinin kanıtı." },
      { href: "/incidents", name: "Olaylar", text: "Birbiriyle ilişkili sinyaller ve inceleme notları." },
    ],
  },
};
const en: typeof tr = {
  title: "Introduction and readiness", steps: ["Start", "System status", "Privacy", "Finish"], progress: "Step {n} of {total}: {name}",
  back: "Back", next: "Continue", later: "Later", finish: "Open the Command Center", finishTo: "Open the requested page",
  start: {
    title: "Welcome to AğNöbet", lead: "This short introduction has four steps. It starts no monitoring and grants no network authorization.",
    language: "Language", role: "Your role",
    roles: {
      admin: "Administrator. You can start and stop monitoring and manage sensors and accounts.",
      analyst: "Analyst. You can review signals and incidents. Monitoring and account settings belong to the administrator.",
    },
    sees: "What it sees", seesText: "A summary of network traffic, suspicious behaviour that matches the rules, and the incidents built from it.",
    limits: "What it cannot see", limitsText: "Encrypted content, and traffic that does not reach this computer or a sensor. No alert does not mean that the network is safe.",
  },
  system: {
    title: "System status", lead: "This step only reads the status. It turns nothing on and asks for no Windows permission.", refresh: "Check again",
    service: "Application service", capture: "Windows capture", npcap: "Npcap", permission: "Physical monitoring", sensors: "Registered sensors",
    states: { checking: "Checking", ready: "Ready", missing: "Missing", unreachable: "Unreachable", unsupported: "Not in this installation", off: "Off", unchecked: "Not checked" },
    serviceReady: "The server is responding.", serviceDown: "The server is not responding, or one of its components is not running.",
    captureReady: "A usable network adapter was found.", captureUnscanned: "Adapters have not been scanned yet. An administrator can scan them on the Live traffic page.",
    captureMissing: "No usable adapter was found.", captureUnsupported: "Packet capture exists only in the Windows edition.",
    npcapReady: "Installed and open to administrators only.", npcapMissing: "Not installed, or it did not pass the security check. Recorded data can still be reviewed.",
    permissionOn: "The setting is on. Each session still needs its own network authorization.", permissionOff: "The setting is off. An administrator can turn it on later.",
    sensorsActive: "{active} of {total} sensors active.", sensorsIdle: "{total} sensors registered, none active.", sensorsNone: "No registered sensor. Windows capture does not need one.",
    sensorsNoneServer: "No registered sensor. An administrator can add one on the Sensors page.",
    unreadable: "The status could not be read.",
  },
  privacy: {
    title: "Privacy and records", lead: "What is collected and where it stays.",
    collected: "Collected", collectedWindows: "Only the first 128 bytes of each packet are read: time, protocol, port and size. Physical monitoring writes no packets to disk.",
    collectedServer: "Event details from Suricata and Zeek records.",
    masking: "Addresses", maskingWindows: "Live monitoring shows addresses as masked tags.", maskingServer: "Addresses are stored as the sensor reports them.",
    retention: "Retention", retentionText: "Signals and incidents stay in this installation. They are not deleted automatically.",
    source: "Data source", sourceText: "Every record carries its source: live network, laboratory or offline file. They are never mixed.",
    editable: "What you can change", editableAdmin: "The physical monitoring setting and tablet monitoring. Both stay off until you turn them on.",
    editableAdminServer: "Sensor registrations and user accounts.", editableAnalyst: "Only the interface language. Other settings belong to the administrator.",
    links: { live: "Live traffic", tablet: "Tablet monitoring", sensors: "Sensors", users: "Users" },
  },
  finishStep: {
    title: "You are ready", lead: "You can open this introduction again from Settings.", guide: "Short guide (optional)",
    items: [
      { href: "/command-center", name: "Command Center", text: "Current status, traffic and items to review first." },
      { href: "/detections", name: "Threat center", text: "Single signals and the evidence for each." },
      { href: "/incidents", name: "Incidents", text: "Related signals and review notes." },
    ],
  },
};
export const welcomeLabels: Record<Locale, typeof tr> = { tr, en };
export type WelcomeLabels = typeof tr;
