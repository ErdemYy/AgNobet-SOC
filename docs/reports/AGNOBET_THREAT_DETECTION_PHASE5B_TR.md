# AğNöbet — Faz 5B: Tespit Kapsamı, SOC Entegrasyonu ve Çevrimdışı Doğrulama

Tarih: 2026-12-11. Dal: `checkpoint/final-completion-phase1`.

Bu fazda ağ yakalaması, saldırı üretimi, Docker/WSL başlatma, model eğitimi ve büyük indirme yapılmadı. Ham PCAP yazılmadı. Kullanılan veriler yalnızca diskte zaten bulunan kayıtlardır: etiketli laboratuvar çalışmaları, CICIDS2017 replay kayıtları, CSE-CIC-IDS2018 hedef pencereleri ve CTU-13 hizalı akış satırları.

**Önemli sınır:** Yeni kuralların hiçbiri canlı alarm açmaz. Canlı alarm üreten tek dedektör hâlâ `portscan_behavior`.

## Özet

| Konu | Sonuç | Durum |
|---|---|---|
| Faz 4C ve 5A | Ayrı checkpoint commit'leri: `87a0dd0`, `d939250` | Tamam, push yok |
| `ids_signature` arayüzü | TR/EN ad, filtre, İmza/Davranış rozeti, SID bölümü, olayda SID | Tamam, 76 → 122 Vitest yeşil |
| UDP/ICMP flood | Yeni `udp_icmp_flood` Shadow dedektörü, SYN'den bağımsız | Shadow; yanıt oranı koşulu gerçek saldırı verisiyle sınanmadı |
| Yatay PortScan (offline SOC) | `horizontal_port_scan` kuralı, Zeek conn.log | Senaryo 2 bulundu, senaryo 15 ve yönetici trafiği temiz |
| DDoS C0–C3 | Yalnız mevcut kayıtlarla hesaplamalı karşılaştırma | Kabul değil; yeni veri gerekli |
| Botnet / Beaconing | Eğitimsiz alan kayması taraması | Botnet `blocked`, Beaconing Shadow |

---

## 1. Commit hash'leri ve korunan dosyalar

| Commit | Kapsam |
|---|---|
| `45e3007` | Başlangıç noktası (`docs(security): redact historical evidence identifiers`) |
| `87a0dd0` | `feat(capture): phase 4C readiness and blocker resolution (gated, not accepted)` — 24 dosya; 4C anlık görüntüsü 364 geçti / 13 atlandı |
| `d939250` | `fix(detection): phase 5A detector correctness fixes` |

- Kapsamlar karıştırılmadı. `soc_engine.py` içindeki 4C parçası (`add_run` yinelenen koşu düzeltmesi) yalnız 4C commit'ine alındı.
- Commit'lere PCAP, ZIP, WSL imajı, kullanıcı bilgisi veya geçici veri girmedi. Git geçmişi yeniden yazılmadı ve push yapılmadı.
- Gizlilik taraması temiz. Yalnız lab ve loopback adresleri ile `<current-user>` yer tutucusu bulundu. `test_disk_encryption.py` içindeki kurtarma parolası sentetiktir ve saklanmadığını doğrulamak için vardır.
- gitleaks kurulu değildi ve indirilmedi. Bunun yerine özel regex taraması yapıldı.
- **Faz 5B değişiklikleri commit edilmedi.** Görev yalnız 4C ve 5A için commit istiyordu; 5B çalışma ağacında duruyor.

**Korunan dosyalar (değişmedi):**

- `docs/evidence/threat-detection-phase5a/ddos-phase5b-preregistration.json`
  - SHA-256 `c6eec272462c54ff6d7e082c708d6eb6743b421b55a93cf83e4ab7f4b552c646`.
  - `git status` temiz.
- `docs/evidence/ddos-false-positive/experiments.json`
  - SHA-256 `d815b722…`.
  - 5A'da yeniden üretildi ve bayt bayt aynı çıktı.
