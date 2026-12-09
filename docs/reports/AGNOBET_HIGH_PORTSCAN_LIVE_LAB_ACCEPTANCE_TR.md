# AğNöbet — High PortScan Canlı Laboratuvar Kabulü

**Tarih:** 2026-12-09 (13:49–13:50 UTC)
**Dayanak:** `AGNOBET_PORTSCAN_SAFETY_GATE_ACCEPTANCE_TR.md` içindeki sınırlar ve mevcut kod (değiştirilmedi).
**Onay:** Salt okunur ön kontrollerden sonra kullanıcı aktif oturumu açıkça onayladı ("Evet, başlat").

## Sonuç

**High PortScan, gerçek paketlerden PASS.**

- Tek yakalama oturumunda 1 kalibrasyon bağlantısı ve 1 High denemesi yapıldı. Deneme 100 kapalı portun hepsine ulaştı.
- Ölçülen tepe 1 sn'de 34 paketti (durdurma sınırı 95). Koruma durdurmadı; yeniden deneme yapılmadı.
- Dedektör tek pencerede 100 farklı port gördü. Sonuç:
  - 1 adet **high** sinyal,
  - 1 adet **high** `lab_live` uyarısı,
  - 1 adet **high** SOC olayı.
- Kanıt zinciri doğru: `virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident`.
- **Birleştirme düzeltmesi:**
  - Canlı sunucuda bağlı (`on_merge = refresh_live_alert`).
  - Davranışı gerçek uyarı kaydının kopyasında, ağ trafiği olmadan doğrulandı.
  - **Gerçek trafikle canlı birleşme de doğrulandı (PASS).** İlk oturumda yapılamadı: "en fazla bir deneme" sınırı vardı. Kullanıcının ayrıca onayladığı ikinci oturumda doğrulandı (bölüm 8).

## 1. Salt okunur ön kontroller (onaydan önce)

| Kontrol | Sonuç |
|---|---|
| RAM / commit | 5.348 / 4.197 MiB kullanılabilir. Lab kapısı 2.144 / 1.120 MiB. PASS |
| Loopback izolasyonu | `127.77.0.10` ve `127.77.0.20` → Loopback Pseudo-Interface 1, `127.0.0.0/8`, sonraki atlama yok, yönlendirme kapalı, fiziksel bağdaştırıcıda lab adresi 0. PASS |
| Npcap | Hizmet çalışıyor. dumpcap 5.0.0. `\Device\NPF_Loopback` listelendi; bağlantı türü NULL. PASS |
| Paket sayacı | `Capture.observe` her pakette `packets` sayacını artırıyor. `paced_connect_probe` korumayı zorunlu tutuyor. Sınırlar: 100 port, 60 sn, 20/sn, 8 soket, 95 paket / 1 sn pencere. PASS |
| Mevcut süreçler | Açık dumpcap/tshark yok. 127.77.*, 47631 ve 47632'de dinleyici yok. 22001–22100 aralığında dinleyici yok. AğNöbet test süreci yok. AFET360'ın 2 süreci vardı; dokunulmadı. |
| Wi-Fi | Açık, ağ profili Genel. Yakalanmadı, taranmadı. |
| Dedektör | `portscan_behavior` 1.0.0, `live_candidate`. 10 sn pencere, 5 sn bekleme payı. High eşiği 100 port (değişmedi). |

## 2. Aktif oturum

**Sürücü:** `docs/evidence/portscan-high-live/run_high_lab.py`
**Sonuçlar:** `docs/evidence/portscan-high-live/high-live-results.json` (lab dışı adres veya kimlik bilgisi yok; kontrol edildi)

