# AğNöbet — Faz 5A: BitLocker Sürerken Tehdit Algılama İyileştirmesi

**Tarih:** 11 Aralık 2026
**Dal:** `checkpoint/final-completion-phase1` (commit/push yok, ZIP yok)
**Kanıt klasörü:** `docs/evidence/threat-detection-phase5a/`

**Kapsam:** Yalnız çevrimdışı çalışma: mevcut küçük fikstürler, kayıtlı sonuçlar ve hafif deterministik testler.

**Yapılmayanlar:**
- Yakalama başlatılmadı, ham PCAP yazılmadı, fiziksel Wi-Fi izlenmedi.
- PortScan veya saldırı trafiği üretilmedi. Docker ve WSL başlatılmadı.
- İndirme, model eğitimi veya disk taraması yapılmadı.
- BitLocker, RAM eşikleri, AFET360 ve diğer süreçlere dokunulmadı.

**Kaynak durumu:** CPU %7, boş RAM 7,1 / 15,3 GB, C: boş 91,6 GB. Kaynak baskısı oluşmadı.

## 0. Kısa sonuç

1. **Offline SOC dedektörlerinde 4 gerçek kural hatası bulundu ve düzeltildi.** Bu dedektörler Zeek/Suricata kayıtlarından sinyal, olay ve kanıt zinciri üretiyor.
   - **"HTTP beaconing" periyodiklik ölçmüyordu.** Bir çiftte ≥10 HTTP isteği olması yetiyordu. Fikstürün kendi etiket tablosunda **negatif** olan düzensiz trafik (`10.30.0.56`, senaryo 410) "yüksek önemli beacon" olarak işaretleniyordu. Bu doğrulanmış bir yanlış pozitifti; artık sinyal üretmiyor.
   - **SSH kuralı:**
     - Sonucu gözlenemeyen 25 oturumu `failed_auth = 0` iken "tekrarlı başarısız kimlik doğrulama" (yüksek, T1110) diye sunuyordu.
     - 10 başarılı otomasyon oturumu da aynı alarmı üretirdi.
   - **Tüm Suricata uyarıları "beaconing" dedektörüne ve T1071.001'e yazılıyordu.** Bu yüzden herhangi bir imza eşleşmesi beacon korelasyon zincirlerini (`ssh_to_beacon`, `dga_to_beacon`, `recon_to_suspicious_comm`) tamamlayabiliyordu.
   - **Kalıcı durum hatası:** Artık türetilmeyen bir offline olayın analist notları, zaman çizelgesi ve kararı bir sonraki kayıtta **sessizce siliniyordu**.
2. **Canlı başlık-tabanlı IDS'de 3 sayım hatası düzeltildi:**
   - SSH/FTP bağlantı oranı SYN yeniden iletimlerini ayrı deneme sayıyordu.
   - Beacon dedektörü yeniden iletimler yüzünden gerçek periyodik trafiği kaçırıyordu.
   - FTP `530` yanıtları çok satırlı yanıtlarda ve TCP yeniden iletiminde çift sayılıyordu.
