# AğNöbet 2.0 — Ana Yol Haritası

## INTEG-01 · 21 Aralık 2026

[Foundation ve Detection entegrasyonu](INTEG_01_REPORT.md) yerel `integration/v2` dalında tamamlandı. V2-01C arayüzü Windows çalışma zamanı ile paketlendi. Görsel kabul *(görsel yerel arşivde)*, tam API doğrulaması, gerçek ağ, ML ve üretim kapıları açık. Öncelikler [devir raporunda](NEXT_PHASE_HANDOFF.md).

## AI araştırma hattı · 22 Aralık 2026

| Aşama | Durum | Sonuç |
|---|---|---|
| AI-01A eğitim | Tamamlandı | [Rapor](AI_01A_TRAINING_REPORT.md); yalnız geliştirme |
| AI-01B dış veri | Tamamlandı | [Rapor](AI_01B_EXTERNAL_VALIDATION_REPORT.md); genelleme gösterilemedi |
| AI-02A özellik, hız, tarama | Tamamlandı | [Rapor](AI_02A_RESEARCH_REPORT.md); basit kural ağaç modelleriyle aynı düzeyde |
| V1 kapasite düzeltmesi (DETECT-03A) | Tamamlandı, gerçek ağda doğrulanmadı | [Rapor](DETECT_03A_REPORT.md) · [İnceleme](V1_DETECTION_RELIABILITY_REVIEW.md) |
| DETECT-03A normal trafik kabulü | PASS, yalnız izole loopback | [Rapor](DETECT_03A_ACCEPTANCE_REPORT.md) · [Arayüz planı](DETECT_03A_UI_INTEGRATION_PLAN.md) |
| Dedektör ve sensör sağlığı arayüzü (UI-02A) | Tamamlandı, loopback kabulü PASS; nihai görsel kabul bekliyor | [Rapor](UI_02A_REPORT.md) · [Kabul](UI_02A_ACCEPTANCE_REPORT.md) |
| Arayüz iyileştirme (UI-02B) | UI-02B.1 kabul edildi; UI-02B.2 uygulandı, 2.0.0-rc.1 loopback kabulünü ve entegrasyon testlerini geçti; 2.0.0-rc.2 dört düzeltmeyle hazır ([rapor](RC2_RELEASE_REPORT.md)); rc.2 loopback kabulünü [geçti](RC2_ACCEPTANCE_REPORT.md), görsel kabul verildi | [Entegrasyon](RC1_INTEGRATION_REPORT.md) · [RC2](RC2_BACKLOG.md) · [Kabul](RC1_ACCEPTANCE_REPORT.md) · [Rapor](UI_02B2_REPORT.md) · [Sürüm](VERSION_2_RC1_REPORT.md) |
| Fiziksel gözlem (LIVE-03) | Tek oturum tamamlandı; sensör kısmi, saldırı tespiti sınanmadı | [Rapor](LIVE_03_REPORT.md) |
| Güvenilirlik (LIVE-04A) | B9–B13 rc.3 ile paketlendi, loopback kabulü geçti; B13 fiziksel ağda doğrulanmadı, B14 çözülmedi | [Rapor](LIVE_04A_REPORT.md) · [Kapsam](DETECTION_COVERAGE_MATRIX_LIVE_04A.md) |
| AI-02B eğitim | Tamamlandı; iki model de elendi | [Rapor](AI_02B_TRAINING_REPORT.md) |
| AI-02C bağımsız doğrulama | Protokol hazır, veri yok | [Rapor](AI_02C_VALIDATION_REPORT.md) |
| Gölge çalışma (AI-03) | Yol pakette, kapalı gelir; onaylı model yok, gerçek ağda denenmedi | [Rapor](AI_03_SHADOW_REPORT.md) |
| 2.0.0-rc.3 | Paketlendi, duman testi ve loopback kabulü geçti; görsel kabul verildi | [Rapor](MASTER_AI03_REPORT.md) · [Kabul](RC3_ACCEPTANCE_REPORT.md) |
| 2.0.0-rc.4 | B15 ve B16 kapandı; duman testi ve loopback kabulü geçti; bağımsız tespit doğrulaması yok; görsel kabul bekliyor | [Rapor](MASTER_04_05_REPORT.md) · [Kabul](RC4_ACCEPTANCE_REPORT.md) |

## Foundation başlangıç planı

Başlangıç: `3812390` (main, v1.6.0 — birinci dönem projesi, korunur). Geliştirme dalı: `v2/foundation`. Main'e otomatik birleştirme yapılmaz.

| Faz | Başlık | Durum | Ana çıktı | Kabul ölçütü |
|---|---|---|---|---|
| V2-00 | Depo denetimi | Tamamlandı | `REPOSITORY_AUDIT.md` | Bulgular dosya/satır, etki, çözüm |
| V2-01 | Cyber Command Center ön yüzü | Uygulandı — görsel onay bekliyor | Yeni kabuk, `/command-center`, tasarım sistemi | Typecheck/lint/Vitest/build PASS; E2E ve kullanıcı görsel kabulü bekliyor |
| V2-02 | Topoloji + veri kalitesi + sözleşme dürüstlüğü | Planlandı | `/api/v1/topology`, `captureLoss`, yetenek bayrağı, bildirim uç noktası | Ana ve Windows profilinde gerçek veriyle E2E |
| V2-03 | Tespit motoru + tehdit avcılığı | Planlandı | Kural kataloğu, av sorguları | RBAC + denetim testleri |
| V2-04 | ML doğrulama hattı | Planlandı | Otomatik kapı raporu, gölge kaydı | ML_VALIDATION_PLAN.md G1–G10 |
| V2-05 | AI Analyst (LLM, yalnız açıklama) | Planlandı | Olay analizi uç noktası, atıf doğrulayıcı | Atıfsız çıktı gösterilmez; eylem yetkisi yok |
| V2-06 | SOAR Lite | Planlandı | Playbook, onay akışı | Varsayılan kapalı, dört göz, kapsam, TTL geri alma, denetim |
| V2-07 | Benchmark, rapor, sistem sağlığı | Planlandı | Rapor üretimi, sağlık uç noktası | Yalnız gerçek veri, kaynak ayrımı |
| V2-08 | Ayarlar + sertleştirme | Planlandı | Ayarlar ekranı, font barındırma, Windows CI | Güvenlik denetimi |

Sıralama gerekçesi: V2-02 veri doğruluğunu (sıfır ≠ desteklenmiyor, kayıp ölçümü) çözmeden AI ve otomasyon katmanları güvenilir girdiye sahip olmaz. ML (V2-04) LLM'den (V2-05) önce gelir çünkü LLM ML sonuçlarını açıklayacaksa bu sonuçların doğrulanmış olması gerekir. SOAR (V2-06) en son: müdahale, doğrulanmış tespit ve onay altyapısı ister.

Ayrıntılı görev listesi: kök `TASKS.md`.
