/**
 * Demo Studio copy (TR/EN). Facts that change with the installation (counts, statuses, hashes, MITRE techniques)
 * come from the API; this file only explains them.
 */
type ScenarioText = { title: string; summary: string; prerequisites: string; expected: string; falsePositive: string };
type Step = { title: string; body: string };

const scenariosTr: Record<string, ScenarioText> = {
  portscan: {
    title: "PortScan (dikey)", summary: "Tek bir kaynağın aynı hedefte çok sayıda farklı porta bağlantı denemesi.",
    prerequisites: "Sentetik lab senaryo kaydı; Zeek conn kayıtları ve AğNöbet davranış kuralı.",
    expected: "port_scan.vertical_port_scan sinyali ve ilişkili olay kaydı.",
    falsePositive: "Zafiyet tarayıcıları ve yönetim araçları da benzer desen üretir; yalnız izinli lab trafiğiyle gösterilir.",
  },
  horizontal_portscan: {
    title: "Yatay PortScan", summary: "Bir kaynağın aynı portu çok sayıda hedefte denemesi (ağ keşfi).",
    prerequisites: "Sentetik lab senaryo kaydı; Zeek conn kayıtları.",
    expected: "port_scan.horizontal_port_scan sinyali; mevcut kaynak olayına bağlanır.",
    falsePositive: "Ağ envanter araçları ve servis keşfi yatay desen üretebilir. Bu kural çevrimdışı SOC kuralıdır, fiziksel canlı kabul değildir.",
  },
  dns: {
    title: "DNS anomalileri", summary: "Uzun etiketli DNS tünelleme ve yüksek entropili NXDOMAIN (DGA) davranışı.",
    prerequisites: "Sentetik lab senaryo kaydı; Zeek dns kayıtları.",
    expected: "dns_tunneling ve dga sinyalleri.",
    falsePositive: "CDN ve telemetri alan adları uzun veya rastgele görünebilir; eşikler sabittir, sunum için değiştirilmez.",
  },
  ssh: {
    title: "SSH bağlantı davranışı", summary: "Kısa sürede tekrarlanan SSH bağlantı patlaması.",
    prerequisites: "Sentetik lab senaryo kaydı; Zeek ssh ve conn kayıtları.",
    expected: "ssh_bruteforce.ssh_connection_burst sinyali (düşük önem).",
    falsePositive: "Başarılı otomasyon (Ansible, yedekleme) bağlantı patlaması üretir; kural parola denemesi iddia etmez, bu nedenle MITRE tekniği atanmaz.",
  },
  suricata_signature: {
    title: "Suricata imza eşleşmesi", summary: "Gerçek Suricata 8.0.8 motorunun yerel lab kuralıyla eşleşmesi.",
    prerequisites: "Lab fixture kaydı; yerel Suricata kurulumu (ikili hash'i doğrulanmış).",
    expected: "ids_signature.suricata_sid_9000001 (zararsız lab kanaryası).",
    falsePositive: "Kural yalnız sentetik kanarya URI'sini eşler; gerçek bir saldırı imzası değildir, motorun PCAP'i incelediğini kanıtlar.",
  },
  beaconing: {
    title: "HTTP Beaconing", summary: "Düzenli aralıklarla tekrarlanan HTTP istekleri.",
    prerequisites: "Sentetik lab senaryo kaydı; Zeek http ve conn kayıtları.",
    expected: "beaconing.periodic_http_beacon sinyali (çevrimdışı).",
    falsePositive: "Güncelleme denetimleri ve izleme ajanları da periyodiktir. Canlı beaconing dedektörü Shadow Mode'dadır.",
  },
  udp_icmp_flood: {
    title: "UDP/ICMP Flood araştırması", summary: "Yüksek paket oranlı UDP/ICMP pencerelerinin Shadow Mode değerlendirmesi.",
    prerequisites: "CSE-CIC-IDS2018 pencere kanıtı; kitte PCAP yok.",
    expected: "Shadow Mode adayı; canlı alarm üretmez.",
    falsePositive: "Yalnız hacim ve protokol payı değerlendirildi; yanıt oranı ve konuşma geçmişi ölçülemedi. ICMP duyarlılığı ölçülmedi.",
  },
  normal: {
    title: "Normal ağ trafiği", summary: "DNS, HTTP, TLS ve başarılı SSH içeren temel kayıtta davranış sinyali üretilmediğinin gösterilmesi.",
    prerequisites: "Lab fixture kaydı (gerçek Suricata + Zeek analizi); UDP/ICMP benign pencere kanıtı.",
    expected: "Davranış dedektörlerinden sıfır sinyal; yalnız bilinçli lab imza kanaryası.",
    falsePositive: "Sonuç gerçek analizden gelir, yapay olarak sıfırlanmaz. Kanarya imzası bir saldırı değildir ve ayrıca gösterilir.",
  },
  soc_case: {
    title: "SOC olay yönetimi", summary: "Sinyalden olay kaydına, kanıta ve analist işlemine kadar zincir.",
    prerequisites: "SOC'de olay kaydı; analist veya yönetici oturumu.",
    expected: "Atama, not, durum geçişi ve audit kaydı gerçek API'lerle.",
    falsePositive: "Sunum değişiklikleri kalıcıdır; ayrı demo profili önerilir.",
  },
  live_portscan: {
    title: "İzole gerçek zamanlı PortScan", summary: "Npcap loopback üzerinde 127.77.0.0/24 lab ağında tek dumpcap ile canlı analiz.",
    prerequisites: "BitLocker koruması, izolasyon ve kaynak ayrımı attestasyonları, iki yayın anahtarı, motorlar, yönetici ve ayrı açık izin.",
    expected: "lab_live kökenli sinyal; fiziksel ağ asla kullanılmaz.",
    falsePositive: "Bu kurulumda kabul edilmediyse başlatılamaz ve sunumda atlanır.",
  },
};