3. **DDoS:** Kayıtlı pencerelerden offline yeniden üretim önceki kabulle **birebir aynı**.
   - Mevcut kayıtlarda yanlış adayları hacimden ayıran güvenilir bir özellik yok. Kaynak çeşitliliği de ayırmıyor (2017 DDoS'ta medyan 2 görünür kaynak).
   - Eşik değiştirilmedi. Faz 5B için hipotez veri toplanmadan **önceden kayda alındı**.
4. **Botnet:** CTU-13 modellerinde ham port veya IP özelliği yok, yani ezber bu yoldan gelmiyor.
   - Genellemenin asıl engeli şu: aynı 16 özellik, benign trafiğin **hangi ağdan geldiğini AUC 0,993 ile ayırt ediyor**. Modeller saldırıyı değil, ağın "imzasını" öğreniyor.
   - Model `blocked` durumunda kalıyor.
5. **Canlı alarm kapıları değişmedi.** Canlı alarm üretebilen tek dedektör yine `portscan_behavior` (`live_candidate`, yalnız izole loopback lab'da doğrulandı). Diğerlerinin hepsi Shadow, araştırma veya `blocked` durumunda.
6. **Testler:**
   - 15 yeni hedefli test geçti.
   - `professional-live` regresyonu: **379 geçti, 13 atlandı.** Atlananların hepsi açık onay gerektiren gerçek Suricata/WSL Zeek motor testleri ve bilerek çalıştırılmadı.

## 1. Her dedektörün gerçek durumu

İki ayrı algılama yolu var. Karıştırılmamalı.

- **(A) Canlı başlık-tabanlı IDS** (`live_ids.py`): 128 bayt snaplen ile canlı veya replay paketlerinden sinyal üretir.
- **(B) Offline SOC dedektörleri** (`soc_engine._run_detectors`): Doğrulanmış offline Zeek/Suricata kayıtlarından sinyal üretir. Bu yol canlı trafikte çalışmaz.

| Sistem | Kod | Veri kaynağı | Kurallar / özellikler | Gerçek doğrulama | Yanlış pozitif kanıtı | Canlı alarm | Kapı |
|---|---|---|---|---|---|---|---|
| **PortScan (A)** | `live_ids.PortScan` | Canlı/replay TCP başlıkları | 10 sn'de ≥20 port veya ≥20 host; yanıtlanan pay ≤ %20; SYN/NULL/FIN/Xmas | Offline etiketli replay; izole loopback lab (yüksek hız + birleştirme) | 30 dk Wi-Fi: 0 sinyal (üst sınır 7,34/sa) | **Evet** (yalnız `portscan_behavior`) | `live_candidate`. Fiziksel ağda doğrulanmadı. |
| **PortScan (B)** | `soc_engine` §1 | Zeek `conn.log` | Çift başına ≥15 farklı port | Lab fikstürü (dikey) | — | Hayır (offline) | Offline. **Boşluk:** yatay tarama (senaryo 2) bu yolda kural olarak yok. |
| **DDoS** | `ddos_relative_window.py` | 5 sn hedef pencereleri | Göreli pps + tuple + p90 + protokol kayması; t = 3,1596 | CICIDS2017/2018 offline | 30 dk Wi-Fi: 4 aday / 2 epizod (8,0/sa) | Hayır | `shadow_ready` |
| **DoS / tek kaynak flood (A)** | `live_ids.SingleSourceFlood` | Canlı başlıklar | 10 sn'de ≥2000 paket **ve** ≥100 SYN | Offline replay | 30 dk Wi-Fi: 0 | Hayır | `shadow_ready`. **Boşluk:** SYN koşulu yüzünden UDP/ICMP selleri görünmez. |
| **Botnet (ML)** | `ctu13_train_evaluate.py` | 16 akış özelliği | LightGBM / LR | CTU-13 LOFO: Neris F1 0,81, Virut 0,84, Murlo 0,18 | CTU-13 → 2018 AUC 0,4707, FPR %48,75 | Hayır | `blocked` |
| **Beaconing (A)** | `live_ids.Beacon` | TCP bağlantı başlangıçları | ≥8 başlangıç, CV ≤ 0,1, 10–3600 sn | 2018 host kayıtları (benign periyodik) | 30 dk Wi-Fi: 1 anahtar / 2 pencere (≈61 sn HTTPS yoklaması) | Hayır | `shadow_ready` |
| **Beaconing (B)** | `soc_engine` §3 | Zeek `http.log` | **Faz 5A:** ≥8 istek, medyan ≥10 sn, düzenli pay ≥0,8, CV ≤0,15 | Lab fikstürü | Fikstür negatifi artık temiz | Hayır (offline) | Offline |
| **DNS (A)** | `live_ids.DnsAnomaly` | UDP/53 düz DNS (snaplen içi) | Kodlu uzun etiket patlaması; yüksek entropili NXDOMAIN patlaması | Yalnız sentetik | 30 dk Wi-Fi: 0 | Hayır | `shadow_ready` |
| **DNS tünel / DGA (B)** | `soc_engine` §4–5 | Zeek `dns.log` (`query`, `rcode_name`, `qtype`) | **Faz 5A:** tünel için üst alan başına ≥10 uzun ve %80 benzersiz sorgu; DGA için ≥10 farklı NXDOMAIN adı ve ortalama entropi ≥3,0 | Lab fikstürü | Okunabilir sonek NXDOMAIN ve çoklu CDN adları testte temiz | Hayır (offline) | Offline |
| **SSH/FTP (A)** | `live_ids.AuthAbuse` | TCP SYN; düz metin FTP `530` | **Faz 5A:** bağlantı = farklı istemci portu; `530` yeniden iletim/çok satır tekilleştirme | Yalnız sentetik | 30 dk Wi-Fi: 0 | Hayır | `shadow_ready` |
| **SSH (B)** | `soc_engine` §2 | Zeek `ssh.log` (`auth_success` çıkarımı) | **Faz 5A:** başarısızlık yalnız Zeek çıkarımıyla; aksi halde 300 sn'de ≥20 oturum için düşük önemli "patlama" | Lab fikstürü | Başarılı otomasyon testte temiz | Hayır (offline) | Offline |
| **Suricata ET Open** | `native_suricata.py`, `soc_engine` §7 | Offline PCAP + `eve.json` | Deneysel paket: 17.361 kural (0 hata, tepe 466 MiB); tam set 53.209 kural 512 MiB'ye sığmıyor | Fikstür: 13/13 kayıt, 1 uyarı (SID 9000001) | ET kuralları fikstürde 0 uyarı. **Gerçek saldırı yakalama kanıtı yok.** | Hayır | Offline PASS / canlı `blocked` |

**Veri kaynağı ve gözlenebilirlik notları:**
- **SSH şifrelidir.** Canlı yolda (A) parola başarısızlığı **hiçbir zaman** çıkarılmıyor (`loginOutcomeObservable: false`). Offline yolda (B) yalnız Zeek'in paket boyutlarından yaptığı `auth_success` çıkarımı kullanılıyor. Lab fikstüründe bu alan boş, bu yüzden yalnız düşük önemli patlama sinyali çıkıyor.
- **FTP:** Yalnız düz metin `530` yanıtı snaplen içinde görünürse sayılıyor. FTPS görünmüyor.
- **DNS:** DoT/DoH ve 128 bayta sığmayan adlar analiz edilmiyor. Bu durumda kalite `degraded` olarak işaretleniyor.

## 2. Düzeltilen hatalar

### 2.1 Offline SOC dedektörleri (`soc_engine.py`)

Bütün eşikler, monorepo referans dedektörlerinin (`apps/detector/.../config.py`) belgelenmiş varsayılanlarıdır. Hiçbiri lab fikstürüne göre seçilmedi.

| # | Hata | Etki | Düzeltme |
|---|---|---|---|
| S1 | HTTP "beacon" yalnız istek sayısına bakıyordu (≥10) | Bir sayfa yüklemesi veya düzensiz oturumlar "yüksek önemli C2 beacon" oluyordu. Fikstür negatifi `10.30.0.56` işaretleniyordu. | Referans aralık-düzenliliği testi (`_periodicity`). Önem `low`; açıklama periyodikliğin zararlı yazılım kanıtı olmadığını söylüyor. |
| S2 | SSH kuralı oturum sayısını "başarısız giriş" diye sunuyordu (high, 0,91, T1110) | `failed_auth = 0` iken kaba kuvvet iddiası; başarılı otomasyon (ansible, git) alarm üretirdi | `ssh_failed_authentication` yalnız Zeek çıkarımıyla, ≥10 başarısızlıkta (`medium`; başarı da varsa `high`). Sonuç gözlenemiyorsa 300 sn'de ≥20 oturum için `ssh_connection_burst` (`low`, 0,45, **ATT&CK iddiası yok**). Başarılı oturum patlaması sessiz. |
| S3 | Suricata uyarıları `beaconing` + T1071.001 olarak yazılıyordu | İmza eşleşmesi beacon korelasyonlarını tamamlıyordu; SID'den teknik uyduruluyordu | Ayrı `ids_signature` dedektörü; önem Suricata önem düzeyinden (1 → high, 2 → medium, 3 → low); teknik uydurulmuyor. Yeni korelasyon kuralı: `signature_with_behavior`. |
| S4 | DNS tünel: kaynak başına ≥10 adet ≥45 karakter sorgu, üst alan gruplaması yok | Farklı CDN'lerin uzun adları tek "tünel" sayılabiliyordu | Üst alan başına gruplama ve %80 benzersizlik |
| S5 | DGA: entropiye bakmadan ≥10 NXDOMAIN | Arama soneki genişletmesi (`printer.corp…`, `wpad…`) DGA sayılabiliyordu | ≥10 farklı NXDOMAIN adı ve en soldaki etiketin ortalama entropisi ≥3,0 (canlı kuralla aynı) |
| S6 | Dışa aktarım: kaynak başına ≥1 MB, hedef iç/dış ayrımı yok, `high` | İç ağ kopyaları ve simetrik trafik "yüksek önemli sızdırma" görünüyordu | İç → dış, ≥10 MiB ve yükleme/yanıt oranı ≥10; önem `medium`. RFC 5737 belge aralıkları dış sayılıyor. |
| S7 | Kalıcı durum: türetilmeyen olayın vaka verisi bir sonraki kayıtta siliniyordu | Kural düzeltmesi analist notlarını kaybettirirdi | Bu olayların verisi `soc-state.json` içinde aynen korunuyor ve olay yeniden türetilirse uygulanıyor |

**Kimlik sürekliliği:**
- Değişen tespitlerin sinyal kimlikleri korundu.
- Suricata sinyali eski `beaconing` ad alanında kalıyor (`SIGNAL_ID_NAMESPACE`).
- Dışa aktarım anahtarı ilk eş için eskisiyle aynı.

**Lab fikstürü önce/sonra** (`soc-fixture-before-after.json`; adresler yalnız RFC 1918/5737 lab adresleri):

| Ölçü | Önce | Sonra |
|---|---|---|
| Sinyal | 8 | **7** |
| Etiketli pozitif yakalanan (dikey tarama, SSH, DNS tünel, DGA, beacon, dışa aktarım, imza) | 7/7 | **7/7** |
| Etiketli negatif sinyal (`10.30.0.56` düzensiz, `.20` tarama/CDN, `.21` indirme) | **1** | **0** |
| Olay | 8 (5 high, 2 medium, 1 low) | **7** (1 high, 3 medium, 3 low) |

**Not:** Paketlenmiş SOC kabulündeki "861 olay → 8 sinyal → 8 olay" sayısı (SOC-03) tarihsel kanıttır ve değiştirilmedi. Yeni bir paket kabulünde bu sayı **7/7** olacaktır. Bu fark beklenen bir sonuçtur, gerileme değildir.

### 2.2 Canlı başlık-tabanlı IDS (`live_ids.py`)

| # | Hata | Düzeltme |
|---|---|---|
| L1 | SSH/FTP/Telnet/RDP bağlantı oranı her SYN'i ayrı deneme sayıyordu. Ulaşılamayan bir sunucuya 2 bağlantı ≈14 SYN → yanlış "bağlantı oranı" sinyali. | Deneme = farklı istemci kaynak portu. Yeniden iletimler sayılmıyor, ama `retransmissionsIgnored` olarak kanıta yazılıyor. |
| L2 | Beacon: yeniden iletilen SYN'ler ~1 sn'lik ek aralık yaratıyordu. CV yükselince gerçek periyodik trafik kaçırılıyordu (kaçırma hatası). | Aynı kaynak porttan gelen tekrar SYN yeni başlangıç sayılmıyor. |
| L3 | FTP `530`: çok satırlı yanıtın kapanış satırı ayrı segmentte gelince 2 sayılıyordu. TCP yeniden iletimi de çift sayılıyordu. | TCP sıra numarasıyla tekilleştirme (`l4_payload` artık sırayı da döndürüyor). RFC 959 çok satırlı yanıt tek red sayılıyor. |

**Bilinen sınır:** Sabit kaynak port kullanan bir saldırı aracı L1'de daha az sayılır. Bu, yanlış pozitif yerine kaçırma yönünde bir hatadır. Raporlandı ve kural Shadow'da.

## 3. Yeni doğrulanan kurallar

Bütün doğrulamalar küçük, hedefli ve offline. Gerçek dünya doğrulaması değil.

| Kural | Pozitif test | Negatif (yanlış pozitif kontrol) testi |
|---|---|---|
| `periodic_http_beacon` (B) | Fikstür `10.30.0.55`: ~60 sn, düzenli pay 1,0, CV 0,0217 | Fikstür `10.30.0.56` (düzensiz); 30 isteklik sayfa yükleme patlaması |
| `ssh_failed_authentication` (B) | 12 çıkarımsal başarısızlık → `medium`; bir başarı da varsa → `high` | 25 başarılı otomasyon oturumu → sessiz |
| `ssh_connection_burst` (B) | Fikstür `10.30.0.44`: 25 oturum, sonuç gözlenemez → `low`, ATT&CK yok | — |
| `dns_long_label_tunneling` (B) | Fikstür `10.30.0.77`: `tunnel-lab.test` altında 40 sorgu, benzersizlik 1,0 | 20 farklı üst alanda uzun CDN adları → sessiz |
| `dns_high_entropy_nxdomain` (B) | Fikstür `10.30.0.88`: 15 ad, entropi 3,62 | 12 okunabilir sonek NXDOMAIN'i (`wpad`, `printer`…) → sessiz |
| `high_volume_outbound_transfer` (B) | Fikstür `10.30.0.99`: 12 MiB, oran ≫10 → `medium` | İç → iç 20 MiB; simetrik 20/20 MiB; fikstür indirmesi `.21` → sessiz |
| `ids_signature` (B) | SID 9000001 → ayrı aşama; kimlik eski ad alanında sabit | Tarama + imza artık `recon_to_suspicious_comm` değil, `signature_with_behavior` |
| `connection_rate_only` (A) | 12 deneme + 12 yeniden iletim → 12 deneme | 2 deneme × 7 SYN → sessiz |
| `ftp_login_failures_visible` (A) | 6 farklı red → sinyal; tek segmentte çok satırlı 5 red → 5 | 3 çok satırlı red (6 segment) → sessiz; 3 red × 2 yeniden iletim → sessiz |
| `periodic_tcp_connection_starts` (A) | 10 başlangıç + her birine yeniden iletim → yine tespit | (mevcut test) düzensiz aralıklar → sessiz |

## 4. Yanlış pozitif sonuçları

| Dedektör | Kaynak | Sonuç |
|---|---|---|
| DDoS Shadow | 30 dk Wi-Fi (tek oturum, `mixed`) | 4 aday / 2 epizod; FPR %95 üst sınırı %8,8; 8,0 aday/sa. Bu fazda yeniden üretildi; **değişmedi**. |
| DDoS Shadow | 2018 benign `.28` offline | 0 / 1508 (en yüksek skor 2,2254) |
| Beacon (A) | 30 dk Wi-Fi | ≈61 sn aralıklı HTTPS arka plan yoklaması (CV 0,083) → 2 Shadow penceresi. Allow-list'siz güvenilir bir ayırt edici yok; Shadow'da kalıyor. |
| PortScan, flood, auth, DNS, outbound (A) | 30 dk Wi-Fi | 0 sinyal. 30 dakika ≤0,5/sa ölçütünü kanıtlamaya **yetmez** (en az 7,4 sa gerekir). |
| HTTP beacon (B) | Lab fikstürü | 1 doğrulanmış yanlış pozitif **giderildi** |
| Diğer (B) | Lab fikstürü + hedefli negatifler | 0 |
| Botnet ML | CTU-13 → 2018 | AUC 0,4707, FPR %48,75. Çok ağlı M1 eğitiminde bile FPR %3,8 (LGB) ve botnet F1 0,54. |

### 4.1 DDoS değerlendirmesi

- **Yeniden üretim:** `docs/evidence/ddos-false-positive/experiments.py` mevcut dedektör koduyla kayıtlı pencereler üzerinde yeniden çalıştırıldı. Çıktı kayıtlı `experiments.json` ile **bayt düzeyinde aynı** (SHA-256 `d815b722…`).

| Vaka | Pencere | Aday | Oran |
|---|---:|---:|---:|
| 2018 HOIC | 692 | 648 | %93,64 |
| 2018 LOIC-UDP | 409 | 409 | %100 |
| 2017 Cuma DDoS | 69 | 64 | %92,75 |
| 2017 Çarşamba DoS | 72 | 4 | %5,56 |
| 2018 Benign | 1.508 | 0 | %0 |
| Wi-Fi 30 dk | 348 | 4 | 8,0/sa |

- **Hacim baskın:** Saldırı adaylarının neredeyse tamamı eşiği yalnız hacim terimleriyle geçiyor: HOIC 647/648, LOIC 409/409, 2017 63/64. Yani tuple veya protokol terimine dayanan bir "doğrulama kapısı" tespiti ciddi biçimde düşürür.
- **Kaynak çeşitliliği ayırt edici değil:** 2017 DDoS'ta görünür kaynak sayısının medyanı 2 (NAT). LOIC-UDP'de akış başına paket ≈5.000, HOIC'te ≈5. Wi-Fi aday pencerelerinde bu alanlar kaydedilmemişti (v1 ledger).
- **Sonuç:** Mevcut verilerle bağımsız biçimde doğrulanabilecek yeni bir yöntem **yok**. Aynı kayda göre eşik seçmek aşırı uyum olurdu, bu yüzden yapılmadı.
- **Faz 5B ön kaydı:** `ddos-phase5b-preregistration.json` dört yapılandırmayı veri toplanmadan önce sabitliyor:
  - C0: mevcut;
  - C1: k = 2;
  - C2: 24 pencere ısınma + k = 2;
  - C3: uyarlanır baseline + k = 2.

  Dosya ayrıca kabul ölçütlerini ve bilerek test edilmeyecek seçenekleri (mutlak hız tabanı, k = 4, kaynak çeşitliliği kapısı) de kaydediyor.

### 4.2 Botnet ve beaconing genellemesi

- **Ezber kontrolü:** 16 özellik ham port veya IP içermiyor; yalnız `destination_port_class` var. Bu özellik CTU modelinde önem sıralamasında 12. (56/4.500 bölme). En önemli özellikler bayt ve hız özellikleri.
- **Asıl sorun alan kayması:** Kayıtlı `multinet_botnet_results.json` içindeki köken denetimi, **yalnız benign** CTU-13 ve 2017 akışlarını aynı özelliklerle **AUC 0,9934** ile ayırıyor. En çok sızan özellikler `forward_ip_bytes`, `ack_packets`, `packets_per_second` ve `duration_us`. Model botnet davranışından çok ağ, MTU ve uygulama karışımını öğreniyor. Bu, CTU-13 → 2018 AUC 0,4707 başarısızlığını açıklıyor.
- **Murlo:** C&C dışı HTTP botnet trafiğinin %89'u kaçırılıyor. Aile davranışı eğitim ailelerine benzemiyor.
- **Beaconing:** Ağdan bağımsız bir zamanlama kuralı olduğu için alan kaymasından etkilenmiyor. Asıl yanlış pozitif kaynağı **meşru periyodik servisler** (güncelleme, telemetri, yoklama). Allow-list kullanıcıya özel olur, bu yüzden genel bir eşikle çözülemez.
- **Karar:** Güvenilirlik kanıtı olmadığı için hiçbiri canlı alarma bağlanmadı. Bu fazda model eğitimi yapılmadı (kaynak koruma).

## 5. Canlı kullanıma uygunluk

| Dedektör | Canlı alarm | Gerekçe |
|---|---|---|
| `portscan_behavior` | **Uygun (aday)**. Değişmedi. | Offline etiketli kabul ve izole loopback lab. Fiziksel ağ doğrulaması yok. |
| `ddos_relative_window` | Hayır, Shadow | ≥4 oturum / 4 koşul / ≥7,4 sa benign, n_eff ≥300, FPR ≤%1, ≤0,5/sa ve izole saldırı lab'ı eksik |
| `single_source_flood` | Hayır, Shadow | Bağımsız kabul yok; UDP/ICMP kapsamı yok |
| `auth_abuse_rate` | Hayır, Shadow | Yalnız sentetik kanıt; bağımsız etiketli brute-force kaydı yok |
| `beacon_periodicity` | Hayır, Shadow | Gerçek Wi-Fi'de benign periyodik servis Shadow gözlemi |
| `dns_anomaly` | Hayır, Shadow | Yalnız sentetik |
| `outbound_volume` | Hayır, Shadow | Yalnız sentetik |
| `ctu13_botnet_model` | Hayır, `blocked` | Çapraz ağ başarısız; alan kayması |
| `cicids2017_portscan_model` | Hayır, `research_only` | Aynı lab |
| Suricata / Zeek canlı | Hayır, `blocked` | Disk şifrelemesi, kota, izolasyon ve RAM kapıları |
| Offline SOC (B) kuralları | Uygulanamaz | Yalnız offline Zeek/Suricata kayıtlarında çalışır; canlı kaynak üretmez |

`test_acceptance_matrix_is_unchanged` ve mevcut `test_only_the_narrow_portscan_rule_may_alert` bu tabloyu kodda sabitliyor.

## 6. SOC entegrasyonu

**Zincir:** Sinyal → Alarm → Olay → Kanıt → Analist İşlemi.

- **Offline yol (B):** Düzeltilen her kural şu alanları üretiyor:
  - `conditions` (eşik, gözlenen değer, sağlanıp sağlanmadığı), `metrics`, iki dilli açıklama, `evidence_ids`;
  - kaynak `origin` (`lab_simulation` / `pcap_replay`).

  Olaylar `_correlate_incidents` ile türetiliyor; kanıt zinciri `pcap → sensor → observation → signal → incident`. Mevcut test (`test_wsl_zeek`, `test_native_suricata`, `test_soc_engine_and_api`) ve yeni testler geçti.
- **Kaynak ayrımı korunuyor:**
  - `live_ids` sinyalleri `source` alanını taşıyor (`live`, `lab_live`, `offline_replay`, `lab_simulation`).
  - Alarm motoru yalnız `liveAlert: True` olan dedektörü alarma çeviriyor.
  - DDoS Shadow pencereleri `live_research_shadow`, `lab_research_shadow` veya `offline_research` olarak kalıyor.
  - Fiziksel `live` kaynaklı motor koşusu reddediliyor. `lab_live` yayını kapalı (`LAB_LIVE_PUBLISH_ENABLED`).
- **Korelasyon düzeltmesi:** İmza uyarısı artık davranışsal bir dedektör gibi sayılmıyor. Başka bir dedektörle birlikte görüldüğünde `signature_with_behavior` kuralını üretiyor.
- **Analist işlemi güvenliği:** Kural düzeltmesi nedeniyle türetilmeyen olayların vaka verisi silinmiyor (S7).
- **Arayüz:** Web istemcisi dedektör adını serbest metin olarak işliyor. `ids_signature` için TR/EN sözlük girdisi yok, ad ham kimlikle görünür (bölüm 8). Web kodu bu fazda değiştirilmedi.

## 7. Testler

| Kontrol | Sonuç |
|---|---|
| Yeni hedefli testler (`test_threat_detection_phase5a.py`) | **15/15 geçti** |
| `deploy/professional-live` regresyonu (proje `.venv`) | **379 geçti, 13 atlandı** (57,7 sn) |
| Atlananlar | Hepsi `real_engines_not_requested`: 11 gerçek Suricata, 2 WSL Zeek. Açık onay gerektiriyor; BitLocker sırasında bilerek çalıştırılmadı. |
| DDoS offline yeniden üretim | Kayıtlı sonuçla **bayt düzeyinde aynı** |
| Monorepo birim testleri, Vitest, tsc, ESLint | **ÇALIŞTIRILMADI**. Bu dosyalar değişmedi. |
| Paketlenmiş E2E / tarayıcı kabulü | **ÇALIŞTIRILMADI** (yeni ZIP yasak) |
| Gerçek motor (Suricata/Zeek) testleri | **ÇALIŞTIRILMADI** (onay ve kaynak koruma) |
| `graphify update .` | Grafik güncellendi |

**Değişen ve eklenen dosyalar (commit edilmedi):**

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/soc_engine.py` | S1–S7, katalog metinleri, `ids_signature`, `signature_with_behavior` |
| `deploy/professional-live/live_ids.py` | L1–L3; `l4_payload` 4. alan olarak TCP sıra numarası döndürüyor |
| `deploy/professional-live/test_threat_detection_phase5a.py` (yeni) | 15 hedefli test |
| `docs/evidence/threat-detection-phase5a/ddos-phase5b-preregistration.json` (yeni) | DDoS Faz 5B ön kaydı |
| `docs/evidence/threat-detection-phase5a/soc-fixture-before-after.json` (yeni) | Lab fikstürü önce/sonra |
| `graphify-out/*` | Otomatik grafik güncellemesi |

**Değişmeyenler:**
- `ddos_relative_window.py` ve eşik, modeller, kabul matrisi (`DETECTORS`).
- Alarm motoru, ZIP'ler, web istemcisi.
- Kayıtlı ölçüm ve kanıt dosyaları.

## 8. Faz 5B için kalan işler

1. **DDoS:** Ön kayıttaki C0–C3'ü yeni, izinli v2 ledger benign oturumlarında değerlendirmek (≥4 oturum, 4 koşul, ≥7,4 sa). İzole lab saldırısı veya üçüncü bağımsız offline veri seti gerekiyor. Eşik yalnız bu veriyle ve ayrı kararla ele alınabilir.
2. **UDP/ICMP flood kapsamı (A):** `SingleSourceFlood` SYN şartı yüzünden UDP/ICMP sellerini görmüyor. Yanıtsız UDP oranı veya ICMP hızı için Shadow kural tasarlanıp offline LOIC-UDP ve benign QUIC/RTP pencerelerinde test edilmeli. CTU-13 Rbot ICMP bulgusu da bunu gerektiriyor.
3. **Yatay tarama (B):** Offline SOC yolunda fikstür senaryo 2 (30 host:445) için kural yok. Canlı yolda (A) var.
4. **Botnet:** Alan kaymasına dayanıklı özellikler (ağa göre normalize edilmiş oranlar, akış içi zamanlama) ve en az bir CTU dışı benign + botnet kaynağıyla yeniden değerlendirme. Eğitim ağır olduğu için BitLocker bittikten sonra yapılmalı.
5. **Beacon:** Kullanıcı onaylı, hedef bazlı allow-list mekanizması (varsayılan boş), Shadow'da ölçüm ve boyut tutarlılığı (`bytes_cv`) desteği.
6. **SSH gerçek veri:** Zeek `auth_success` çıkarımı içeren bağımsız etiketli bir brute-force kaydı (offline, izinli kaynak).
7. **Suricata ET Open:** Kuralların gerçek bir saldırıyı yakaladığına dair offline kanıt (etiketli, izinli PCAP). Tam setin 512 MiB sınırına sığmaması açık konu.
8. **Arayüz:** `ids_signature` için TR/EN sözlük girdisi ve dedektör filtresi (`apps/web/src/lib/detections.ts`, `detect-*.ts`, `incident-*.ts`). Ardından Vitest ve tsc.
9. **Paket kabulü:** Yeni paketlenmiş kabulde SOC-03 sayısının 8 → 7 sinyal/olay olacağı not edilmeli.

## 9. Faz 4C'nin hâlâ bekleyen kabul koşulları

Faz 4C kodu hazır. Gerçek ham PCAP kabulü **BLOCKED**. Bu faz bunların hiçbirini değiştirmedi.

1. **Disk şifrelemesi (sizin işleminiz):**
   - `Protection On`;
   - `Fully Encrypted` veya `Used Space Only Encrypted`;
   - %100;
   - en az bir anahtar koruyucu;
   - spool dizini aynı birimde.

   Yönetici `manage-bde -status C:` çıktısı `disk_encryption.py accept` ile 24 saatlik PASS kaydı üretmeli. Son bilinen durum: **%81,1, Protection Off → BLOCKED**.
2. **Ayrı onaylı kod değişiklikleri:**
   - `lab_live` motor yayınının açılması (`LAB_LIVE_PUBLISH_ENABLED`).
   - Sunucu bağlantıları: admin + CSRF + audit ile `POST /ids/spool/consents`, `/start` ve `/stop`; tek `CapturePipeline` ve `tick`; `Capture.start(spool=…)`; Zeek tamamlama; açılışta `recover` ve kapanışta `finalize`.
3. **Aktif kabul anında ayrı ve açık onaylar:**
   - Npcap Loopback, ≤5 dk, snaplen 512.
   - Geçici ham PCAP: kota 256 MiB, parça 60 sn / 16 MiB, saklama 1 sa.
   - Lab bağlantıları: yalnız `127.77.0.10 → 127.77.0.20`; ≤100 port, ≤20/sn.
   - WSL Zeek `agnobet-zeek-9.0.2`, ≥5,5 GiB.
   - Bellek, disk kapıları ve temizlik doğrulaması.
4. **İsteğe bağlı:** Gerçek motor fikstür testleri yalnız ayrı onayla çalıştırılır:
   `python deploy\professional-live\run_real_engine_tests.py --engines suricata,zeek --approve "I approve real engine fixture tests"`