- Eski kabul kanıtlarına dokunulmadı.

## 2. `ids_signature` arayüz entegrasyonu

**Arka uç** (`deploy/professional-live/soc_engine.py`):

- İmza sinyali artık şu ölçümleri taşır:
  - `signature` (kural metni);
  - `ruleset`;
  - `alert_action`;
  - `engine_records`;
  - mevcut `signature_id` ve `suricata_severity`.
- İmza sinyalinin MITRE notu artık açık: "Kural kimliğinden ATT&CK tekniği çıkarılmaz." Daha önce genel "davranışsal hipotez" notu yanlış biçimde imza için de kullanılıyordu.
- `ssh_connection_burst` için de ayrı bir not var: giriş sonucu gözlenemediği için kaba kuvvet kanıtlanmış sayılmaz.

**Web** (`apps/web/src`):

| Gereksinim | Uygulama |
|---|---|
| TR/EN görünen ad | "Suricata imza eşleşmesi" / "Suricata signature match"; hem `detect-*` hem `incident-*` sözlüklerinde |
| Açıklama | Ayrıntıda `signatureNote`: imza bir kural eşleşmesidir, davranış tespiti değildir, kural kimliğinden teknik çıkarılmaz |
| Dedektör filtresi | `DETECTOR_IDS` içine `ids_signature` eklendi. Tespit ve olay listesindeki filtreler bu listeden beslenir |
| Severity ve kaynak rozeti | Mevcut `SeverityChip` ve `OriginBadge` korundu. Yeni `KindBadge` ("İmza" / "Davranış") eklendi; araç ipucu farkı açıklar |
| Sinyal ayrıntısında imza | Yeni "İmza eşleşmesi" bölümü: Suricata SID, kural metni, Suricata önem düzeyi, kural seti, motor eylemi, motor kayıt sayısı |
| Olay ayrıntısında imza | Sinyal tablosunda her satırda tür rozeti ve `SID n`. Yeni ilişki kuralı adı: "İmza eşleşmesi + davranış" (`signature_with_behavior`) |
| Kanıt ilişkisi | İmza kanıtı mevcut kanıt bölümünden `eve.json:<satır>`, SHA-256 ve telemetri bağlantısıyla izlenir |
| Sahte MITRE yok | İmza sinyali `mitre=[]` taşır. Arayüz "Teknik öne sürülmedi" ve nedenini gösterir; test bunu doğrular |

- SID yalnız `^suricata_sid_(\d{1,10})$` biçimindeki kural adlarından okunur. Diğer kural adları için null döner.
- Monorepo API'sinde (`apps/api`) `DetectorId` / `DetectorName` Literal listelerine `ids_signature` eklendi. Böylece filtre bu değeri gönderdiğinde 422 dönmez.

## 3. UDP/ICMP flood Shadow sonuçları

**Neden yeni dedektör:** `SingleSourceFlood` yeni TCP SYN sayısı ister, bu yüzden UDP ve ICMP floodları yapı gereği görünmez. Yeni dedektör `UdpIcmpFlood` (`live_ids.py`) bunun yerine geçmez, ayrı çalışır.

**Matris kaydı:**

- `udp_icmp_flood`, sürüm 0.1.0.
- Kapı `shadow_ready`, `liveAlert: False`.
- MITRE `T1498.001` (Direct Network Flood). Bu gerçek ve eşleşen bir teknik; uydurma değildir.

**Kurallar.** Koşullar değerlendirmeden önce sabitlendi; hiçbir veri kümesine göre ayarlanmadı.

| Kural | Zorunlu koşullar (10 sn pencere, hedef başına) |
|---|---|
| `unanswered_udp_rate` | ≥ 5.000 UDP pkt/sn · hedefe giden trafikte UDP payı ≥ %80 · yanıt oranı (hedef→eş UDP / eş→hedef UDP) ≤ 0,02 |
| `icmp_rate` | ≥ 1.000 ICMP pkt/sn · ICMP payı ≥ %80 |
| Destekleyici | ≥ 20 farklı kaynak demeti (zorunlu değil) |