const scenariosEn: Record<string, ScenarioText> = {
  portscan: {
    title: "PortScan (vertical)", summary: "One source trying many different ports on the same target.",
    prerequisites: "Synthetic lab scenario recording; Zeek conn records and the AğNöbet behaviour rule.",
    expected: "port_scan.vertical_port_scan signal and its incident.",
    falsePositive: "Vulnerability scanners and management tools produce similar patterns; shown with authorised lab traffic only.",
  },
  horizontal_portscan: {
    title: "Horizontal PortScan", summary: "One source trying the same port on many targets (network discovery).",
    prerequisites: "Synthetic lab scenario recording; Zeek conn records.",
    expected: "port_scan.horizontal_port_scan signal; joins the existing source incident.",
    falsePositive: "Inventory and service-discovery tools can look horizontal. This is an offline SOC rule, not a physical live acceptance.",
  },
  dns: {
    title: "DNS anomalies", summary: "Long-label DNS tunnelling and high-entropy NXDOMAIN (DGA) behaviour.",
    prerequisites: "Synthetic lab scenario recording; Zeek dns records.",
    expected: "dns_tunneling and dga signals.",
    falsePositive: "CDN and telemetry domains can look long or random; thresholds are fixed and not tuned for the demo.",
  },
  ssh: {
    title: "SSH connection behaviour", summary: "A burst of repeated SSH connections in a short time.",
    prerequisites: "Synthetic lab scenario recording; Zeek ssh and conn records.",
    expected: "ssh_bruteforce.ssh_connection_burst signal (low severity).",
    falsePositive: "Successful automation (Ansible, backups) bursts too; the rule does not claim password guessing, so no MITRE technique is assigned.",
  },
  suricata_signature: {
    title: "Suricata signature match", summary: "The real Suricata 8.0.8 engine matching the local lab rule.",
    prerequisites: "Lab fixture recording; local Suricata install (binary hash verified).",
    expected: "ids_signature.suricata_sid_9000001 (harmless lab canary).",
    falsePositive: "The rule only matches the synthetic canary URI; it is not an attack signature, it proves the engine inspected the PCAP.",
  },
  beaconing: {
    title: "HTTP beaconing", summary: "HTTP requests repeated at regular intervals.",
    prerequisites: "Synthetic lab scenario recording; Zeek http and conn records.",
    expected: "beaconing.periodic_http_beacon signal (offline).",
    falsePositive: "Update checks and monitoring agents are periodic too. The live beaconing detector stays in Shadow Mode.",
  },
  udp_icmp_flood: {
    title: "UDP/ICMP flood research", summary: "Shadow Mode evaluation of high-rate UDP/ICMP windows.",
    prerequisites: "CSE-CIC-IDS2018 window evidence; no PCAP in the kit.",
    expected: "Shadow Mode candidate; no live alert.",
    falsePositive: "Only volume and protocol share were evaluated; reply ratio and conversation history were not measurable. ICMP recall was not measured.",
  },
  normal: {
    title: "Normal network traffic", summary: "A baseline with DNS, HTTP, TLS and successful SSH produces no behavioural signal.",
    prerequisites: "Lab fixture recording (real Suricata + Zeek analysis); UDP/ICMP benign window evidence.",
    expected: "Zero behavioural signals; only the deliberate lab signature canary.",
    falsePositive: "The result comes from real analysis, never forced to zero. The canary is not an attack and is shown separately.",
  },
  soc_case: {
    title: "SOC case management", summary: "The chain from signal to incident, evidence and analyst action.",
    prerequisites: "Incidents in the SOC; analyst or administrator session.",
    expected: "Assignment, note, status change and audit through the real APIs.",
    falsePositive: "Demo changes persist; a separate demo profile is recommended.",
  },
  live_portscan: {
    title: "Isolated real-time PortScan", summary: "Live analysis with a single dumpcap on the 127.77.0.0/24 lab network over Npcap loopback.",
    prerequisites: "BitLocker protection, isolation and source-separation attestations, both publish switches, engines, administrator and separate explicit consent.",
    expected: "lab_live signal; the physical network is never used.",
    falsePositive: "If not accepted on this installation it cannot start and is skipped in the presentation.",
  },
};