| Adım | Ölçüm |
|---|---|
| Başlatmadan hemen önce bellek | 5.469 / 4.332 MiB. Kapı geçildi. |
| İzolasyon (başlatmadan hemen önce) | PASS |
| İzin | `virtual_lab_portscan`, 10 dk, yalnız lab bağdaştırıcısı |
| Yakalama başlatma | 200, durum `running` |
| dumpcap | 1 süreç. Loopback cihazında, fiziksel cihaz yok, lab BPF filtresi açık, NULL bağlantı türü. |
| Kalibrasyon | 1 bağlantı (`127.77.0.20:18080`), 10 paket. Sayaç 0,171 sn içinde arttı; `calibrated: true`. |
| High denemesi | `paced_connect_probe`, 22001–22100: |
| — denenen / denenmeyen | 100 / 0 |
| — süre | 6,39 sn. Pencere sınırından 0,3 sn sonra başladı; son deneme +6,19 sn'de. Tamamı aynı 10 sn pencerede. |
| — hız | 1 sn içinde en çok 17 deneme (sınır 20). En çok 4 eşzamanlı soket (sınır 8). |
| — ölçülen paket hızı | Tepe **34 paket / 1 sn**. Sınır 95; 1.528 koruma kontrolü yapıldı. |
| — durma nedeni | Yok (`stopped: null`) |
| — açık port | 0 |
| Yakalamayı durdurma | 200, durum `stopped`. Dedektör pencereleri durdurmayla kapandı; ek bağlantı gönderilmedi. |
| Toplam paket | 212. Ayrıştırılan 212; IP dışı, eksik başlık ve zaman sapması 0; kapasite olayı 0. |
| Hedefin kabul ettiği bağlantı | 1 (yalnız kalibrasyon) |

Gerçek denemenin süresi (6,39 sn), deterministik modeldeki ~5 sn'den uzun sürdü; Windows zamanlayıcısı ve bekleme maliyeti nedeniyle hız 20 değil, en çok 17 deneme/sn oldu. Deneme yine tek pencerenin içinde kaldı (pay 3,3 sn).

## 3. Sinyal, uyarı, olay, kanıt

| Öğe | Sonuç |
|---|---|
| Sinyal | 1 (`liveIds.signals`) |
| Uyarı (`lab_live`) | 1 adet. `portscan_behavior` / `vertical_tcp_probe`, **high**, güven 0,756, MITRE T1046. Pencere 13:49:50–13:50:00. `distinctProbedPorts` **100**, veri taşıyan port oranı 0. `dataQuality` ok, pencerede 199 paket. |
| Uyarı kapsamı | `captureScope: isolated_virtual_lab`, `physicalNetwork: false`, `network: npcap_loopback_127.77.0.0/24`. Adresler maskeli (`IPv4 peer · …`). |
| Fiziksel (`live`) uyarı | 0 |
| SOC olayı | 1 adet. `origin: lab_live`, **high** (hesaplanan da high), durum `new`, risk 65, kanıt gücü 76, `live_alert_escalation`, sinyal sayısı 1. |
| Kanıt zinciri | `virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident` |
| Gözlemler | Paket başlığı gözlemleri. Her birinde oturum kimliği, `virtual-lab-ring-buffer` sıra numarası ve kayıt SHA-256 değeri var. Kaynak portlar gerçek; hedef portlar 22001–22100 aralığında. |

## 4. Birleştirme düzeltmesi

| Kontrol | Sonuç |
|---|---|
| Canlı sunucu bağlantısı | `server.ids.on_merge` = `refresh_live_alert` (çalışan sunucudan okundu). PASS |
| Gerçek uyarı kaydının kopyasıyla çevrimdışı birleştirme | PASS. Kanıt: `verify_merge_offline.py` → `merge-offline-results.json`. Ayrıntı aşağıda. |
| Gerçek trafikle canlı birleşme | İlk oturumda yapılmadı (tek deneme sınırı). Ayrıca onaylanan ikinci oturumda **PASS** (bölüm 8). |

**Çevrimdışı birleştirme adımları:**

