# AğNöbet Windows SOC gösterimi ve bağımsız veri planı

7 Aralık 2026. Gösterim orijinal Next.js SOC kabuğunu, yerel yönetici ve analist oturumlarını, Genel Bakış, Canlı Ağ İzleme, Model Laboratuvarı, olay inceleme ve Yörünge ekranlarını kullanır. Başlatıcı yerel loopback üzerinde çalışır. Yeni model eğitilmedi. Bot ve DDoS için aynı CICIDS2017 kampanyaları yeniden eğitim veya model seçimi için kullanılmadı. [Önceki Bot ve DDoS kabul raporu](V1_BOT_DDOS_DETECTION_RECOVERY_TR.md) · [Önceki Windows doğrulaması](V1_CICIDS2017_WINDOWS_VALIDATION_TR.md)

## Gösterimde verinin kaynağı

| Kaynak | İşlev |
| --- | --- |
| **LIVE** | Onaylı Wi-Fi adaptöründe yerel pasif paket gözlemleri, bağlantı ve ortak özellik sayaçları. |
| **OFFLINE REPLAY** | MD5’i doğrulanmış CICIDS2017 kayıtlarından alınan sabit başlık kesitleri. Oturumdaki son işlem PCAP özeti ve kanıt kimliğiyle incelenebilir. |
| **RESEARCH** | Korunan PortScan LightGBM modeli ve önceki kampanya performansı. |
| **DEMO** | Model Laboratuvarı’nın sentetik girdileri ve Yörünge’nin illüstratif küresi. |

