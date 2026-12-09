# AğNöbet — DDoS Shadow Mode Entegrasyonu ve Windows Release Candidate Raporu

7 Aralık 2026. Bu rapor, AğNöbet'in doğrulanmış göreli DDoS dedektörünün (`ddos_relative_window.py`, sabit eşik `t = 3,1596`) mevcut profesyonel Windows SOC backend'ine **SHADOW MODE** olarak entegrasyonunu, 5-veri setli offline replay kabulünü, yeni temiz çıkarım Windows **RELEASE CANDIDATE** (`windows-rc-20261207-ddos-shadow`) paketinin doğrulama sonuçlarını ve kullanıcının bilgisayarında başlatma/test kılavuzunu sunar.

Bu paket **`RELEASE CANDIDATE`** olarak sınıflandırılmıştır; gerçek canlı saldırı kabulü tamamlanmadığından **`PRODUCTION FINAL`** veya doğrulanmış canlı DDoS alarmı olarak adlandırılmamıştır. Yeni veri indirilmemiş, yeni model eğitilmemiş, 60 sn üzeri veya yeni izinsiz canlı Wi-Fi yakalaması başlatılmamış, frontend kaynak dosyalarına dokunulmamış ve önceki Windows ZIP'leri ile korunan modeller değiştirilmemiştir.

---

## 1. DDoS Shadow Mode Entegrasyonu Tamamlandı mı?

**EVET — PASS.** `DdosShadowDetector` ([ddos_relative_window.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/ddos_relative_window.py)) gölge modda backend çalışma zincirine entegre edildi:
- **Shadow mode güvenceleri:** `shadowMode: true`, `alertsGenerated: 0`, `incidentsGenerated: 0`, `modelValidationStatus: "research_shadow_only"`. Gerçek saldırı alarmı, otomatik incident, bildirim veya ağ müdahalesi **asla üretmez**.
- **Durumlar:** `INSUFFICIENT_BASELINE` (12 pencere ısınma altı), `NO_ATTACK_OBSERVED` (eşik altı sakin gözlem), `SHADOW_CANDIDATE_OBSERVED` (eşik üstü araştırma gölge adayı — canlı alarm yine `0`).
- **Kaynak ayrımı:** `live` yakalama kaynağı ile `research_shadow_only` model geçerlilik durumu ayrı alanlarda taşınır.

---

## 2. Gerçek Windows SOC Backend Dedektöre Bağlandı mı?

**EVET — PASS.**
- **Canlı Wi-Fi akışı ([capture.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/capture.py)):** `Capture(flow_features=True)` her kapanan 5 saniyelik hedef penceresini (`TargetWindowStream`) doğrudan `DdosShadowDetector(source="live")` örneğine iletir ve `GET /api/v1/windows/live` yanıtında `ddosShadow` alanı altında döner (`detections: 0` korunur).
- **Offline replay ([showcase.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/showcase.py)):** `POST /api/v1/windows/replay` (`dos` ve `ddos` kesitleri) `DdosShadowDetector(source="offline_replay")` çalıştırıp `ddosShadow` alanını döndürür.
- **Paketleme ([build.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/build.py)):** `ddos_relative_window.py` ve `soc_contract.py` gömülü Windows paketine eklendi.

---

## 3. Baseline ve Çekimserlik Doğru Çalışıyor mu?

**EVET — PASS.** (`43/43` Python testi **PASS**, [test_ddos_relative_window.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/test_ddos_relative_window.py) dahil):
- `MIN_WARMUP_WINDOWS = 12` (60 sn) tamamlanmadan tüm pencereler `abstentionReason: "INSUFFICIENT_BASELINE"` ve `score: null` üretir (paket içi 15 saniyelik `dos`/`ddos` 3-pencerelik kesitlerde de `INSUFFICIENT_BASELINE` dürüstçe gözlenmiştir).
- `MAX_BASELINE_HISTORY = 120`, `MAX_TARGETS = 32` ile bellek sınırlıdır; ısınma sonrası `frozen = True` veya saldırı kirlenme kapısı (`pps > max(10, 3 * p90)` reddi) aktiftir.
- Aynı `(target, start_utc)` penceresi tekrar işlendiğinde yinelenen olay üretilmez (`duplicateWindowsSkipped` sayacı artar).

---

## 4. Offline Replay Sonuçları Korundu mu?

**EVET — PASS.** Sabit `t = 3,1596` eşiğiyle `DdosShadowDetector(source="offline_replay")` üzerinden 5 veri setinin tamamı uçtan uca doğrulandı (`ddos-shadow-offline-replay-acceptance.json`):

