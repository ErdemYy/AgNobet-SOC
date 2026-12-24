# AğNöbet 2.0 · LIVE-01

**BLOCKED · 0 oturum · 0 saniye fiziksel gözlem**

21 Aralık 2026 · `integration/v2` · Temiz başlangıç `e5dbbf67de376350210c1a8a507a88fd34bff31b`. Teslim SHA'sı `git log -1 --format=%H -- docs/v2/LIVE_01_REPORT.md` ile bulunur.

INTEG-02 bütünlüğü ve Npcap yapılandırması doğrulandı. Tek etkin fiziksel Wi-Fi bağdaştırıcısı bulundu. **AdminOnly=1 ve mevcut süreç yükseltilmemiş.** Kullanıcının güvenlik engelinde durma talimatı uygulandı. Yönetici yetkisi istenmedi, ayar değiştirilmedi, adaptör seçilmedi. Önceden verilen kapsam onayı ile son manuel başlatma onayı ayrı tutuldu.

| Alan | Karar |
|---|---|
| LIVE_CAPTURE_STATUS | BLOCKED |
| SENSOR_STATUS | BLOCKED |
| TELEMETRY_STATUS | NOT_VERIFIED |
| FRONTEND_LIVE_STATUS | NOT_VERIFIED |
| PRIVACY_STATUS | PASS_PREFLIGHT_ONLY |
| REAL_NETWORK_STATUS | NOT_VERIFIED |
| ATTACK_VALIDATION_STATUS | NOT_TESTED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

## Ölçüm ve kapanış

Uygulama, yönetici oturumu, HTTP/SSE ve fiziksel veri hattı bu denemede açılmadı. Paket sayıları, hızlar, protokoller, uç noktalar, topoloji, zamanlar, CPU/RAM tüketimi, hatalar, kapasite, kayıplar ve tepki süreleri **null**. Ön kontrol öncesi ve sonrasında dumpcap sayısı 0. Çalışan yakalamanın kapanışı denenmedi. Ham paket ve ekran görüntüsü kaydedilmedi.

- [Fiziksel doğrulama ve paket bütünlüğü](PHYSICAL_CAPTURE_VALIDATION.md)
- [Anonim ölçüm kaydı](LIVE_01_METRICS.json) · SHA-256 `2fc3a644a7f750fadc03d5bedea72d41d5054a21c4315052e3e6979566d5fde2`
- Görsel kanıt durumu *(görsel yerel arşivde)*
- [DETECT-01 ön koşulları](DETECT_01_READINESS.md)

Sonraki adım yetkili Windows yönetici bağlamında LIVE-01 ön kontrolünü yeniden yapmaktır. Kullanıcıya tek bağdaştırıcı, süre ve durdurma kontrolü sunulup son manuel onay alınmadan gözlem başlatılamaz. Otomatik tekrar planlanmadı.
