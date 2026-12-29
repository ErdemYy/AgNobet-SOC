# RC2 Regresyon Raporu

23 Aralık 2026 · Python testleri AğNöbet'in kendi [Python ortamıyla](RC2_ENVIRONMENT_AUDIT.md) koştu.

| Takım | Sonuç | rc.1 |
|---|---|---|
| TypeScript, ESLint, üretim ve Windows derlemesi | Geçti | Geçti |
| Vitest | **876 / 876** (66 dosya) | 844 |
| Playwright E2E | **187 / 187** | 187 |
| Windows sunucusu ve paketleme | **894 geçti**, 19 atlandı | 894 + 19 |
| Ana API | **268 / 269**, 1 engelli | 268 / 269 |
| Ingest | 399 / 401 | 398 / 401 |
| Dedektör | 78 / 79 | 78 / 79 |
| Şema, ilişkilendirme, istihbarat | 181 / 185 | 181 / 185 |
| ML API | 37 / 38 | 37 / 38 |
| Araştırma ve sözleşme | **394 / 394** | 394 |
| Betikler | 58 / 58 | 58 |
| Kontrast, sır taraması | Geçti | Geçti |
| Yerleşim denetimi, 93 görüntü | Taşma, kesik metin, küçük dokunma hedefi: 0 | 0 |

**Geçmeyenler.** Python hizmetlerinde 972 testin 963'ü geçti. Kalan 9:

- 1 **engelli**: şifreli geri yükleme. Koruması aşılmadı.
- 6 **koşmadı**: gerçek Suricata/Zeek ister. İzin koruması başlatmayı reddetti, pytest bunu hata olarak yazar.
- 2 **atlandı**: canlı istihbarat sağlayıcıları.

Hiçbir test beklentisi değiştirilmedi. 32 yeni birim testi eklendi.

**Kapsam notu.** Vitest, derlemeler, E2E, paket ve görsel kontroller son kodla (`d2ae2e8`) koştu. Python takımları bir önceki commit'te (`c7c5c75`) koştu; aradaki fark arayüz ve kurulum betiğidir, Python kodu değişmedi.

## Motor karar eşliği

rc.1 ve rc.2 paketlerindeki bütün Python dosyaları bayt bayt aynı; 17 motor dosyası da buna dahil. Bu nedenle kararlar rc.1 için doğrulanan [eşlikle](ENGINE_DECISION_PARITY_REPORT.md) aynıdır. Araç yeniden çalıştırılmadı.

## Kalıcı testler

| Düzeltme | Dosya |
|---|---|
| Ortak dedektör durumu | `lib/ids-feed.test.tsx` |
| Kapasite gösterimi | `lib/capacity.test.ts`, `detector-health.test.tsx` |
| Telefon düzeni ve oturum çubuğu | `session-bar.test.tsx` |
| Durdurma | `lib/stop-session.test.tsx` |
| Dördü, gerçek pakette | `scripts/lab_session/states.py … fixes` |

## Docker

Yalnız bu görevin etiketli PostgreSQL ve Redis konteynerleri kullanıldı ve kaldırıldı. Bu konteynerlerin bıraktığı üç boş birim de denetlenip silindi. Konteyner, ağ, birim ve imaj listeleri başlangıçla aynı.