Üç PCAP kesiti yeniden sıralanmış kayıt zamanlarını, Ethernet/IPv4/TCP veya UDP başlıklarını ve orijinal tel uzunluğunu taşır. Paket veri yükü çıkarıldı. Hazırlama sırasında her tutulan başlığın ortak çözücü çıktısı kesilmeden önce ve sonra birebir karşılaştırıldı. Kesitlerin SHA-256 değerleri paket manifestinde yer alır. Uygulama yerel sabit seçenekleri kabul eder. Çevrimdışı işlem veya araştırma tahmini canlı olay sayacına eklenmez. [CICIDS2017 kaynağı ve atıf](https://www.unb.ca/cic/datasets/ids-2017.html)

## Bağımsız Bot ve DDoS veri planı

| Kaynak | PCAP ve eşleştirme | Kampanya, benign ve sınıflar | Boyut ve lisans |
| --- | --- | --- | --- |
| **IoT-23**, Bot için ilk tercih | Tam arşiv ham PCAP ile etiketli Zeek bağlantı kayıtlarını içerir. Yakalama kimliği, protokol, yönlü uçlar, zaman ve iki yönün sayaçlarıyla 5-tuple eşleşmesi kurulabilir. Zeek ile AğNöbet akış bitişleri ayrı doğrulanmalı. | 20 zararlı ve 3 benign ayrı yakalama. Botnet, C&C, tarama ve bazı DDoS etkinlikleri var. IoT cihazları Windows SOC trafiğinin tamamını temsil etmez. Benign cihaz ve kampanya grupları ayrı tutulmalı. | Zenodo kayıt API’sinde tam arşiv **21.510.801.277 bayt**. CC BY 4.0. Yayınlar açılmış veri için yaklaşık **50 GB** bildiriyor, bu değer kesin arşiv toplamı değildir. Arşiv ve açılmış kopyalar birlikte tutulursa 80 GB boş alan planlanmalı. |
| **CICDDoS2019**, DDoS için ikinci tercih | İki günün ham PCAP’leri ve CICFlowMeter CSV’leri var. Flow ID, uçlar, protokol, zaman, süre ve paket sayaçları bulunuyor. Tekil eşleşme ve zaman hizalaması küçük yetkili pilotta doğrulanmalı. | Ayrı toplama günleri, tekrarlanan DDoS türleri ve yayımlanan benign kullanıcı profili var. CSV’lerde benign etiket kapsamı dosya bazında denetlenmeli. Ayrı doğrulanmış benign oturumlar da gerekir. Bot sınıfı için uygun bir ana kaynak değil. | Yayımlanmış ölçümde 965 ham PCAP **179,44 GiB**; üçüncü taraf katalogda sıkıştırılmış koleksiyon **24,4 GB**. UNB indirmesi kayıt formuna yönleniyor. Arşivlerin kesin bayt toplamı oturumsuz yayımlanmamış, bu kalem **BLOCKED**. Tam çalışma için **en az 220 GiB** boş alan planı, indirme öncesi dosya envanteri gerekir. UNB yayın ve makale atfı istiyor. |

IoT-23, doğrulanabilen arşiv boyutu ve ayrı benign yakalamalarıyla ilk Bot pilotu için uygun. CICDDoS2019, bir sonraki DDoS günü-ayrımlı test için uygun. DoS ve DDoS ayrımı için ayrıca doğrulanmış tek kaynaklı DoS oturumları gerekir. Her iki kaynakta da önce kapsama giren akış oranı ölçülmeli. Daha sonra kampanya veya yakalama günü eğitim, validation ve test arasında bütünüyle ayrı tutulmalı. Hiçbir paket arşivi indirilmedi. [IoT-23 yayın ve haklar](https://zenodo.org/records/4743746) · [IoT-23 açılmış veri ölçümü](https://pmc.ncbi.nlm.nih.gov/articles/PMC12216364/) · [UNB CICDDoS2019](https://www.unb.ca/cic/datasets/ddos-2019.html) · [CICDDoS2019 ham PCAP ölçümü](https://www.mdpi.com/2076-3417/16/21/10907) · [COMIDDS arşiv kataloğu](https://fkie-cad.github.io/COMIDDS/content/datasets/cic_ddos/)

Bu bilgisayarın C: biriminde çalışma başında 122.169.511.936 bayt boştu. Önerilen tam CICDDoS2019 çalışma alanı bunun üzerindedir. İlk veri kabulünde saat, yakalama yönü, görünen NAT noktası ve kapanış farkları denetlenmeli. Tek ve ters yönlü 5-tuple, yayıncı satırı ve float32 vektör tekrarları bölümler arasında temizlenmeli. Hedef pencere modelinde NAT arkasındaki kaynak sayısı gözlemlenemiyorsa belirsizlik korunmalı. Canlı kabul için farklı ağdan etiketli saldırı ve benign kayıtları, üretim kapasitesinde vektör verimi ve yanlış alarm ölçümü eksik.

## Hocaya gösterim sırası

1. ZIP’i boş bir klasöre çıkarın ve **Agnobet-Professional-SOC.cmd** ile açın. Konsoldaki geçici yerel kullanıcı bilgileriyle giriş yapın.
2. **Genel Bakış** ekranında SOC sayaçlarını, ardından **Canlı Ağ İzleme** ekranında onay verdiğiniz adaptörün **LIVE** paket ve akış sayaçlarını gösterin.
3. **Model Laboratuvarı → OFFLINE REPLAY → PortScan** ile kayıt kesitini puanlayın. Son kanıtı açıp giriş ve model özetlerini, akış özetlerini ve skorları gösterin.
4. **RESEARCH · Önceki PortScan kampanya testi** bölümünde 55/71 tespit, 0,8730 F1 ve karışıklık matrisini gösterin. Canlı ölçüm sırasında bu skorlar yeniden hesaplanmaz.
5. **DoS kayıt bağlamı** ve **DDoS kayıt bağlamı** ile beş saniyelik hedef gözlemlerini üretin. **Yörünge** ekranında illüstratif **DEMO** küresini gösterin.
6. **Canlı Ağ İzleme → Windows adayını kapat** ile yerel uygulamayı kapatın. [Başlatma ve gösterim kılavuzu](../PROFESSOR_SOC_SHOWCASE_TR.md)

## Codex'ten Antigravity'ye devir ve doğrulama sonuçları

7 Aralık 2026 tarihinde Codex CLI kullanım limiti nedeniyle yarıda kalan Windows SOC gösterim çalışması mevcut durumdan devralınarak tamamlandı. Frontend kaynak kodunda hiçbir değişiklik yapılmadı (`FRONTEND_CHANGE_NOT_REQUIRED`); git commit/push yapılmadı; AFET360 süreçleri, PostgreSQL/Redis, Docker, sekiz korunan model dosyası, önceki üç Windows ZIP arşivi ve PortScan araştırma modeli korundu.

### Devralınan durum ve yarım kalan işler

- **Codex tarafından tamamlanmış bulunanlar:** `apps/web` bağımsız derlemesi (`.next-phase5c-c1c1d5201209`), `deploy/professional-live/build.py` ile paketleme (`stage`, `delivery/Agnobet-Professional-SOC-Showcase-v1-Windows.zip`, `extracted`), `feature-parity.json`, `protection.json`, `package.json` ve `replay-inputs/` dosyaları hazır durumdaydı. Çalışan artık AğNöbet Python/Node/Dumpcap süreci yoktu.
- **Devralındığında yarım/eksik olan işler:** Temiz çıkarım üzerinde `acceptance.cjs` kabul testi (`qa/` klasörü yoktu), gerçek Wi-Fi adaptörü üzerinde pasif yakalama testi, PortScan offline replay çıktısının (`995/997`) `day-7.jsonl` gerçek etiketleriyle çapraz doğrulaması, Next.js ve Python testlerinin yeniden doğrulanması ve bu nihai raporun gerçek sonuçlarla güncellenmesi eksikti.

### Kritik aşama durum özeti

| Aşama | Durum | Kanıt ve özet |
| --- | --- | --- |
| Python birim ve entegrasyon testleri (`deploy/professional-live`) | **PASS** | `PYTHONPATH="deploy/professional-live;deploy/professor-demo"` ile **35/35** test geçti (`6,62 s`). Not: `PYTHONPATH` olmadan çalıştırıldığında `ModuleNotFoundError` oluşuyordu; bu ortam yolu gereksinimidir, kod hatası değildir. |
| Next.js TypeScript ve standalone build | **PASS** | Frontend kaynaklarına dokunulmadan `pnpm.cmd exec tsc --noEmit` ve `NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1` + `pnpm.cmd build` (Next.js 16.4.6 Turbopack) hatasız tamamlandı (`6,4 s` derleme, `12,9 s` TypeScript, 17/17 sayfa). Not: PowerShell `ExecutionPolicy` nedeniyle `pnpm.ps1` yerine `pnpm.cmd` kullanıldı. |
| Windows paketleme ve SHA-256 doğrulama | **PASS** | `Agnobet-Professional-SOC-Showcase-v1-Windows.zip` (`116.317.743` bayt, `3.786` dosya, açılmış `315.682.979` bayt). SHA-256: `2111eebc8ea921cd5bd5200dab3d1ff23de743807735c8d555f4a26ea506ca9b`. `deploy/professional-live` içindeki 13 Python dosyası paketteki dosyalarla birebir eşleşti; sekiz korunan model dosyası, üç önceki ZIP ve PortScan araştırma modeli (`94e6a3c87bcec00709cd0c3d4c5935100f2b214a024aaaa6956876e59d4bcca1`) korundu. |
| Ayrı temiz klasöre çıkarım (`extracted-clean`) | **PASS** | `WINDOWS_LIVE_MANIFEST.json` içindeki **3.786/3.786** dosyanın SHA-256 özeti doğrulandı; `node.exe`, `python.exe`, `server.js`, `models/`, `showcase/` ve `Agnobet-Professional-SOC.cmd` eksiksiz bulundu. |
| Temiz çıkarım kabul testi (`acceptance.cjs`) | **PASS** | **36/36** kontrol geçti (`SOC-01`–`SOC-08`, `SOC-mobile`, `TABLET-landscape`, `NET-01`–`NET-10`, `ML-01`–`ML-09`, `ML-reliability-WebGL`, `CICIDS-offline-boundary`, `REPLAY-PortScan-Windows-Matrix`, `THREAT-labelled-evidence`, `THREAT-offline-fixture`). `pageErrors: []`, `external: []`. Başlatıcı, yeniden başlatma, oturum kalıcılığı ve sıfır artık süreç doğrulandı. |
| PortScan çevrimdışı gösterim (`offline_replay`) | **PASS** | Cuma 5 sn başlık kesiti (`2.028` paket, PCAP SHA-256 `6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84`) `cicids2017-portscan-research` (`agnobet-pcap-flow-v1`, kalibre eşik `0,316972`, `source: offline_replay`, `alerts: 0`) ile **997** tam akıştan **995** PortScan-benzeri skor üretti (medyan `0,999966`, aralık `0,002328`–`0,999966`). `timestamp-ordered/day-7.jsonl` (SHA-256 `c5aed22f10c777194751f0c11f5d561e5c4e350bbcad0519e38227a53ce32421`) ile tam `(start_us, end_us, values)` eşleştirmesinde **994/994** `PortScan` etiketli akış `portscanLike: true` aldı; 3 akışın hizalanmış etiket satırı yoktu (`1` PortScan-benzeri, `2` benign-benzeri). Bu kesit kalibrasyon aralığında (`1499450700`–`1499452800`) olduğundan doğrulanmış bağımsız saldırı tespit oranı olarak **sunulmaz**; bağımsız kampanya sonucu **55/71** (`F1 0,8730`, `Macro F1 0,9258`, `FPR %0,0`, matris `[[365, 0], [16, 55]]`) korundu. |
| DoS ve DDoS çevrimdışı bağlam replay | **PASS** | `source: offline_replay`, `alerts: 0`, `method: target_window_observation`. DoS: 3 beş saniyelik pencere (`16,2–16,4 pkt/s`, `39–54` akış, `1` görünen kaynak). DDoS: 3 beş saniyelik pencere (`665,2–686,0 pkt/s`, `657–963` akış, `1–2` görünen kaynak). |
| Gerçek Wi-Fi pasif yakalama testi | **PASS** | Onaylı `Wi-Fi` adaptörü (`Realtek 8852BE Wireless LAN WiFi 6 PCI-E NIC`, GUID `{…}`) üzerinde `128` bayt snaplen, `4,125 s` süre (≤ 60 s), `20` paket / `2.233` bayt (≤ 100.000 paket), `20` TCP, `1` aktif bağlantı, `0` tamamlanan / `4` çekimser özellik vektörü, `0` atılan akış, `0` atlanan kayıt, ortalama `0,034 ms` / en yüksek `0,131 ms` işlem süresi ölçüldü. `dumpcap.exe` RSS `11,0 MiB`, CPU `0,109 s`, güvenli kapanış sonrası süreç kapalı (`processClosed: true`). Diske PCAP yazılmadı (`profileFiles: [launch.lock, model-evidence.json]`). Gerçek tehdit algılanmadı: **`NO ATTACK OBSERVED`** (`detections: 0`). |
| SOC arayüzü (Desktop / Tablet / Mobil / WebGL) | **PASS** | `/overview`, `/live`, `/model-lab`, `/orbital`, `/detections`, `/incidents`, `/telemetry` ekranları `1366×768`, `1280×800` ve `375×812` görünümlerinde yatay taşma olmadan, sıfır sayfa hatası ve sıfır harici ağ isteğiyle açıldı; TR/EN dil geçişi ve WebGL illüstratif küre doğrulandı. |
| Canlı saldırı sınıflandırması ve çok sınıflı Bot/DDoS modeli | **BLOCKED** | Önceki raporda belirtildiği üzere bağımsız çoklu kampanya verisi ve üretim canlı kabul ölçümleri olmadan canlı sınıflandırma kasıtlı olarak kapalıdır. |
| Codex'e bırakılan frontend işleri | **NOT RUN** (`FRONTEND_CHANGE_NOT_REQUIRED`) | Frontend derlemesi ve 36 kabul kontrolü hatasız geçtiği için frontend kod değişikliği gerekmemektedir. |

### Paket ve QA kanıt yolları

- **Windows ZIP:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-showcase-20261207\delivery\Agnobet-Professional-SOC-Showcase-v1-Windows.zip`
- **ZIP SHA-256:** `2111eebc8ea921cd5bd5200dab3d1ff23de743807735c8d555f4a26ea506ca9b`
- **Temiz çıkarım klasörü:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-showcase-20261207\extracted-clean`
- **Kabul testi kanıtı ve ekran görüntüleri:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-showcase-20261207\qa\windows-acceptance.json` (ve `overview.png`, `live-network.png`, `showcase-replay.png`, `model-lab.png`, `model-lab-mobile.png`, `tablet-threat-lab.png`, `orbital.png`, `orbital-globe.png`)