**Meşru trafik korumaları:**

- **Hedefin açtığı konuşmalar sayılmaz.** QUIC indirmeleri, istenen akışlar ve DNS yanıtları bu kapsamda. Konuşmayı kimin başlattığı, sınırlı bir tabloda (50.000 kayıt) izlenir.
- **Yanıt sayılmayanlar:** ICMP port-unreachable yanıtları yanıt sayılmaz. Sayılsaydı kapalı porta yapılan UDP floodunu gizlerdi.
- **Dışlanan hedefler:** multicast, broadcast ve unspecified.
- **Hız tabanı:** 5.000 pkt/sn, tek bir 4K unicast akışın (~2.200 pkt/sn tam çerçeve) üstünde seçildi.

**Çekimser kalma** (`abstentions` listesine nedeniyle yazılır):

- İlk 30 sn: konuşma başlatıcıları henüz bilinmez (`conversation_history_warmup`).
- Konuşma tablosu taştıysa (`conversation_table_full`).
- Pencere kalitesi bozuksa: kapasite aşımı, zaman geri gitmesi, eksik başlık oranı > %20.
- Adayın UDP başlıklarının > %20'si doğrulanamıyorsa.

**Sentetik fikstür testleri** (`test_threat_detection_phase5b.py`, 9 test, hepsi geçti):

| Durum | Beklenen | Sonuç |
|---|---|---|
| 10 kaynaktan yanıtsız UDP flood | `unanswered_udp_rate` | ✓ |
| Hedefin açtığı QUIC benzeri indirme, seyrek ACK | Sinyal yok | ✓ |
| 200 istemcili, yanıtlanan yoğun DNS yükü | Sinyal yok | ✓ |
| RTP benzeri 2.200 pkt/sn tek yönlü akış | Sinyal yok (taban altı) | ✓ |
| Multicast ve broadcast | Sinyal yok | ✓ |
| ICMP flood | `icmp_rate` | ✓ |
| Geçmiş yokken flood | Çekimser (`conversation_history_warmup`) | ✓ |
| Eksik UDP başlıkları | Çekimser | ✓ |
| Tek kaynaklı UDP flood | `single_source_flood` sessiz, `udp_icmp_flood` sinyal | ✓ |

Ayrıca, sırasız beslenen bir kayıt zaman geri gitmesi ürettiğinde dedektör doğru biçimde çekimser kaldı. Bu, test hatası olarak fark edildi.

**Mevcut etiketli kayıtlarda değerlendirme:**

- Kanıt dosyası: `docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json`.
- Betik: `deploy/professional-live/evaluate_udp_icmp_shadow.py`.

*CSE-CIC-IDS2018 hedef pencereleri* (`paket_c_windows.json`):

- 5 sn pencereler, **yalnız hedefe gelen yön**. Etiket sınırındaki "Embargo" pencereleri (53 adet) dışlandı.

| Etiket | Pencere | Tetiklenen |
|---|---|---|
| DDoS-LOIC-UDP (pozitif) | 409 | 409 |
| DDoS-HOIC (HTTP/TCP, kapsam dışı negatif) | 692 | 0 |
| Benign (3 bölüm) | 6.344 | 0 |

- Toplam: TP 409, FP 0, FN 0, TN 7.036.
- **Kesinlik 1,0, duyarlılık 1,0, FPR 0.**

**Bu sayılar ne ölçüyor, ne ölçmüyor:**