- Canlı oturumun profili kopyalandı. Asıl profil hiç yazılmadı (bayt bayt karşılaştırıldı).
- Gerçek uyarı kaydı aynı `dedupKey` ve aynı oturum maskeleriyle, 60 ve 120 sn sonraki pencereler olarak yeniden işlendi.
- **+60 sn (medium, 40 port):**
  - Karar `merged`, aynı uyarı, tekrar sayısı 2.
  - Uyarı high kaldı (daha zayıf pencere önemi düşürmedi).
  - Olayın `last_observed_at` değeri 13:51:00'a uzadı.
  - Zaman çizelgesine `merged: true` girdisi eklendi.
  - Yeni olay açılmadı; `incidentError` yok.
- **+120 sn (high, 100 port):** Tekrar sayısı 3; olay 13:53:00'a uzadı; zaman çizelgesi 4 girdi.
- **Yeniden başlatmadan sonra:** Uzatılmış olay ve 4 girdilik zaman çizelgesi diskten aynen geldi.

## 5. Güvenli kapanış

| Kontrol | Sonuç |
|---|---|
| dumpcap / tshark | 0 (oturum sonunda ve sonrasında) |
| Dinleyiciler (127.77.*, 47631, 47632) | 0; açık 127.77.* bağlantısı 0 |
| Sürücü süreçleri | 0 |
| Geçici profiller (scratchpad) | Silindi. İçlerinde kalıcı kimlik bilgisi dosyası yoktu. |
| AFET360 süreçleri | 2 (başlangıçtaki gibi; dokunulmadı) |
| Wi-Fi | Açık; hiç yakalanmadı, hiç taranmadı |

## 6. PASS / FAIL / NOT VERIFIED

| # | Madde | Durum |
|---|---|---|
| 1 | Salt okunur ön kontroller (RAM, izolasyon, Npcap, sayaç, süreçler) | PASS |
| 2 | Yalnız `127.77.0.10 → 127.77.0.20`, yalnız Npcap Loopback | PASS |
| 3 | Tek kalibrasyon bağlantısı, ölçüm doğrulandı | PASS (0,171 sn) |
| 4 | En fazla bir High denemesi; 100 port, ≤20/sn, ≤8 soket, ≤60 sn | PASS (100 port; en çok 17/sn; en çok 4 soket; 6,39 sn) |
| 5 | Ölçülen hız < 95 paket / 1 sn; koruma durdurmadı | PASS (tepe 34) |
| 6 | Gerçek paketlerden High sinyali | PASS (100 port) |
| 7 | High alarm (`lab_live`) | PASS |
| 8 | SOC olayı (high, `lab_live`) | PASS |
| 9 | Kanıt zinciri | PASS |
| 10 | Birleştirme düzeltmesi: canlı bağlantı + gerçek kayıt üzerinde çevrimdışı doğrulama | PASS |
| 11 | Birleştirme: gerçek trafikle canlı | PASS (ikinci oturum, bölüm 8) |
| 12 | Fiziksel Wi-Fi, flood/DDoS, başka projeler | Dokunulmadı |
| 13 | SOC arayüzü ekran görüntüsü | NOT VERIFIED (istenmedi; doğrulama API üzerinden yapıldı) |

## 7. Değişen ve eklenen dosyalar

**Ürün kodu değişmedi.**

| Dosya | Değişiklik |
|---|---|
| `docs/evidence/portscan-high-live/run_high_lab.py` | Yeni. Tek oturumluk sürücü. |
| `docs/evidence/portscan-high-live/high-live-results.json` | Yeni. Canlı oturum sonuçları. |
| `docs/evidence/portscan-high-live/verify_merge_offline.py` | Yeni. Çevrimdışı birleştirme kontrolü. |
| `docs/evidence/portscan-high-live/merge-offline-results.json` | Yeni. Birleştirme kontrolü sonuçları. |
| Bu rapor | Yeni |

| `docs/evidence/portscan-merge-live/run_merge_lab.py` | Yeni. İkinci oturumun sürücüsü (birleşme). |
| `docs/evidence/portscan-merge-live/merge-live-results.json` | Yeni. İkinci oturumun sonuçları (lab dışı adres yok; kontrol edildi). |
| `deploy/professional-live/test_portscan_readiness_contract.py` | Planlanan iki pencereli zamanlamayı sınayan 1 test eklendi. Eski testler değişmedi. |

