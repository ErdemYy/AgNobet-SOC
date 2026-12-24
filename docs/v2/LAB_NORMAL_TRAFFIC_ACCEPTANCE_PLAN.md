# Laboratuvar Altyapısı Kabul Planı · Yalnız Normal Trafik ve Çevrimdışı Girdiler

22 Aralık 2026 · DETECT-02A.3 · K1–K5 ve Ü1–Ü2 sonrası güncellendi

**Faz 1 sonucu (22 Aralık):** **PASS**, [yeniden testle](LAB_PHASE1_RETEST_REPORT.md). İlk koşu KISMİ idi: [rapor](LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md).

**Amaç:** İstatistik koşusundan (DETECT-02B) önce lab altyapısının uçtan uca çalıştığını göstermek. Altyapı şunlardan oluşur:

- yalıtım,
- yakalama yaşam döngüsü,
- referans günlüğü,
- koşu arşivi,
- zaman damgaları,
- araştırma okuyucusu.

Bu plan **dedektör başarısını ölçmez**. Hiçbir oran üretmez ve ön kayıt örneklemine sayılmaz. Saldırı senaryosu çalıştırılmaz.

## Faz 0 · Çevrimdışı (izin gerekmez; Ü1–Ü2 sonrası 22 Aralık'ta yeniden koşuldu)

| # | Kontrol | Komut / girdi | Ölçüt | Sonuç |
|---|---|---|---|---|
| 0.1 | Attack Lab yaşam döngüsü, sahte yakalama ve sahte üreteçle | `deploy/professional-live`: `test_detect02a2_lab_runtime.py`, `test_attack_lab.py` | P10 senaryosu kuyruğu durdurur; referans sensörden önce mühürlenir; arşiv ezilmez; bütçe kapısı çalışır | ✓ |
| 0.2 | Paketleme listesi | `test_build_runtime_modules.py` | Yeni modüller pakette | ✓ |
| 0.2a | Süreç oturumu ve saat (Ü1, Ü2) | `test_detect02a3_session_clock.py` | Kayıtlarda `processSession`; `clock.domain` gerçek alan; `perf_counter`; yeniden başlatma yeni oturum, aynı zincir; eski çağıranlar değişmez | ✓ (0.1–0.2a: 45 geçti, 1 DNS testi hariç) |
| 0.3 | Çalışma zamanı çıktısı → araştırma okuyucusu | `research/validation/tests/test_detect02a_2.py` | Deploy yazıcısının referans ve arşiv kayıtları okuyucudan geçer; ön kayıt uyuşmazlığı reddedilir; düzenleme zinciri kırar; zincir başları çıktıda | ✓ |
| 0.4 | Meşru yük negatif kontrolleri | `research.validation.negative_controls` | Belirlenimci; flood adayı yok | ✓ (`outbound_volume` bulgusu sürüyor) |
| 0.5 | Ön kayıt kuralları | `test_detect02a_1.py`, `test_detect02a_2.py`, `test_detect02a_3.py` | Yuvarlanmamış karar, grup kuralı, bağımlılık; K1 grup, K2 ICC ve 6 grup, K3 senaryo bazında, K4 kapsam, K5 geçerlilik | ✓ (48 geçti) |
| 0.6 | Araştırma paketi tamamı | `research/detection`, `research/validation`, `scripts/test_v2_fixture_tools.py` | Hepsi geçer | ✓ (186 geçti) |
| 0.7 | Paket duman testi | DETECT-02A3 adayı, geçici profil, yalnız HTTP | Attack Lab boşta, arşiv bütçesi uygun; alarm sayfası damgası `perf_counter`; yakalama boşta; kayıt yazılmadı | Rapor: [DETECT_02A_3_IMPLEMENTATION_REPORT.md](DETECT_02A_3_IMPLEMENTATION_REPORT.md) |

## Faz 1 · Yalnız `normal` senaryosu ile lab duman testi (onay gerekir: O1-N, O2-N)

**Kapsam:**

- Attack Lab'ın mevcut `normal` senaryosu, 25 sn.
- İçerik: 20 web isteği, 10 DNS sorgusu ve küçük bir dosya; hepsi `127.77.0.0/24` loopback'te.
- Bu da lab trafiğidir ve yakalama başlatır. Bu yüzden ayrı, dar kapsamlı onay ister.
- Saldırı senaryosu yok. Fiziksel arayüz yok. Docker yok.

**Ön koşullar:**