- **Ölçülen:** Yalnız hız ve protokol payı koşulları. Ayırma kolay bir durum: LOIC-UDP ~100.000 pkt/sn, en yüksek benign UDP 42 pkt/sn.
- **Ölçülemeyen:** Yanıt oranı, hedefin açtığı konuşmalar ve konuşma geçmişi. Bu pencereler ters yönü kaydetmedi. Yeni dedektörün asıl ayırt edici koşulu gerçek saldırı verisiyle sınanmadı.
- **Embargo örneği:** Bir Embargo penceresinde 97.492 UDP pkt/sn var ve tetiklerdi. Etiketi belirsiz olduğu için ne TP ne FP sayıldı.
- **ICMP:** Bu kayıtlarda etiketli ICMP flood yok. **ICMP duyarlılığı ölçülmedi.**

*CICIDS2017 replay PCAP'leri* (portscan, dos, ddos):

- Gerçek canlı IDS boru hattından iki yönlü geçirildi. Sinyal yok.
- Ancak üç kayıt da 30 sn'den kısa (1,3 / 14,8 / 14,6 sn). Dedektör konuşma geçmişi olmadan karar vermediği için bunlar **bilgi taşımaz**; FP kanıtı olarak sayılmamalı.

**Kapsam özeti:**

- UDP hacim koşulu: 1 saldırı ailesi (LOIC-UDP) ve 3 benign bölüm.
- Yanıt oranı koşulu: 0 gerçek kayıt.
- ICMP: 0 gerçek kayıt.

## 4. Yatay PortScan offline sonuçları

**Kural** `port_scan.horizontal_port_scan` (`soc_engine.py`, bölüm 1b):

- Dikey kural (`vertical_port_scan`) değişmedi; yatay kural ayrı bir davranış olarak eklendi.
- Kapsam: Zeek conn.log akışları, yalnız TCP.
- Gruplama: (kaynak, hedef port) başına, kayan 300 sn pencere.
- Koşullar değerlendirmeden önce sabitlendi:
  - ≥ 20 farklı hedef ana makine;
  - pencere ≤ 300 sn;
  - yanıtsız veya reddedilen oran ≥ 0,6. Yanıtsız/ret durumları: `REJ`, `S0`, `RSTO`, `RSTOS0`, `RSTR`, `SH`.
- Multicast, broadcast, unspecified ve IPv4 `.255` hedefleri ana makine sayılmaz. `.255` kuralı kaba bir yaklaşımdır: /23 gibi ağlarda `.255` ile biten geçerli bir ana makine kaçabilir.

**Sinyal kimliği, kanıt ve MITRE:**

- Sinyal kimliği kararlı: `signal:port_scan:hscan:<kaynak>:tcp/<port>`. Dikey kuralın kimlik uzayıyla çakışmaz.
- Varlık türü `ip_port`; `dst_ip` null, `dst_port` taranan port.
- Kanıt yalnız en iyi pencerenin akışlarıdır; her biri ayrı bir gözlem kimliğine bağlıdır.
- Hedef ana makine listesi sinyale ve başlığa yazılmaz; yalnız sayısı yazılır. Kaynak adres, dikey kuraldaki gibi gösterilir; bunlar lab adresleri.
- MITRE: T1046 (Network Service Discovery). Yatay tarama için gerçek ve uygun bir teknik.

**Etiketli lab fikstürü** (`data/e2e-test/runs/ed147e…`):

| Senaryo | Beklenen | Sonuç |
|---|---|---|
| 2: `10.30.0.66` → 30 ana makine, TCP/445, cevapsız SYN | Pozitif | ✓ 30 host, 30/30 `S0`, 30 kanıt |
| 15: `10.30.0.20` → 30 ana makine, TCP/443, tamamlanan TLS | Negatif | ✓ sinyal yok |
| Aynı aktörün dikey taraması | Ayrı kural olarak kalır | ✓ iki ayrı sinyal |

**Negatif ve sınır testleri:**

