# LIVE-01R · 21 Aralık 2026

**BLOCKED · 0 oturum · 0 saniye** — Yönetici yetkisi doğrulandı. Tek etkin fiziksel Wi-Fi bağlantısının Windows kategorisi iki sorguda da `Public` çıktı. [Güvenlik gereksinimleri §2](SECURITY_REQUIREMENTS.md#2-ağ-etiği) özel ağ kategorisi gerektiriyor.

Temiz başlangıç `integration/v2` · `fde1017afd65d2277559fc2e7bafd41cc043cd00`. [LIVE-01 raporu](LIVE_01_REPORT.md), [önceki doğrulama](PHYSICAL_CAPTURE_VALIDATION.md) ve [kabul kartı](LIVE_01_ACCEPTANCE_CARD.md) korundu.

## Anonim ön kontrol · 11:38:27 UTC

| Kontrol | Sonuç |
|---|---|
| Windows 10.0.26300.0 x64 | WindowsPrincipal yönetici, yüksek bütünlük, IsUserAnAdmin 1 |
| INTEG-02 | ZIP ve manifest SHA-256 eşleşti. Üç manifest aynı. Arşivde ve açılmış dizinde 3.482/3.482 dosya doğrulandı. |
| Npcap | Paket kontrolü PASS · 1.89 Running · AdminOnly 1 · LoopbackSupport 1 · WinPcapCompatible 0 |
| Wireshark | dumpcap 5.0.0 ve tshark mevcut. Arayüz açılmadı. |
| Kaynaklar | windows_budget.startup_window, admit ve keep_running geçti. Ön kontrol CPU %11,00. Son örnekte kullanılabilir RAM 5,02 GiB, commit payı 10,28 GiB, boş disk 30,83 GiB. |
| Güvenlik duvarı | Domain, Private ve Public etkin. Hiçbir ayar değiştirilmedi. |
| Fiziksel Wi-Fi | 1 etkin Native 802.11 · **Public** · bağdaştırıcı seçilmedi |
| dumpcap süreç sayısı | Önce 0, sonra 0 |

[Paketin izin mantığı](../../deploy/professional-live/live_network.py) Public kategorisini destekliyor. [Fiziksel hazırlık belgesi](detection-research/PHYSICAL_NETWORK_READINESS.md) bu farkı açıklıyor. Yazılı güvenlik koşulu karşılanmadığı için ürünün daha geniş kategori listesini başlatma izni saymadım. Windows kategorisi ağın sahipliği hakkında hüküm vermez.

## Kabul ve kanıt sınırı

Kullanıcının tek cihaz, tek yetkili Wi-Fi ve en çok 60 saniyelik pasif gözlem kapsamı korundu. Son manuel onay aşamasına gelinmedi. Uygulama, profil, sensör işçisi ve fiziksel oturum açılmadı. Ham kayıt, saldırı, model aktivasyonu ve otomatik tekrar yok.

| Alan | Karar |
|---|---|
| LIVE_CAPTURE_STATUS / SENSOR_STATUS | BLOCKED |
| TELEMETRY_STATUS / FRONTEND_LIVE_STATUS / REAL_NETWORK_STATUS | NOT_VERIFIED |
| PRIVACY_STATUS | PASS_PREFLIGHT_ONLY |
| ATTACK_VALIDATION_STATUS | NOT_TESTED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

Gerçek trafik, sensör sağlığı, HTTP/SSE, yük altındaki performans, gizlilik ve kontrollü kapanış ölçülemedi. Paket ve kayıp sayaçları dahil canlı ölçümler null. Komuta Merkezi, Canlı Trafik, topoloji, sensör, Tehdit Merkezi ve durdurma sonrası ekranlar için canlı görsel kanıt yok. Kimlik, adres, ağ adı veya görüntü kaydedilmedi.

[Anonim ölçümler](LIVE_01R_METRICS.json) · Git içeriğinin SHA-256 özeti `2c98bb5016ce70b975df2a1a3ac4eae137b6353cc1011ecf7baec4149af58d7d`.

Yeni denemede aynı yetkili ağın özel kategori koşulu doğrulanmalı. Kabul kartındaki yetki dayanağı, zaman, saklama ve silme alanları tamamlanmalı. Ayrı profilde yönetici akışı, tek adaptör izni, süre, durdurma ve iptal yolları doğrulandıktan sonra son manuel onay alınmalı.