Commit, push veya ZIP yapılmadı.

## 8. Ek: Canlı birleşme oturumu (ikinci onay)

**Tarih:** 2026-12-09 (13:55:11–13:55:49 UTC)
**Onay:** Kullanıcı planı ayrıca onayladı ("Evet, başlat").
**Plan:** Tek yakalama oturumunda 1 kalibrasyon bağlantısı ve iki ardışık pencerede iki deneme. Toplam 100 farklı port. Aynı oturum olduğu için iki pencerenin `dedupKey` değeri aynı.

**Başlatmadan hemen önce (salt okunur kontroller):**
- RAM 4.852 MiB, commit 3.615 MiB; kapı geçildi.
- İzolasyon PASS.
- Npcap çalışıyor.
- dumpcap, dinleyici ve lab süreci 0.
- AFET360'ın 2 süreci var; dokunulmadı.

| Adım | Ölçüm |
|---|---|
| Başlatma / dumpcap | 200, `running`. 1 dumpcap süreci: loopback cihazında, lab filtresi açık, fiziksel cihaz yok. |
| Kalibrasyon | Sayaç 0,187 sn içinde arttı |
| 1. deneme, pencere 13:55:30–40 | 30 kapalı port (22001–22030). 2,02 sn sürdü. 1 sn içinde en çok 16 deneme, en çok 4 eşzamanlı soket. Tepe 34 paket / 1 sn. Durma yok. |
| 2. deneme, pencere 13:55:40–50 | 100 kapalı port (22001–22100). 6,39 sn sürdü. 1 sn içinde en çok 17 deneme, en çok 4 eşzamanlı soket. Tepe 34 paket / 1 sn. Durma yok. |
| Toplam | 271 paket, hepsi ayrıştırıldı. Hata, kapasite olayı, eksik başlık ve zaman sapması 0. **2 sinyal.** |
| Hedefin kabul ettiği bağlantı | 1 (yalnız kalibrasyon) |

**Birleşme sonucu (gerçek paketlerden):**

| Kontrol | Sonuç |
|---|---|
| `lab_live` uyarısı | **1 adet**. Tekrar sayısı **2**, önem **high**. `firstSeen` 13:55:30 (1. pencere), `lastSeen` 13:55:50 (2. pencere). Son pencerede 100 port. `incidentError` yok. |
| Olay | **1 adet** `lab_live` olayı; yeni olay açılmadı. Önem **high** (hesaplanan da high). `first_observed_at` 13:55:30, `last_observed_at` **13:55:50** (birleşmeyle uzadı). `updated_at` 13:55:47,7. |
| Zaman çizelgesi | Üç girdi: `incident_created` (13:55:45) → `signal_observed` **medium** (pencere 13:55:30–40) → `signal_observed` **high**, `occurrences: 2`, `merged: true` (pencere 13:55:40–50) |
| Kanıt zinciri | `virtual_lab_capture → packet_header → lab_live_signal → lab_live_alert → incident` |
| Fiziksel (`live`) uyarı | 0 |

**Mevcut tasarım gereği olan noktalar (hata değil):**
- Olayın `version` değeri 1'de kaldı. Birleşme sürüm numarasını artırmıyor; analistin "beklenen sürüm" kontrolü bozulmasın diye böyle tasarlandı.
- `signal_count` 1 kaldı, çünkü bir uyarı tek bir sinyal kaydına karşılık geliyor. Bu sinyal birleşmeyle yerinde güncellendi.

**Güvenli kapanış:**
- dumpcap 0; 127.77.*, 47631 ve 47632'de dinleyici 0; açık lab bağlantısı 0; sürücü süreci 0.
- Geçici profil silindi.
- Wi-Fi'ye ve AFET360'a dokunulmadı.

**Sonuç:** Uyarı birleştiğinde olayın güncellenmemesi hatasının düzeltmesi, gerçek trafikte de doğru çalışıyor. **PASS.**
