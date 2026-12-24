# DETECT-01A · Tespit kapsam matrisi

> Güncel özet: [LIVE-04A kapsam matrisi](DETECTION_COVERAGE_MATRIX_LIVE_04A.md).

**Hiçbir sınıf için ölçülmüş başarı oranı, etiketli fiziksel saldırı kabulü veya üretim onayı yok.** Matris [DETECT-01 planındaki](DETECT_01_TEST_PLAN.md) 13 sınıfı ve DoS alt türlerini kod ile mevcut kanıta göre sınıflandırır. 13 sınıf 13 bağımsız dedektör anlamına gelmez.

## Durum sözlüğü

| Değer | Anlamı |
|---|---|
| `REGRESSION_ONLY` | Sentetik veya kurgu etiketli girdide beklenen davranış testle sabit. Oran yok |
| `RECORDED_PARTIAL` | Etiketli gerçek kayıt incelendi, birim sayısı oran için yetersiz |
| `HISTORICAL_LAB` | 2026-12-14 izole loopback lab koşusu. Bu sürümde tekrarlanmadı, fiziksel ağ değil |
| `NOT_SUPPORTED` | Dedektör veya gerekli telemetri yok. Destekleniyor olarak raporlanmaz |
| `NOT_VERIFIED` | Fiziksel ağda etiketli doğrulama yok |

Fiziksel sütunun ortak gerçeği: LIVE-01R2 tek yetkili Wi-Fi uçta 30,1 sn ve 7.379 paket gözledi. Saldırı trafiği yoktu, etiket yoktu. Bu gözlem yalnız yerel uç görünürlüğünü ve veri hattını gösterir. Her satırda fiziksel doğrulama `NOT_VERIFIED`.

## Matris

