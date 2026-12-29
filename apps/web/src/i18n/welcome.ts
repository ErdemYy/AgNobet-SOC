import type { AnyIcon } from "@/components/shell/icons";

import type { Locale } from "./config";

/** UI-03 introduction. Every sentence describes what this version does; nothing here is a measurement. */
const tr = {
  title: "Tanıtım ve hazırlık", steps: ["Başlangıç", "Sistem durumu", "Gizlilik", "Bitiş"], progress: "Adım {n} / {total}: {name}",
  back: "Geri", next: "Devam", later: "Sonra", finish: "İzleme ekranını aç", finishTo: "İstenen sayfayı aç",
  answers: [
    ["shield", "AğNöbet nedir?", "Ağ trafiğini izler, şüpheli davranışı açıklar. Hiçbir şeyi engellemez; kararı siz verirsiniz."],
    ["pulse", "Hangi trafiği görür?", "Bu bilgisayarın gönderdiği ve aldığı trafiği. Diğer cihazların kendi aralarındaki trafik görünmez."],
    ["topology", "Cihazları nasıl tanır?", "Ağda kendiliğinden duyurulan bilgilerden. Tarama yapmaz; emin olmadığı cihaza tür yazmaz."],
    ["spark", "Yapay zekâ ne yapar?", "Üç deneysel model trafiğe puan verir. Uyarıyı modeller değil, sekiz kural üretir."],
  ] as [AnyIcon, string, string][],
  how: [["Düğmeye basın", "İzleme ekranındaki büyük düğme izlemeyi açar. İnternetinizi veya VPN'inizi değiştirmez."], ["Ağı seçin ve izin verin", "Yalnız kendi ağınızı veya izinli olduğunuz ağı izleyin. İzin her ağ için ayrıca sorulur."], ["Sonuçları izleyin", "Trafik, cihazlar ve uyarılar aynı ekranda belirir. İstediğiniz an durdurabilirsiniz."]] as [string, string][],
  start: {
    title: "AğNöbet'e hoş geldiniz", lead: "Bu kısa tanıtım dört adımdır. İzleme başlatmaz ve ağ yetkisi vermez.",
    language: "Dil", role: "Rolünüz",
    roles: {
      admin: "Yönetici. İzlemeyi başlatıp durdurabilir, veri kaynaklarını ve hesapları yönetebilirsiniz.",
      analyst: "Analist. Sinyalleri ve olayları inceleyebilirsiniz. İzleme ve hesap ayarları yöneticidedir.",
    },
    sees: "Ne görür", seesText: "Ağ trafiğinin özetini, kurallara uyan şüpheli davranışları ve bunlardan oluşan olayları.",
    limits: "Ne göremez", limitsText: "Şifreli içeriği ve bu bilgisayara ya da veri kaynağına ulaşmayan trafiği. Uyarı olmaması ağın güvende olduğunu göstermez.",
  },
  system: {
    title: "Sistem durumu", lead: "Bu adım yalnız durumu okur. Hiçbir şeyi açmaz, Windows izni istemez.", refresh: "Yeniden denetle",
    service: "Uygulama hizmeti", capture: "Windows izleme", npcap: "Npcap", permission: "Fiziksel izleme", sensors: "Kayıtlı veri kaynakları",
    states: { checking: "Denetleniyor", ready: "Hazır", missing: "Eksik", unreachable: "Ulaşılamıyor", unsupported: "Bu kurulumda yok", off: "Kapalı", unchecked: "Denetlenmedi" },
    serviceReady: "Sunucu yanıt veriyor.", serviceDown: "Sunucu yanıt vermiyor ya da bir bileşeni çalışmıyor.",
    captureReady: "Kullanılabilir ağ bağlantısı bulundu.", captureUnscanned: "Ağ bağlantıları henüz taranmadı. Yönetici, İzleme ekranından tarayabilir.",
    captureMissing: "Kullanılabilir ağ bağlantısı bulunamadı.", captureUnsupported: "Paket izleme yalnız Windows sürümünde bulunur.",
    npcapReady: "Kurulu ve yalnız yöneticiye açık.", npcapMissing: "Kurulu değil ya da güvenlik denetiminden geçmedi. Kayıtlı veriler yine incelenebilir.",
    permissionOn: "Ayar açık. Her oturum yine ayrı ağ onayı ister.", permissionOff: "Ayar kapalı. İsterseniz yönetici daha sonra açabilir.",
    sensorsActive: "{active} / {total} veri kaynağı etkin.", sensorsIdle: "{total} veri kaynağı kayıtlı, etkin olan yok.", sensorsNone: "Kayıtlı veri kaynağı yok. Windows izleme veri kaynağı kaydı gerektirmez.",
    sensorsNoneServer: "Kayıtlı veri kaynağı yok. Yönetici, Veri kaynakları sayfasından ekleyebilir.",
    unreadable: "Durum okunamadı.",
  },
  privacy: {
    title: "Gizlilik ve kayıtlar", lead: "Neyin toplandığı ve nerede kaldığı.",
    collected: "Toplanan", collectedWindows: "Paketlerin yalnız ilk 128 baytı okunur: zaman, protokol, port ve boyut. İzleme, paketleri diske yazmaz.",
    collectedServer: "Suricata ve Zeek kayıtlarından gelen olay bilgileri.",
    masking: "Adresler", maskingWindows: "Canlı izlemede adresler maskeli etiket olarak gösterilir.", maskingServer: "Adresler veri kaynağının bildirdiği biçimde saklanır.",
    retention: "Saklama", retentionText: "Sinyaller ve olaylar bu kurulumda kalır. Otomatik olarak silinmez.",
    source: "Veri kaynağı", sourceText: "Her kayıt kaynağını taşır: gerçek ağ, güvenli deneme ya da kayıt dosyası. Bunlar birbirine karıştırılmaz.",
    editable: "Değiştirebilecekleriniz", editableAdmin: "Gerçek ağı izleme ayarı ve tablet bağlantısı. Siz açmadıkça ikisi de kapalıdır.",
    editableAdminServer: "Veri kaynağı kayıtları ve kullanıcı hesapları.", editableAnalyst: "Yalnız arayüz dili. Diğer ayarlar yöneticidedir.",
    links: { live: "İzleme", tablet: "Tablet bağlantısı", sensors: "Veri kaynakları", users: "Kullanıcılar" },
  },
  finishStep: {
    title: "Hazırsınız", lead: "Bu tanıtımı menüdeki Yardım bölümünden yeniden açabilirsiniz.", guide: "Kısa kılavuz (isteğe bağlı)",
    items: [
      { href: "/command-center", name: "Genel durum", text: "Güncel durum, trafik ve öncelikli incelemeler." },
      { href: "/detections", name: "Uyarılar", text: "Tek tek sinyaller ve her birinin kanıtı." },
      { href: "/incidents", name: "Olaylar", text: "Birbiriyle ilişkili sinyaller ve inceleme notları." },
    ],
  },
};
const en: typeof tr = {
  title: "Introduction and readiness", steps: ["Start", "System status", "Privacy", "Finish"], progress: "Step {n} of {total}: {name}",
  back: "Back", next: "Continue", later: "Later", finish: "Open Monitoring", finishTo: "Open the requested page",
  answers: [
    ["shield", "What is AğNöbet?", "It watches network traffic and explains suspicious behaviour. It blocks nothing; you decide."],
    ["pulse", "Which traffic does it see?", "What this computer sends and receives. Traffic between other devices does not appear."],
    ["topology", "How does it know devices?", "From what is announced on the network by itself. It does not scan, and names no kind it is unsure of."],
    ["spark", "What does the AI do?", "Three experimental models score the traffic. Alerts come from eight rules, not from the models."],
  ],
  how: [["Press the button", "The large button on the Monitoring page starts monitoring. It does not change your internet or VPN."], ["Choose the network and permit it", "Monitor only your own network or one you are allowed to. Every network is asked about separately."], ["Watch the results", "Traffic, devices and alerts appear on one page. You can stop at any time."]],
  start: {
    title: "Welcome to AğNöbet", lead: "This short introduction has four steps. It starts no monitoring and grants no network authorization.",
    language: "Language", role: "Your role",
    roles: {
      admin: "Administrator. You can start and stop monitoring and manage data sources and accounts.",
      analyst: "Analyst. You can review signals and incidents. Monitoring and account settings belong to the administrator.",
    },
    sees: "What it sees", seesText: "A summary of network traffic, suspicious behaviour that matches the rules, and the incidents built from it.",
    limits: "What it cannot see", limitsText: "Encrypted content, and traffic that does not reach this computer or a data source. No alert does not mean that the network is safe.",
  },
  system: {
    title: "System status", lead: "This step only reads the status. It turns nothing on and asks for no Windows permission.", refresh: "Check again",
    service: "Application service", capture: "Windows capture", npcap: "Npcap", permission: "Permission to monitor", sensors: "Registered data sources",
    states: { checking: "Checking", ready: "Ready", missing: "Missing", unreachable: "Unreachable", unsupported: "Not in this installation", off: "Off", unchecked: "Not checked" },
    serviceReady: "The server is responding.", serviceDown: "The server is not responding, or one of its components is not running.",
    captureReady: "A usable network connection was found.", captureUnscanned: "Network connections have not been scanned yet. An administrator can scan them on the Monitoring page.",
    captureMissing: "No usable network connection was found.", captureUnsupported: "Packet capture exists only in the Windows edition.",
    npcapReady: "Installed and open to administrators only.", npcapMissing: "Not installed, or it did not pass the security check. Recorded data can still be reviewed.",
    permissionOn: "The setting is on. Each session still needs its own network authorization.", permissionOff: "The setting is off. An administrator can turn it on later.",
    sensorsActive: "{active} of {total} data sources active.", sensorsIdle: "{total} data sources registered, none active.", sensorsNone: "No registered data source. Windows capture does not need one.",
    sensorsNoneServer: "No registered data source. An administrator can add one on the Data sources page.",
    unreadable: "The status could not be read.",
  },
  privacy: {
    title: "Privacy and records", lead: "What is collected and where it stays.",
    collected: "Collected", collectedWindows: "Only the first 128 bytes of each packet are read: time, protocol, port and size. Monitoring writes no packets to disk.",
    collectedServer: "Event details from Suricata and Zeek records.",
    masking: "Addresses", maskingWindows: "Live monitoring shows addresses as masked tags.", maskingServer: "Addresses are stored as the data source reports them.",
    retention: "Retention", retentionText: "Signals and incidents stay in this installation. They are not deleted automatically.",
    source: "Data source", sourceText: "Every record carries its source: real network, safe test or recorded file. They are never mixed.",
    editable: "What you can change", editableAdmin: "The setting for monitoring the real network and the tablet connection. Both stay off until you turn them on.",
    editableAdminServer: "Data source registrations and user accounts.", editableAnalyst: "Only the interface language. Other settings belong to the administrator.",
    links: { live: "Monitoring", tablet: "Tablet connection", sensors: "Data sources", users: "Users" },
  },
  finishStep: {
    title: "You are ready", lead: "You can open this introduction again from Help in the menu.", guide: "Short guide (optional)",
    items: [
      { href: "/command-center", name: "Overall status", text: "Current status, traffic and items to review first." },
      { href: "/detections", name: "Alerts", text: "Single signals and the evidence for each." },
      { href: "/incidents", name: "Incidents", text: "Related signals and review notes." },
    ],
  },
};
export const welcomeLabels: Record<Locale, typeof tr> = { tr, en };
export type WelcomeLabels = typeof tr;