| Offline Replay Vakası | Değerlendirilen Pencere | Eşik Üstü Gölge Adayı | Oran | Maks Skor | Atlanan Tekrar | Alarm / Incident | Kaynak |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| **`2018 HOIC`** | 692 | 648 | **`%93,64`** | `7,9320` | 1 | `0 / 0` | `offline_replay` |
| **`2018 LOIC-UDP`** | 409 | 409 | **`%100,00`** | `9,5279` | 1 | `0 / 0` | `offline_replay` |
| **`2017 Cuma DDoS`** | 69 | 64 | **`%92,75`** | `5,7293` | 1 | `0 / 0` | `offline_replay` |
| **`2017 Çarşamba DoS`** *(karşılaştırma)* | 72 | 4 | `%5,56` | `3,6624` | 1 | `0 / 0` | `offline_replay` |
| **`2018 Benign (.28)`** | 1.508 | 0 | **`%0,00`** | `2,2254` | 1 | `0 / 0` | `offline_replay` |

*(Tarihsel 15 dk gerçek Wi-Fi kanıtı korunmuştur: `46.688` paket, `218` tam vektör, `169` pencere, `0` alarm, `0` kapasite kaybı.)*

---

## 5. SOC Kanıtları Doğru Kaynak Etiketiyle Üretiliyor mu?