| Sınıf | Mevcut dedektör (W Windows, A ana motor) | Gerekli veri ve özellik | Gerçek veri görünürlüğü (yerel uç) | Pozitif kanıt | Negatif kontrol | Çevrimdışı durum | Bilinen sınırlar |
|---|---|---|---|---|---|---|---|
| DoS · TCP SYN flood | W `single_source_flood` | Hedef, kaynak, ACK'siz SYN, SYN-ACK, iki yön | Yalnız kendine gelen yük | Sentetik 2 senaryo, eski lab SYN | Toplu aktarım, flash crowd (sentetik) | `REGRESSION_ONLY` | Ham SYN sayısı tekrarları içerir. NAT gönderenleri birleştirir |
| DoS · UDP flood | W `udp_icmp_flood` (`unanswered_udp_rate`) | Konuşma başlatanı, yanıt oranı, ≥30 sn geçmiş | Ters yön görünmeyebilir | PAR-009A sentetik, eski lab UDP | İstenmiş UDP indirme | `REGRESSION_ONLY` | Eksik istek yanıtları saydırır. Sağlık bilgisi yönü kanıtlamaz |
| DoS · ICMP flood | W `udp_icmp_flood` (`icmp_rate`) | ICMP hızı, protokol payı | Yerel hedef | Sentetik 2 senaryo, birim testi | Yok | `REGRESSION_ONLY` | V1 ICMP için de 30 sn konuşma ısınması istiyor |
| DoS · düşük hızlı uygulama | Yok | Hizmet sağlığı, uygulama günlüğü, eşzamanlı oturum | Şifreli HTTP içerik görünmez | CICIDS2017 DoS kesiti (2 pencere) | Yok | `NOT_SUPPORTED` | Kesitte tepe 162 paket. Hacim kuralı kapsamaz |
| DDoS | W `distributed_flood`, W `ddos_relative_window` gölge | Kaynak çeşitliliği, baskın pay, istenmeyen pay, port düzeyi istek geçmişi | Yerel hedef, NAT ve tünel kaynakları gizler | Sentetik 4 senaryo, eski lab 40 kaynak, CICIDS2017 DDoS kesiti | İstenmiş UDP, flash crowd | `REGRESSION_ONLY` · kayıtta sınıf doğrulanamadı | Kurban görünümünde en çok 4 kaynak. V1 sınıfı DoS diyor. [Ayrıntı](DOS_DDOS_VALIDATION_REPORT.md) |
| Port taraması | W `portscan_behavior`, A dikey/yatay | Port ve hedef çeşitliliği, yanıt payı | TCP yerel uç. UDP taraması yok | Kayıtlı 3/3 epizot, CICIDS2017 PortScan kesiti, eski lab | 7 negatif kayıt | `RECORDED_PARTIAL` | Yetkili envanter taraması ayrılmıyor. Tekrar alarmı epizottan ayrı |
| Kimlik doğrulama suistimali (brute force) | W `auth_abuse_rate`, A SSH burst | Bağlantı hızı, açık FTP 530, sunucu sonucu | SSH/RDP sonucu şifreli | Sentetik SSH ve FTP, eski lab 30 deneme | Yeniden bağlanan istemci (birim) | `REGRESSION_ONLY` | Hız göstergesi giriş hatası değildir |
| DNS tünelleme | W `dns_anomaly`, A çoklu gösterge | Ad, tip, uzunluk, entropi, cevap | Açık UDP/53. DoH/DoT görünmez | Sentetik, eski lab birleşik DNS | CDN adları (sentetik) | `REGRESSION_ONLY` | Genel DNS anomalisi tünel kabulü değildir |
| DGA | A `dga`, W genel `dns_anomaly` | Etiket dağılımı, NXDOMAIN | Şifreli DNS'te ad yok | Sentetik | Rastgele bulut adları yok | `REGRESSION_ONLY` | Aile ve dil ayrımı test edilmedi |
| Botnet | IOC eşleşmesi, beacon göstergesi | Akış, zaman, cihaz ve aile etiketi | Tek uçtan üyelik kurulamaz | CTU-13 araştırma modelleri | Benzer periyodik servis | `NOT_SUPPORTED` (araştırma modeli başarısız) | Ağlar arası testte 663 botnet akışından 13'ü yakalandı. [ML hazırlığı](ML_RESEARCH_READINESS.md) |
| C2 beaconing | W `beacon_periodicity`, A düzenlilik | Yön, zaman, boyut, IOC | Oturum boyunca tekrarlanan bağlantı | Eski lab 9 bağlantı, sentetik | 35.106 host-saatte 630 periyodik sinyal, 0 C2 eşleşmesi | `REGRESSION_ONLY` | Periyodiklik C2 doğrulaması değildir. 30 dk Wi-Fi defterinde 2 aday |
| Anormal veri aktarımı (sızdırma) | W `outbound_volume`, A asimetrik yükleme | Yön, bayt oranı, varlık rolü | Yerel yüklemeler | Sentetik, eski lab 24 MiB | İndirme (sentetik) | `REGRESSION_ONLY` | Yedekleme ve senkronizasyon ayrılmıyor. İçerik ve izin görünmez |
| ARP sahteciliği | Yok | ARP, IP/MAC bağı, VLAN, DHCP | Yakalama filtresi ARP'yi dışlıyor | Yok | Yok | `NOT_SUPPORTED` | Katman 2 sensörü ve onay gerekir |
| Şüpheli MITM | Birleşik kural yok | Güven zinciri, uç sertifika günlüğü | Başlıklar yetersiz | Yok | Yok | `NOT_SUPPORTED` | Kurumsal proxy ve sertifika yenileme ayrılmalı |
| Yanal hareket | A keşif→SSH korelasyonu, prototip | İç ağ akışı, kimlik, varlık rolü | Doğu-batı trafiği yerel uca uğramaz | Birim ve sentetik | Yetkili yönetim oturumu yok | `REGRESSION_ONLY` | İki bağımsız kayıtla varlık zinciri gerekir |
| Olağandışı davranış | A `robust_z`, W hedef-göreli gölge | Uzun dönem host geçmişi | Kısa oturum referans kurmaz | Sentetik benchmark | 30 dk Wi-Fi defterinde 4 DDoS gölge adayı (etiketsiz) | `REGRESSION_ONLY` | Gölge aday alarm sayılmaz. Soğuk başlangıç |

## Kanıt kaynakları

- Kod: `deploy/professional-live/live_ids.py` (`DETECTORS`, dedektör sınıfları), `apps/detector/config/detectors.toml`, `apps/correlator/config/correlation.toml`.
- Çevrimdışı: `research/detection/tests/` (PAR-008, PAR-009A, DETECT-01A), `deploy/professional-live/test_live_ids.py`, `test_distributed_flood.py`, `test_threat_detection_phase5a.py`, `test_threat_detection_phase5b.py`.
- Eski izole lab: `docs/evidence/attack-lab/ATTACK_LAB_RESULTS_2026-12-14.md` (127.77.0.0/24 loopback, 8/8 senaryo, tek koşu ve UDP'de üç deneme). Bu belge tarihsel sonuçtur. Yeni sürüm için kanıt sayılmadı.
- Tarama ve beacon sayıları `docs/evidence/realtime-ids/offline-evaluation.json` ve [motor denetimi](detection-research/DETECTION_ENGINE_AUDIT.md) kaynaklı.
- DoS/DDoS kayıt pencereleri: `docs/evidence/detect-01a/flood-benchmark.json`.

## Değişiklik

PAR-002 matrisinden farklar: DoS alt türlere ayrıldı. Düşük hızlı uygulama DoS'u açıkça `NOT_SUPPORTED`. DDoS satırına CICIDS2017 kurban görünümündeki kaynak sınırı eklendi. Botnet satırı mevcut araştırma modelinin başarısız ağlar arası sonucuna bağlandı.
