# AğNöbet v1.0 — Ardışık pipeline güvenlik incelemesi

3 Aralık 2026 · Sentetik kapsamda kabul. Gerçek motor çalıştırması kaynak ve izolasyon kapısında.

## Girdi, dosya ve teslim sınırı

- Windows sabit yerel sürücü kabulü, UNC ve aygıt yolları, mapped network drive, `..`, drive-relative yol, alternate data stream ve yol bileşenlerindeki reparse point kontrolleri uygular. Normal dosya ve tek hardlink koşulu aranır. Kaynak `rb` açılır. Açık dosyanın ve yolun kimliği, boyutu ve değişiklik bilgisi çapraz doğrulanır. Windows’ta yol ve açık descriptor `ctime` semantiği farklı olabildiğinden descriptor içi `ctime` açılış ve kapanış arasında ayrıca karşılaştırılır.
- Girdi kopyası önce özel ve exclusive yazılır, SHA-256 ve PCAP validator sonucu eşleştirilir, kopya salt okunur işaretlenir. Motorların okuduğu kopyanın SHA’sı aşama öncesinde ve sonrasında kontrol edilir. Gerçek adaptör için salt okunur mount ve yazılabilir bağlantıların ayrı tutulması gerekir. Üst klasör bileşenlerini güvenilmeyen kullanıcılara yazdırmayan QA veya ürün kökü zorunlu adaptör sözleşmesidir. Linux için mount locality ve host path isolation kanıtı bekliyor.
- Motor sonucu, run ID, capture ID/domain, engine, çıktı dizini, başarılı exit 0, hata ve timeout alanları, sürüm biçimi ve süreyle doğrulanır. Manifest dosya allowlist’i, bayt, SHA ve kayıt sayısı içerir. Telemetri UTF-8 NDJSON, satır bitişi, JSON nesnesi, timestamp ve kayıt sayısı denetiminden geçer. Gerçek kullanıcı kaydı gibi parse edilemeyen normalizer reddi teslimi durdurur. Parser’ın tanımlı destek dışı kayıt atlamaları sürer.
- Her motorun ilk manifesti bellekte doğrulanır. Lease kapandıktan sonra dosya seti ve hash’ler yeniden doğrulanır. Bu adımı geçen kayıtlar normalize edilir ve tekrar karşılaştırılır. Birleşik `handoff.json`, güvenilen run dizininde atomik yayın sınırıdır. İlk motor kanıtı ikinci motor hatasında dosya olarak kalabilir. Ham dizin, bağımsız kabul veya yayın sinyali vermez.
- Yeni CLI, normal ayar, dotenv, engine runner ve DB/Redis istemci oluşturma yollarına girmeden ayrılır. `AGNOBET_`, `DOCKER_` ve `COMPOSE_` override’ları reddedilir. Sentetik adaptör Python çağıran tarafından verilir. Akış bir host shell komutu veya image adı almaz. Adaptör hata metni ve engine console verisi CLI’ye aktarılmaz. Sahte URL/parola ile beş hata dalı sınandı.

[Ardışık kod](../../apps/ingest/src/agnobet_ingest/sequential.py) · [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [Kabul matrisi](V1_SEQUENTIAL_ENGINE_ACCEPTANCE_MATRIX.md)

## Kaynak sınırlarının sahibi

| Katman | Kapsam ve kanıt |
| --- | --- |
| Ardışık koordinatör | Suricata ve Zeek sabit sıra. Her aşamanın önünde ve sonunda adapter idle teyidi. Monotonik süre ve bildirilmiş süre üst sınırı **120 sn/motor**. El yordamıyla geçirilen, zorla durdurulamayan bir adaptör çağrısı için bu ölçüm tek başına hard timeout sağlamaz. |
| Python dosya denetimleri | **16 MiB** PCAP, **8 MiB/dosya**, **16 MiB/motor** çıktı, **10.000 kayıt/motor**, **1 MiB NDJSON satırı**. Girdi/hash okumaları sınırlı. Yazma anında gerçek scratch ve toplam disk kotası adaptörden beklenir. |
| Güvenilen adaptör | **1** etkin motor, **64** süreç/PID, **512 MiB** bellek, **1** vCPU, **32 MiB** scratch, 120 sn hard timeout. Lease süreçler arası dışlayıcılığı ve iptalde süreç ağacını kapatmayı doğrulamakla yükümlü. Temizlik belirsizse karantina gerekir. Sentetik adapter başarılı ve başarısız dalları taklit eder. |
| Windows QA Job Object | **768 MiB** süreç ve job commit, **1** etkin süreç, **%6,25** makine CPU hard cap işletim sisteminden geri okundu. Host kabul eşikleri **2,5 GiB** başlangıç ve **1,5 GiB** çalışma rezervi. QA kanıt kotası örneklemeli ve **128 MiB**. |
| Docker Desktop ve WSL/Linux | Windows Job Object sadece atanan Windows sürecine kanıt verir. Linux container işlem ve disk sınırları daemon/cgroup ile ölçülmelidir. Mevcut Docker paralel runner’ın argümanları ardışık adaptörü etkinleştirmek için yeterli görülmedi. |

[Job ve guard sayacı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/result.json) · [QA yürütücüsü](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma-69eaa7d1ab994213a92b67ccd5d967f2/run.py)

## Açık riskler

- **P0** Gerçek platformda cgroup/daemon sınırları, scratch kotası, stdout sınırı, iptalde sahiplik temelli süreç ağacı temizliği ve yeniden başlatılamama kanıtı bekliyor. Gerçek adaptör yokken CLI fail-closed.
- **P1** Gerçek motorun ürettiği boş/minimal Zeek çıktıları, yan günlük allowlist’i, satır sayıları ve UTC biçimleri kabul edilmeli. Mevcut sürüm kısıtlı profil gerçek çıktı uyumu iddia etmiyor. Adapte edilmiş Linux çalıştırmada mount sahası ve yarış koşullarına karşı dosya erişimi ayrıca kanıtlanmalı.
- **P1** Yerel ham dosya muhafazası ve kapsamlı audit saklama kuralı gerçek adaptör etkinleştirilmeden tanımlanmalı. Manifest atomik görünürlük ve dosya flush sağlar. Dizin girişinin güç kesintisinde dayanıklılığı ve makine çökmesi sonrası kurtarma kabulü açık.
- **P2** Sınırlı boyuta rağmen parser, normalize olaylar ve dedup kümelerini bellekte toplar. İş yükü başına tepe bellek, normalize zamanı ve replay sonuçları gerçek veri profiliyle ölçülmeli.