- 40 ana makinede SMB envanteri, hepsi yanıt veriyor: sinyal yok.
- %25'i kapalı izleme taraması: sinyal yok.
- 580 sn'ye yayılmış 30 host: herhangi bir 300 sn içinde ~15 host olduğu için sinyal yok.
- 10 hosta 60 deneme: tekrarlar bir kez sayılır, sinyal yok.
- 2 sn aralıklı 25 host `REJ`: sinyal var.
- Broadcast ve multicast hedefleri: sinyal yok.

**Bu sonuç fiziksel canlı PortScan kabulü değildir.** Yalnız kayıtlı çevrimdışı Zeek kanıtı üzerinde çalışır.

**Bilinen FP riski:** Yöneticinin kendi yaptığı yetkili ağ taraması (ör. nmap ile envanter) davranış olarak ayırt edilemez. Bu durum analist iş akışında "Zararsız – yetkili etkinlik" olarak kapatılmalıdır.

## 5. DDoS ön kayıt durumu

- Ön kayıt dosyası korundu: SHA-256 `c6eec272…`, değişmedi.
- Eşik (3,1596), puan formülü ve dedektör kodu değişmedi.
- Kanıt dosyası: `docs/evidence/threat-detection-phase5b/ddos-c0-c3-comparison.json`.
- Betik: `docs/evidence/threat-detection-phase5b/ddos_c0_c3.py`. Dosya mevcut kayıtları okur, yeni veri üretmez.

**Pencere duyarlılığı (saldırı) ve benign FPR:**

| Durum | C0 (mevcut) | C1 (k=2) | C2 (ısınma 24, k=2) | C3 (uyarlanır, k=2) |
|---|---|---|---|---|
| 2018 HOIC | %93,64 | %93,50 | %93,50 | %93,50 |
| 2018 LOIC-UDP | %100 | %99,76 | %99,76 | %99,76 |
| 2017 Cuma DDoS | %92,75 | %91,30 | test edilemez¹ | test edilemez¹ |
| 2017 Çarşamba DoS | %5,56 | %0 | test edilemez¹ | test edilemez¹ |
| 2018 Benign (1.508 pencere) | 0 | 0 | 0 | 0 |
| Wi-Fi 30 dk (kayıtlı bayraklar) | 2 epizot (4/sa) | 1 epizot (2/sa) | test edilemez² | test edilemez² |

¹ 2017'de yalnız 22 benign ısınma penceresi var; 24 gerekli.
² Wi-Fi oturumunun pencere başına özellikleri kaydedilmedi. Farklı ısınma veya uyarlanır taban yeniden oynatılamaz.

**Değerlendirme:**