const stepsTr: Step[] = [
  { title: "AğNöbet nedir?", body: "Yerel çalışan bir ağ saldırı tespit ve SOC platformu: Suricata ve Zeek motor çıktılarını gözleme, sinyale, olay kaydına ve kanıta dönüştürür. Sunum internet gerektirmez." },
  { title: "Mimari ve gerçek motorlar", body: "Suricata 8.0.8 Windows'ta yerel, Zeek 9.0.2 WSL'de yalıtılmış çalışır. Motor ikilileri ve yapılandırmaları hash ile sabitlenmiştir. Aşağıda bu bilgisayardaki gerçek motor durumu görünür." },
  { title: "Normal trafik analizi", body: "Önce saldırı olmayan kaydı gösteriyoruz: DNS, HTTP, TLS ve başarılı SSH içeren kayıtta davranış dedektörleri sinyal üretmez." },
  { title: "PortScan analizi", body: "Dikey ve yatay PortScan, Zeek bağlantı kayıtlarından türetilen davranış kurallarıyla tespit edilir ve aynı kaynağın olay kaydında birleşir." },
  { title: "DNS, SSH ve Suricata örnekleri", body: "DNS tünelleme/DGA, SSH bağlantı patlaması ve Suricata imza eşleşmesi: davranış ve imza tespiti ayrı rozetlerle gösterilir." },
  { title: "SOC olay incelemesi", body: "Olay kaydında önem, kaynak türü, sinyal ilişkileri ve zaman çizelgesi görülür. Atama, not ve kapatma gerçek API ile yapılır." },
  { title: "Kanıt ve audit", body: "Her olay, PCAP SHA-256'sı ve motor kayıtlarıyla izlenebilir. Her yönetici işlemi audit günlüğüne yazılır; token'lar asla yazılmaz." },
  { title: "İzole canlı laboratuvar", body: "Canlı lab yalnız tüm koşullar sağlandığında ve ayrı açık izinle başlar. Bu kurulumda kabul edilmediyse bu adım atlanır." },
  { title: "Sonuçlar ve sınırlamalar", body: "Gösterilen sonuçlar gerçek motor analizinden gelir. Sentetik lab kayıtları sentetik olarak etiketlenir. DDoS ve beaconing canlı dedektörleri Shadow Mode'dadır; Botnet modeli engellidir." },
];