- P1 yalıtım, uygulamanın kendi kapısıyla.
- P2 RAM ≥ 6 GiB (O4).
- P3 disk ≥ 10 GiB.
- Lab boyunca başka giriş yok (O7).
- Arayüz sekmesi aynı makinede ve görünür (O7-N).
- DETECT-02A3 adayı, ayrı Faz 1 profiliyle (`--profile …\DETECT-02A3\phase1-profile`; O2-N). Mevcut profil kullanılmaz.

**Adımlar:**

1. Adayı Faz 1 profiliyle başlat. `GET /api/v1/windows/live/attack-lab` cevabında `archive.ok = true` görünmeli.
2. **Oturum A:** tek `start()` çağrısıyla `["normal", "normal", "normal"]` (bir batch).
3. Uygulamayı yeniden başlat.
4. **Oturum B:** aynı biçimde bir batch.
5. Oturum B'nin ikinci koşusu sırasında arayüzdeki **Durdur** düğmesine bas. Kuyruktaki üçüncü koşu çalışmamalı.
6. Bitişte çevrimdışı oku: `reference_log.load`, `RunArchive.load`, `attack_lab_adapter.adapt_archive(..., preregistration=<taslak özeti>)`.
7. `archiveHead` ve `referenceHead` değerlerini bir kanıt dosyasına yazıp commit'le. Bu, zincir başlarının sunucu dışında sabitlenmesidir.

**Geçme ölçütleri (hepsi):**

| # | Ölçüt |
|---|---|
| 1.1 | Her koşuda yalıtım geçti; yakalama `attack_lab_done` ile durdu; `captureStopReason` boş. Durdurulan koşu `cancelled`. |
| 1.2 | Referans günlüğü: Oturum A'da 3 `completed`; Oturum B'de 1 `completed` ve 1 `cancelled`. Hiç başlamayan üçüncü koşu için kayıt yok; bu davranış 22 Aralık'ta sahte süreçle doğrulandı; zincir geçerli; 2 farklı `runGroup` ve **2 farklı `processSession`** (K1); her kayıtta `clock.domain = sensor-proc/…` ve `clock.source = perf_counter` (Ü1, Ü2); hiçbir kayıtta sensör alanı yok. |
| 1.3 | Arşiv: her koşu için ayrı dosya (sayı 1.2 ile aynı); zincir geçerli; her kaydın `reference.hash` değeri referans günlüğüyle birebir eşleşiyor; ham paket ya da adres yok. |
| 1.4 | Adaptör: 4 `completed` birim kabul, diğerleri gerekçeli ret; kabul edilen birimler 2 gruba (2 süreç oturumu) düşer; `process_session_mismatch` yok; `NOT_EVALUABLE` (beklenen: örneklem yok). Oran üretilmez. |
| 1.5 | `normal` koşularında alarm yok. Varsa sonuç ölçüt dışıdır: bir bulgu olarak raporlanır, düzeltme yapılmaz. |
| 1.6 | Alarm sayfası cevabında `timing.stage = alert_served`, saat alanı `sensor-proc/…`, `clockSource = perf_counter`; alan Oturum A ve B'de farklı. Alarm olmadığından uçtan uca gecikme ve görünme damgası (`data-visible-state`) ölçülmez. Bu beklenen sonuçtur. |
| 1.7 | Saat kontrolü: oturum başı ve sonundaki (UTC − monotonik) farkı ≤ 50 ms. Saat adımı yok. |
| 1.8 | Kaynak: süreç boyunca boş RAM ≥ 2 GiB + 96 MiB (uygulama kapısı); disk tüketimi < 10 MiB. |

**Durdurma ölçütleri:**

- yalıtım hatası,
- `owner_session_ended`,
- `lab_budget_exceeded`,
- `reference_log_unavailable`,
- arşiv yazım hatası,
- herhangi bir fiziksel arayüz etkinliği.

Durumda koşu durur ve hiçbir şey silinmez.

**Süre:** Yaklaşık 10 dakika (6 × ~45 sn ve yeniden başlatma).

## Faz 2 · İstatistik koşusu (DETECT-02B)

Faz 0 ve Faz 1 geçerse, kabul kartındaki O1, O2, O3-M, O4 ve O7 ile yapılır. Faz 1 koşuları Faz 2 örneklemine **sayılmaz**. K1-(b) ve Ü1–Ü2 uygulandı; Faz 0 yeniden koşuldu, Faz 1 yeni adayla yapılacak.