- **Ön kayıtlı recall tabanı** (C0'a göre ≤ 2 puan kayıp) mevcut kayıtlarda hesaplanabilen tek kriter.
  - Ölçülebildiği her yerde C1–C3 tabanın içinde. En büyük kayıp: 2017 Cuma DDoS'ta C1 ile −1,45 puan.
  - C2 ve C3 için 2017 durumu test edilemez.
- **Çarşamba DoS kaybı:** C1, düşük hızlı DoS'un zaten zayıf olan 4 penceresini de kaybediyor. Bu dedektör düşük hızlı DoS için uygun değil; bu sınır zaten belgelenmişti.
- **Wi-Fi sonucu kabul değildir:** C1 Wi-Fi'de epizotları yarıya indiriyor (2/sa). Ancak bu, sorunu ortaya çıkaran verinin kendisi ve hedef ≤ 0,5/sa.
- **Başarı ilan edilmedi.** FPR üst %95 ≤ %1, saatte yanlış alarm üst %95 ≤ 0,5 ve ≥ 300 etkin pencere kriterleri yeni onaylı benign oturumlar olmadan hesaplanamaz.
- Wi-Fi ölçümü başlatılmadı ve canlı alarm açılmadı.

## 6. Botnet/Beaconing sınırlamaları

**Durum:** `ctu13_botnet_model` → `blocked`. `beacon_periodicity` ve offline `beaconing` → Shadow. Hiçbiri değişmedi.

**Eğitimsiz alan kayması taraması:**

- Kanıt dosyası: `docs/evidence/threat-detection-phase5b/botnet-domain-shift.json`.
- Mevcut hizalı CTU-13 satırları kullanıldı (Menti sc06: 4.616 botnet / 6.602 normal; NSIS sc12: 1.572 / 6.772). Model eğitilmedi.
- Her özellik için üç sıra-AUC hesaplandı:
  - iki senaryoda ayrı ayrı Botnet–Normal;
  - iki senaryonun benign akışları arası (alan AUC).

**Bulgular:**

- **Çoğu özellik senaryolar arasında yön değiştiriyor.** Aynı özellik bir ailede botneti normalden küçük, diğerinde büyük gösteriyor:

  | Özellik | sc06 AUC | sc12 AUC |
  |---|---|---|
  | `min_ip_packet_bytes` | 0,018 | 0,81 |
  | `ack_packets` | 0,03 | 0,68 |
  | `reverse_ip_bytes` | 0,04 | 0,41 |

  Bu özellikler aile davranışını öğrenir, genel botnet davranışını değil. Bu, 5A'da bulunan sc12 düşüşüyle (AUC 0,78) tutarlı.
- **Yalnız iki özellik aynı yönde ayırt ediyor:** `packets_per_second` (0,05 / 0,10) ve `ip_bytes_per_second` (0,04 / 0,14). Botnet akışları daha düşük hızda. CTU-13 içindeki benign alan farkı küçük (AUC ~0,52).
- **Uyarı 1:** Bu iki özellikte sıfır süreli 1.962 akış tanımsız. Bu akışlar dışlandı, değer uydurulmadı; dışlama yanlılık yaratabilir.
- **Uyarı 2:** Benign alan AUC'si CTU-13'ün kendi içinde ~0,5. 5A'daki CTU-13 ↔ CICIDS2017 benign alan AUC'si ise 0,9934. Asıl kayma veri kümeleri arasında.

**FP ve FN riskleri:**

- **FP:** Düşük hızlı meşru arka plan akışları (NTP, keepalive, telemetri) tek başına hız özellikleriyle botnet gibi görünür.
- **FN:** Yüksek hızlı veya tarayıcı trafiğine karışan botnetler, ve CTU-13'te olmayan aileler.
- **Beaconing FP:** Düzenli yazılım güncelleme ve izleme sorguları.
- **Beaconing FN:** Jitter > %20 kullanan C2, ve uzun aralıklı (saatlik) beaconlar. Bunlar 8 bağlantılık eşiği gözlem süresi içinde dolduramaz.

**Sonuç:** Yeniden eğitim için ön kayıtlı bir deney gerekir. Örneğin yalnız hız tabanlı ve aileye göre gruplanmış çapraz doğrulama, ayrı bir ev ağı benign kaydıyla birlikte. Yeni eğitim yapılmadı, büyük veri indirilmedi.

## 7. SOC olay/kanıt zinciri

- Kanıt dosyası: `docs/evidence/threat-detection-phase5b/soc-fixture-after-5b.json`.
- Laboratuvar ve imza çalışmaları birlikte işlendi:
  - **Sinyal:** 7 → 8 (yeni: `port_scan.horizontal_port_scan`).
  - **Olay:** 7 → 7. Yatay tarama yeni olay açmadı; aynı aktörün (`10.30.0.66`) mevcut olayına katıldı (2 sinyal, risk 52, medium).
  - **Önem dağılımı değişmedi:** 1 high, 3 medium, 3 low.
- **Bütünlük:**
  - Sarkan sinyal referansı 0.
  - Olay kimlikleri benzersiz.
  - Yatay sinyalin 30 kanıt kimliği benzersiz ve her biri kayıt satırına bağlı.
- **Kaynak ayrımı:**
  - İmza ve davranış sinyalleri arayüzde ayrı rozetle gösterilir.
  - `signature_with_behavior` ilişkisi yalnız aynı aktörde imza ve davranış birlikteyse kurulur.
  - Fikstürdeki imza farklı bir aktöre (`10.20.0.10`) ait olduğu için bu ilişki burada oluşmadı. Doğru davranış budur.
- **Shadow sinyalleri:** Canlı IDS Shadow sinyalleri (`udp_icmp_flood` dahil) `liveAlert: False` olduğu için canlı alarm listesine düşmez. `live-alerts` Vitest testi bunu korur.

## 8. Test sonuçları

| Paket | Sonuç |
|---|---|
| professional-live tam regresyon (`-x`) | **392 geçti, 13 atlandı.** Atlananların hepsi `real_engines_not_requested`: 11 Suricata, 2 WSL Zeek |
| Faz 5B hedefli (`test_threat_detection_phase5b.py`) | 13/13 |
| 5A + 5B + `test_live_ids` + `test_live_measurement` (son düzenlemeden sonra) | 71/71 |
| Vitest: detections, incidents, windows-live, i18n | 8 dosya, **122/122** (yeni: imza/davranış ayrımı, filtre seçeneği, SID ayrıntısı, MITRE yok, olay SID'i, TR/EN sözlükler) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint (değişen web dosyaları) | 0 bulgu |
| Ruff | Yeni Python dosyalarında güvenli düzeltmeler uygulandı; kalanlar testlerdeki `assert` (S101/PT018), depo genelindeki biçimle aynı. Değişen eski dosyalarda yeni bulgu türü yok; artış yalnız mevcut dosya stiliyle aynı uzun satırlar (E501) |
| `apps/api` detections/incidents testleri | **Çalıştırılmadı:** PostgreSQL gerektiriyor; Docker/WSL başlatmak yasak. Literal değişikliği içe aktarma ile doğrulandı |
| Production build | Çalıştırılmadı (BitLocker sürerken yasak) |
| Gerçek motor testleri | Varsayılan olarak atlandı; hiçbir test WSL, Docker, Suricata veya dumpcap başlatmadı |

**Diğer notlar:**

- `graphify update .` kod değişikliklerinden sonra çalıştırıldı.
- Kanıt betiğini bulmak için başlattığım `%LOCALAPPDATA%` dosya araması fazla disk taraması yapacağı için durduruldu. Betiğin yeri bilgi grafiğinden bulundu.

## 9. Gereken gerçek veriler

| Dedektör | Eksik veri | Neden |
|---|---|---|
| `udp_icmp_flood` | İki yönlü kaydedilmiş, etiketli UDP flood (yanıtsız ve kapalı porta, ICMP unreachable ile) | Yanıt oranı koşulu hiç sınanmadı |
| `udp_icmp_flood` | Etiketli ICMP flood (ör. CTU-13 sc10/sc11 Rbot ICMP; indirilmedi) | ICMP duyarlılığı ölçülmedi |
| `udp_icmp_flood` | Onaylı benign oturumlar: QUIC video, WebRTC/RTP görüşme, oyun, büyük güncelleme; her biri ≥ 30 sn geçmişle | Hedefin açtığı konuşma dışlamasının FP oranı |
| `horizontal_port_scan` | Gerçek ağdan, yönetici keşif trafiği içeren benign Zeek conn.log; yavaş tarama örnekleri | FP oranı yalnız sentetik negatiflerde ölçüldü |
| `ddos_relative_window` | Ön kayıtta tanımlı ≥ 4 oturum / ≥ 7,4 sa onaylı benign (web, dosya aktarımı, medya, boşta) ve v2 defteri (pencere başına özellikler) | FPR, saatte alarm ve etkin pencere kriterleri |
| `ddos_relative_window` | İzole lab saldırısı veya üçüncü bağımsız çevrimdışı veri kümesi | C2/C3'ün 2017'de test edilemeyişi; bağımsız recall |
| Botnet | Ev ağı benign kaydı ve CTU-13 dışı en az bir aile | Veri kümeleri arası kayma (AUC 0,99) |
| Beaconing | Uzun süreli (≥ 24 sa) benign kayıt | Güncelleme/izleme kaynaklı FP oranı |

## 10. Faz 4C canlı kabulüne dönüş koşulları

Faz 4C kabul edilmedi ve kapalı kaldı. Dönmek için koşulların hepsi gerekir. Ayrıntı: `AGNOBET_PHASE4C_BLOCKER_RESOLUTION_TR.md` bölüm 8.

1. **Disk şifrelemesi PASS:**
   - BitLocker dönüşümü bitmeli.
   - `manage-bde -status C:` çıktısında `Protection On` ve en az bir anahtar koruyucu görünmeli.
   - Bu çıktı `disk_encryption.py accept` ile kabul edilmeli; kabulün süresi 24 saattir.
   - Son bilinen durum: `Protection Off`, koruyucu yok, yani BLOCKED. Bu fazda BitLocker ayarlarına dokunulmadı.
2. **Ayrı onaylı kod değişiklikleri:**
   - `LAB_LIVE_PUBLISH_ENABLED` ve SOC yükleyicisinde yalnız `lab_live` kabulü.
   - Sunucu bağlantıları: admin + CSRF + audit ile spool izin/başlat/durdur uçları; tek `CapturePipeline`; Zeek tamamlama; açılışta `recover`, kapanışta `finalize`.
3. **Kabul anında ayrı ve açık onaylar:**
   - Npcap Loopback yakalaması (≤ 5 dk, snaplen 512).
   - Geçici şifreli ham PCAP (kota 256 MiB, saklama 1 sa).
   - Yalnız `127.77.0.10 → 127.77.0.20` lab bağlantıları.
   - `agnobet-zeek-9.0.2` WSL dağıtımı (Docker kapalı).
   - Bellek ve disk tabanları; analiz sonrası güvenli silme.
4. **Önerilen sıra:** Bu fazın Shadow kurallarının (`udp_icmp_flood`, yatay tarama) canlı kabul kapsamına alınması 4C'den sonra ve ayrı bir ön kayıtla yapılmalı. 4C loopback kabulü yalnız `portscan_behavior` ve motor zincirini doğrular.

---

## Değişen ve eklenen dosyalar (commit edilmedi)

**Arka uç:**

- `deploy/professional-live/live_ids.py`: `UdpIcmpFlood`, matris kaydı.
- `deploy/professional-live/soc_engine.py`:
  - yatay tarama kuralı;
  - imza ölçümleri;
  - özel MITRE notları;
  - katalog güncellemesi.
- `deploy/professional-live/live_measurement.py`, `test_live_measurement.py`, `evaluate_live_ids.py`: yeni dedektörün pencere süresi.
- `deploy/professional-live/test_threat_detection_phase5b.py` (yeni).
- `deploy/professional-live/evaluate_udp_icmp_shadow.py` (yeni).
- `apps/api/src/agnobet_api/detections.py`, `incidents.py`: Literal listesi.

**Web:**

- `apps/web/src/lib/detections.ts`, `detections.fixtures.ts`.
- `components/detections/{shared,detections-view,signal-detail}.tsx`, `detections-view.test.tsx`.
- `components/incidents/detail-sections.tsx`, `incident-detail-view.test.tsx`.
- `i18n/dictionaries/{detect,incident}-{tr,en}.ts`.

**Kanıt** (`docs/evidence/threat-detection-phase5b/`):

- `udp-icmp-shadow-eval.json`
- `ddos_c0_c3.py`, `ddos-c0-c3-comparison.json`
- `botnet_domain_shift.py`, `botnet-domain-shift.json`
- `soc-fixture-after-5b.json`