const stepsEn: Step[] = [
  { title: "What is AğNöbet?", body: "A locally running network intrusion detection and SOC platform: it turns Suricata and Zeek engine output into observations, signals, incidents and evidence. The presentation needs no internet." },
  { title: "Architecture and real engines", body: "Suricata 8.0.8 runs natively on Windows, Zeek 9.0.2 isolated in WSL. Engine binaries and configurations are hash-pinned. The real engine state on this computer is shown below." },
  { title: "Normal traffic analysis", body: "We start with traffic that is not an attack: a recording with DNS, HTTP, TLS and successful SSH produces no behavioural signal." },
  { title: "PortScan analysis", body: "Vertical and horizontal PortScan are detected by behaviour rules over Zeek connection records and merge into the same source incident." },
  { title: "DNS, SSH and Suricata examples", body: "DNS tunnelling/DGA, an SSH connection burst and a Suricata signature match: behaviour and signature detection carry separate badges." },
  { title: "SOC incident review", body: "The incident shows severity, source type, related signals and its timeline. Assignment, notes and closure use the real API." },
  { title: "Evidence and audit", body: "Every incident traces back to the PCAP SHA-256 and the engine records. Every administrative action is audited; tokens are never written." },
  { title: "Isolated live lab", body: "The live lab starts only when every condition holds and with separate explicit consent. If it is not accepted on this installation, this step is skipped." },
  { title: "Results and limitations", body: "Results shown come from real engine analysis. Synthetic lab recordings are labelled synthetic. The live DDoS and beaconing detectors are in Shadow Mode; the botnet model is blocked." },
];