**EVET — PASS.** [soc_contract.py](file:///c:/Users/Erdem/Documents/AgNobet/deploy/professional-live/soc_contract.py) her araştırma çıktısında şu alanları üretir: `eventId`, `timestamp`, `detectionSource` (`live` / `offline_replay` / `research` / `demo`), `detectorName`, `modelVersion`, `attackType`, `score`, `threshold`, `calibrationStatus` (`benign_q99_calibrated`), `modelReliability` (`research_shadow_only`), `shadowMode` (`true`), `abstentionReason`, `baselineReadiness`, `trafficSummary`, `evidenceRef` (`windowSha256` + `inputSha256`), `dataQuality` (`natSourceCountUncertain: true`), `maskedEndpoints` (`["target-1"]`) ve `conflictStatus`.

---

## 6. PortScan ve Botnet Modelleri Korundu mu?

**EVET — PASS.**
- **PortScan (`cicids2017-portscan-research`):** SHA-256 `94e6a3c8...` ve `55/71` (`F1 0,8730`, `FPR %0`) bağımsız aynı-lab sonucu korundu; `offline_replay` çalışıyor.
- **CTU-13 Botnet modelleri:** Araştırma / `offline_replay` kapsamında korundu; `CTU-13 → 2018` farklı ağ genellemesinin başarısız olduğu (`AUC 0,4707`, `FPR %48,75`) gizlenmedi ve canlı alarma bağlanmadı.
- **UNSW-NB15 (`flow-bro`, `flow-csv`):** Sekiz korunan model dosyası bütünlük testinden (`ML-01`) geçti. Brute Force, Web ve DoS için doğrulanmış canlı model bulunmadığı açıkça korunmaktadır.

---

## 7. Windows Release Candidate ZIP Yolu ve SHA-256

Önceki paketler (`windows-showcase-20261207` ve `windows-candidate-20261207-v2`) değiştirilmeden yeni aday ayrı klasörde üretildi:

- **Sürüm etiketi:** `RELEASE CANDIDATE` (canlı DDoS alarmı kapalı — `SHADOW MODE`)
- **Windows ZIP yolu:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-rc-20261207-ddos-shadow\delivery\Agnobet-Professional-SOC-Showcase-v1-Windows.zip`
- **Boyut / Envanter:** `116.324.867` bayt (`3.788` dosya, açılmış `315.708.537` bayt)
- **SHA-256:** `12a139ce97767074fd4f64627d440e87c7f10a093b13d1906449111971d7730d`
- **Temiz çıkarım klasörü:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-rc-20261207-ddos-shadow\extracted`
- **QA kanıtları:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-rc-20261207-ddos-shadow\qa\windows-acceptance.json` ve `worker-recovery.json`

---

## 8. Temiz Çıkarım ve Kabul Testleri

| Test Paketi | Durum | Özet |
| --- | --- | --- |
| Python birim ve entegrasyon testleri (`pytest`) | **PASS** | **`43/43`** test geçti (`9,65 s`). |
| 5-veri setli DDoS Shadow offline replay kabulü | **PASS** | `HOIC %93,64`, `LOIC-UDP %100`, `2017 DDoS %92,75`, `DoS %5,56`, `Benign %0,00`, `0` alarm/incident. |
| Paketlenmiş model işçisi kurtarma (`test_worker_recovery.py`) | **PASS** | Zaman aşımı → sonlandırma → soğuk kurtarma (`1.203 ms`) → sıcak önbellek (`16 ms`). |
| Temiz çıkarım Windows SOC kabulü (`acceptance.cjs`, canlı yakalamasız) | **PASS** | **`29/29`** kontrol geçti (`SOC-01`–`SOC-08`, `SOC-mobile`, `TABLET-landscape`, `NET-01`, `NET-06`, `NET-07`, `NET-10`, `ML-01`–`ML-09`, `ML-reliability-WebGL`, `REPLAY-PortScan-Windows-Matrix`, `CICIDS-offline-boundary`, `THREAT-*`), `pageErrors: []`, `external: []`, sıfır artık süreç. |
| Yeni canlı Wi-Fi yakalama (bu RC QA içinde) | **BLOCKED** | Bölüm 8 kuralı gereği yeni kullanıcı izni olmadan yeni canlı yakalama başlatılmadı; önceki 15 dk (`0/169` alarm) ve 36 sn pasif kanıtlar korunmuştur. |

---

## 9. Frontend İçin Codex Görevi Gerekiyor mu?

**EVET (İsteğe bağlı görsel iyileştirme — mevcut UI hatasız çalışmaktadır).** Mevcut Next.js arayüzü sıfır hatayla (`pageErrors: []`, `29/29 PASS`) çalışmaya devam etmektedir. Yeni `ddosShadow` gölge mod kartını, ısınma ilerlemesini (`warmupWindows / 12`) ve `recentObservations` kanıtlarını ekranda göstermek için eksiksiz API sözleşmesi, örnek JSON yanıtı ve dosya yolları [FRONTEND_CODEX_HANDOFF.md](FRONTEND_CODEX_HANDOFF.md) (Bölüm 3) içine yazıldı.

---

## 10. Canlı Saldırı Alarmını Açmak İçin Hâlâ Hangi Kanıtlar Eksik?

1. **DDoS için istatistiksel olarak yeterli uzun benign Wi-Fi örneklemi:** %95 güvenle `FPR ≤ %1` üst sınırı için en az `n ≥ 300` bağımsız 5 sn pencere (~25–30+ dk) ve yoğun olağan trafik (büyük indirme / video akışı) altında yanlış alarm doğrulaması.
2. **Üçüncü bağımsız ağda DDoS doğrulaması:** `2017` ve `2018` dışında tamamen yeni bir ağ/yakalamada göreli eşiğin (`t = 3,1596`) doğrulanması.
3. **Botnet çok-ağlı genelleme:** Mevcut Botnet modellerinde çapraz-domain (`M2`/`M3`) **FAIL** sürdüğü için canlı Botnet alarmı kapalı kalmalıdır.

---

## 11. Kullanıcının Bilgisayarında Nasıl Başlatacağı ve Hangi Ekranları Test Edeceği

1. **Çıkarma:** `Agnobet-Professional-SOC-Showcase-v1-Windows.zip` dosyasını boş bir klasöre çıkarın (veya doğrudan doğrulanmış `windows-rc-20261207-ddos-shadow\extracted` klasörünü açın).
2. **Başlatma:** `Agnobet-Professional-SOC.cmd` dosyasını çalıştırın. Konsolda o oturuma özel rastgele üretilen `admin:` ve `analyst:` şifreleri ile `http://127.0.0.1:47631/login?next=%2Foverview` adresi görünecektir. Konsolu açık bırakın.
3. **Test edilecek ekranlar:**
   - **Genel Bakış (`/overview`):** Oturum, yerel SOC sayaçları ve TR/EN dil geçişini doğrulayın.
   - **Canlı Ağ İzleme (`/live`):** Yetkili `Wi-Fi` adaptörünü seçip onay kutusunu işaretleyerek pasif izlemeyi (en fazla 60 sn) deneyebilir; `GET /api/v1/windows/live` üzerinde `ddosShadow` (`shadowMode: true`, `alertsGenerated: 0`) durumunu gözlemleyebilirsiniz.
   - **Model Laboratuvarı (`/model-lab`):** `OFFLINE REPLAY` bölümünde **PortScan**, **DoS kayıt bağlamı** ve **DDoS kayıt bağlamı** düğmelerini çalıştırın; `RESEARCH · Önceki PortScan kampanya testi` (`55/71`) ve UNSW-NB15 etiketli kanıtları inceleyin.
   - **Yörünge (`/orbital`):** `İllüstratif küre` (`DEMO`) WebGL görünümünü doğrulayın.
   - **Güvenli Kapanış:** **Canlı Ağ İzleme → Windows adayını kapat** düğmesiyle (veya konsolda `Ctrl+C` ile) uygulamayı kapatın; arka planda `python.exe`, `node.exe` veya `dumpcap.exe` kalmadığını doğrulayın.