export const demoStudioLabels = {
  tr: {
    eyebrow: "Windows · Sunum Laboratuvarı", title: "Demo Studio", lead: "Gerçek motorlar, gerçek analiz ve SOC zinciri üzerinde kurulu sunum alanı. Doğrulanmamış hiçbir senaryo hazır gösterilmez.",
    sections: { library: "Senaryo Kütüphanesi", pcap: "PCAP Analiz Merkezi", normal: "Normal Trafik Karşılaştırması", live: "İzole Canlı Laboratuvar", soc: "SOC Olay İncelemesi", presentation: "Sunum Akışı", health: "Demo Sağlık Kontrolü" },
    sectionNav: "Demo Studio bölümleri",
    status: { ready: "Hazır", limited: "Kısıtlı", blocked: "Engelli" },
    loading: "Yükleniyor…", unavailable: "Demo Studio verisi alınamadı. Yerel servis yanıt vermiyor olabilir.",
    fields: { category: "Tehdit kategorisi", source: "Veri kaynağı", engine: "Motor", prerequisites: "Ön koşullar", expected: "Beklenen tespit", verified: "Gerçekte doğrulanmış sonuç", mitre: "MITRE ATT&CK", falsePositive: "Yanlış pozitif sınırlaması", reasons: "Durum gerekçesi", noMitre: "Kanıtlı teknik yok" },
    categories: { reconnaissance: "Keşif", command_and_control: "Komuta-kontrol", credential_access: "Kimlik erişimi", signature: "İmza", impact: "Etki (Shadow)", baseline: "Temel davranış", response: "Müdahale" } as Record<string, string>,
    sources: { lab_simulation: "Sentetik lab kaydı", pcap_replay: "PCAP kaydı", soc: "SOC kayıtları", lab_live: "İzole canlı lab" } as Record<string, string>,
    engines: { "zeek+behaviour": "Zeek + davranış kuralı", suricata: "Suricata imzası", live_ids_shadow: "Canlı IDS · Shadow", "suricata+zeek+behaviour": "Suricata + Zeek + davranış", soc: "SOC", "dumpcap+suricata+zeek": "dumpcap + Suricata + Zeek" } as Record<string, string>,
    verified: { signals: "sinyal", incidents: "olay kaydı", events: "gözlem", behavioural: "davranış sinyali", canary: "imza kanaryası", detectedAt: "ilk tespit", tp: "TP", fp: "FP", tn: "TN", fn: "FN" },
    open: "Senaryoyu aç", analyse: "Gerçek analiz çalıştır", openSoc: "SOC'de görüntüle", select: "Senaryo seç",
    pages: { "/detections": "Tespitler", "/incidents": "Olaylar", "/admin/audit": "Denetim kaydı", "/live": "Canlı Ağ İzleme", "/telemetry": "Telemetri" } as Record<string, string>,
    pcap: {
      choose: "PCAP/PCAPNG seç", hint: "Bilgisayardan veya USB bellekten. En çok 64 MiB. Dosya yalnız veri olarak işlenir.", analysing: "Gerçek motorlar çalışıyor…",
      catalog: "Kit kayıtları", sha: "SHA-256", size: "Boyut", packets: "Paket", license: "Kullanım izni", synthetic: "Sentetik", publicDataset: "Kamu veri seti",
      available: "Bu bilgisayarda doğrulandı", missing: "Bu bilgisayarda yok", notOffline: "Suricata/Zeek için değil (replay kaydı)",
      result: "Analiz sonucu", analysedNow: "Şimdi analiz edildi", duplicate: "Aynı bayt daha önce analiz edilmişti; mevcut koşu gösteriliyor",
      published: "SOC'ye eklendi", notPublished: "SOC'de zaten var; tekrar eklenmedi", comparison: "Kayıtlı sonuçla karşılaştırma", match: "eşleşti", mismatch: "farklı",
      adminOnly: "Analiz yönetici rolü gerektirir.", origin: "Köken", neverLive: "Çevrimdışı analiz hiçbir zaman canlı sayılmaz.",
      errors: { pcap_magic: "Dosya PCAP/PCAPNG değil.", pcap_name: "Dosya adı güvenli değil veya uzantı .pcap/.pcapng/.cap değil.", pcap_size: "Dosya boyutu sınır dışında (en çok 64 MiB).", pcap_header_invalid: "PCAP başlığı geçersiz.", pcap_record_invalid: "PCAP kayıtları tutarsız.", pcap_truncated: "PCAP dosyası kesik.", disk_encryption_not_verified: "Bilinmeyen PCAP yalnız disk şifrelemesi doğrulandığında diske yazılabilir. Kit kayıtları bu koşuldan muaftır.", resource_pressure: "Bellek rezervi yetersiz; motor başlatılmadı.", engine_busy: "Motor başka bir analizle meşgul.", suricata_not_installed: "Suricata bu bilgisayarda kurulu değil.", recording_missing: "Kayıt bu bilgisayarda bulunamadı.", recording_hash_mismatch: "Kayıt hash'i sabitlenmiş değerle eşleşmiyor.", network: "Yerel servise ulaşılamadı.", generic: "Analiz tamamlanamadı." } as Record<string, string>,
      fallback: "Önceden kaydedilmiş analiz", fallbackNote: "Bu sonuç daha önce gerçek motorlarla üretildi ve hash ile sabitlendi. Yeni bir analiz değildir.",
    },
    normal: { title: "Saldırı ile normal trafiğin karşılaştırması", attack: "Saldırı senaryoları kaydı", baseline: "Normal temel kayıt", udp: "UDP/ICMP benign pencereler", note: "Sıfır sonuç gerçek analizden gelir; yapay olarak üretilmez." },
    live: { conditions: "Hazırlık koşulları", start: "Canlı lab'ı başlat", disabled: "Tüm koşullar sağlanmadan başlatma kapalıdır.", consent: "Ayrı açık izin gerekir: gerçek yakalama, ham PCAP yazımı ve lab trafiği.", physical: "Fiziksel ağ yakalaması reddedilir.", confirmTitle: "Canlı lab başlatma onayı", confirmText: "Yalnız Npcap loopback üzerindeki 127.77.0.0/24 lab ağında, şifreli diskte ham PCAP yazılacak tek bir yakalama başlatmak istiyorum.", confirm: "Onaylıyorum, başlat", cancel: "Vazgeç", started: "Canlı lab başlatıldı.", failed: "Canlı lab başlatılamadı",
      ok: "Sağlandı", notOk: "Sağlanmadı",
      condition: { bitlocker_protection_on: "BitLocker Protection On", disk_encryption_accepted: "Disk şifreleme kabulü", isolation_attestation: "İzolasyon attestasyonu", source_separation_attestation: "Kaynak ayrımı attestasyonu", memory: "RAM uygunluğu", npcap_lab_interface: "Npcap ve lab arayüzü", switch_engine_publish: "Motor yayın anahtarı", switch_soc_runs: "SOC lab_live anahtarı", engines_ready: "Suricata ve Zeek hazır" } as Record<string, string> },
    soc: { flow: ["PCAP / Lab kaynağı", "Suricata + Zeek", "Gözlem", "Tespit sinyali", "Olay kaydı", "Kanıt", "Analist işlemi"], incidents: "Olay kayıtlarını aç", detections: "Tespitleri aç", telemetry: "Gözlemleri aç", audit: "Audit günlüğü", profileNote: "Analist işlemleri kalıcıdır. Sunum için ayrı profil önerilir: launch.py --profile %LOCALAPPDATA%\\AgNobet\\DemoStudio" },
    presentation: { start: "Sunumu başlat", exit: "Sunumdan çık", next: "Sonraki", previous: "Önceki", fullscreen: "Tam ekran", step: "Adım", skipped: "Bu kurulumda kabul edilmedi; adım atlanır.", openScenario: "Senaryoyu aç", openEvidence: "Kanıtı görüntüle", openResult: "Analiz sonucuna geç", steps: stepsTr },
    health: { title: "Sunum öncesi kontrol", checks: { suricata: "Suricata 8.0.8", zeek: "Zeek 9.0.2 (WSL)", memory: "Bellek rezervi", recordings: "Kit kayıtları", recorded_results: "Kayıtlı sonuç bütünlüğü", soc: "SOC olay kayıtları", internet: "İnternet" } as Record<string, string>, notRequired: "Gerekmiyor", fallbackOn: "Motor hazır değilse kayıtlı sonuçlar gösterilir.", ok: "Hazır", notOk: "Hazır değil" },
    scenarios: scenariosTr,
  },
  en: {
    eyebrow: "Windows · Presentation Lab", title: "Demo Studio", lead: "A presentation space built on the real engines, real analysis and the SOC chain. No unverified scenario is shown as ready.",
    sections: { library: "Scenario Library", pcap: "PCAP Analysis Centre", normal: "Normal Traffic Comparison", live: "Isolated Live Lab", soc: "SOC Incident Review", presentation: "Presentation Flow", health: "Demo Health Check" },
    sectionNav: "Demo Studio sections",
    status: { ready: "Ready", limited: "Limited", blocked: "Blocked" },
    loading: "Loading…", unavailable: "Demo Studio data could not be loaded. The local service may not be responding.",
    fields: { category: "Threat category", source: "Data source", engine: "Engine", prerequisites: "Prerequisites", expected: "Expected detection", verified: "Actually verified result", mitre: "MITRE ATT&CK", falsePositive: "False-positive limits", reasons: "Status reasons", noMitre: "No evidenced technique" },
    categories: { reconnaissance: "Reconnaissance", command_and_control: "Command and control", credential_access: "Credential access", signature: "Signature", impact: "Impact (Shadow)", baseline: "Baseline behaviour", response: "Response" } as Record<string, string>,
    sources: { lab_simulation: "Synthetic lab recording", pcap_replay: "PCAP recording", soc: "SOC records", lab_live: "Isolated live lab" } as Record<string, string>,
    engines: { "zeek+behaviour": "Zeek + behaviour rule", suricata: "Suricata signature", live_ids_shadow: "Live IDS · Shadow", "suricata+zeek+behaviour": "Suricata + Zeek + behaviour", soc: "SOC", "dumpcap+suricata+zeek": "dumpcap + Suricata + Zeek" } as Record<string, string>,
    verified: { signals: "signals", incidents: "incidents", events: "observations", behavioural: "behavioural signals", canary: "signature canary", detectedAt: "first detection", tp: "TP", fp: "FP", tn: "TN", fn: "FN" },
    open: "Open scenario", analyse: "Run real analysis", openSoc: "View in SOC", select: "Select scenario",
    pages: { "/detections": "Detections", "/incidents": "Incidents", "/admin/audit": "Audit log", "/live": "Live network monitoring", "/telemetry": "Telemetry" } as Record<string, string>,
    pcap: {
      choose: "Choose PCAP/PCAPNG", hint: "From this computer or a USB stick. At most 64 MiB. The file is treated as data only.", analysing: "Real engines running…",
      catalog: "Kit recordings", sha: "SHA-256", size: "Size", packets: "Packets", license: "Licence", synthetic: "Synthetic", publicDataset: "Public dataset",
      available: "Verified on this computer", missing: "Not on this computer", notOffline: "Not for Suricata/Zeek (replay recording)",
      result: "Analysis result", analysedNow: "Analysed now", duplicate: "These bytes were analysed before; the existing run is shown",
      published: "Added to the SOC", notPublished: "Already in the SOC; not added again", comparison: "Comparison with the recorded result", match: "matches", mismatch: "differs",
      adminOnly: "Analysis requires the administrator role.", origin: "Origin", neverLive: "An offline analysis is never counted as live.",
      errors: { pcap_magic: "The file is not a PCAP/PCAPNG.", pcap_name: "Unsafe file name, or extension is not .pcap/.pcapng/.cap.", pcap_size: "File size out of range (at most 64 MiB).", pcap_header_invalid: "Invalid PCAP header.", pcap_record_invalid: "Inconsistent PCAP records.", pcap_truncated: "The PCAP file is truncated.", disk_encryption_not_verified: "An unknown PCAP is written to disk only when disk encryption is verified. Kit recordings are exempt.", resource_pressure: "Insufficient memory reserve; no engine was started.", engine_busy: "The engine is busy with another analysis.", suricata_not_installed: "Suricata is not installed on this computer.", recording_missing: "The recording was not found on this computer.", recording_hash_mismatch: "The recording does not match its pinned hash.", network: "The local service could not be reached.", generic: "The analysis could not be completed." } as Record<string, string>,
      fallback: "Previously recorded analysis", fallbackNote: "This result was produced earlier by the real engines and is hash-pinned. It is not a new analysis.",
    },
    normal: { title: "Attack versus normal traffic", attack: "Attack scenario recording", baseline: "Normal baseline recording", udp: "UDP/ICMP benign windows", note: "Zero results come from real analysis; they are never produced artificially." },
    live: { conditions: "Readiness conditions", start: "Start live lab", disabled: "Start stays disabled until every condition holds.", consent: "Separate explicit consent is required: real capture, raw PCAP writing and lab traffic.", physical: "Physical network capture is refused.", confirmTitle: "Confirm live lab start", confirmText: "I want to start one capture, on the 127.77.0.0/24 lab network over Npcap loopback only, writing raw PCAP to the encrypted disk.", confirm: "I confirm, start", cancel: "Cancel", started: "Live lab started.", failed: "Live lab could not start",
      ok: "Met", notOk: "Not met",
      condition: { bitlocker_protection_on: "BitLocker Protection On", disk_encryption_accepted: "Disk encryption accepted", isolation_attestation: "Isolation attestation", source_separation_attestation: "Source separation attestation", memory: "Memory available", npcap_lab_interface: "Npcap and lab interface", switch_engine_publish: "Engine publish switch", switch_soc_runs: "SOC lab_live switch", engines_ready: "Suricata and Zeek ready" } as Record<string, string> },
    soc: { flow: ["PCAP / Lab source", "Suricata + Zeek", "Observation", "Detection signal", "Incident", "Evidence", "Analyst action"], incidents: "Open incidents", detections: "Open detections", telemetry: "Open observations", audit: "Audit log", profileNote: "Analyst actions persist. A separate profile is recommended for the presentation: launch.py --profile %LOCALAPPDATA%\\AgNobet\\DemoStudio" },
    presentation: { start: "Start presentation", exit: "Exit presentation", next: "Next", previous: "Previous", fullscreen: "Full screen", step: "Step", skipped: "Not accepted on this installation; the step is skipped.", openScenario: "Open scenario", openEvidence: "View evidence", openResult: "Go to analysis result", steps: stepsEn },
    health: { title: "Pre-presentation check", checks: { suricata: "Suricata 8.0.8", zeek: "Zeek 9.0.2 (WSL)", memory: "Memory reserve", recordings: "Kit recordings", recorded_results: "Recorded result integrity", soc: "SOC incidents", internet: "Internet" } as Record<string, string>, notRequired: "Not required", fallbackOn: "If an engine is not ready, recorded results are shown.", ok: "Ready", notOk: "Not ready" },
    scenarios: scenariosEn,
  },
} as const;

export type DemoLabels = (typeof demoStudioLabels)["tr"] | (typeof demoStudioLabels)["en"];
