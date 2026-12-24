# Windows Adayı · UI-02A

22 Aralık 2026. Uygulama kaynağı `3035060`. Bu belge `PRODUCTION_READY` kararı değildir.

| Alan | Değer |
|---|---|
| Yol | `%USERPROFILE%\Documents\AgNobet-kits\UI-02A\delivery\Agnobet-UI-02A-Windows.zip` |
| SHA-256 | `84dbf5534b11c8d208478e9689a4999597e8848cb3242b1a9f6cd2212328c27c` |
| Boyut | 106.958.393 bayt, manifestte 3.489 dosya |
| Manifest SHA-256 | `942bd39b50ebdd1def644f6f2bad570cec8137d39db9cba3873a20bcd5738115` |
| `live_ids.py` SHA-256 | `9ff185a6c6fb6d529fa72f60decd82a0d7ba2c3b553fb4c0bd9339ac5e3278e1` |

Arşiv ve çıkarılmış klasör manifestle eşleşti. DETECT-03A'dan fark `live_ids.py` ve web derlemesi. Eski altı teslim klasörü, önceki kanıt profilleri ve ProfessionalLive değişmedi (92/92 özet).

| Kontrol | Sonuç |
|---|---|
| Yönetici ve analist girişi, REST, SSE | Geçti |
| Analistin yönetici işlemleri | Dördü de 403 |
| Yetki ayrımı | Web sunucusu, test sürücüsü ve tarayıcı orta düzeyde |
| Yakalama | Kapalı; otomatik başlatma ve fiziksel izleme kapalı |
| Ön kayıt | `final-2`, mühürlü |
| Sentetik alarm zinciri | Geçti; gerçek veri olarak reddedildi |
| Kapanış ve yeniden başlatma | 204, çıkış kodu 0; kayıtlar korundu |
| DETECT-03A'nın alarm dosyası | Sorunsuz açıldı |
| Çevrimdışı durumlar | 44 görüntü, sekmede en çok 1 akış, kurgulanmış normal kayıtta 0 alarm |
| Dış istek | 0 |

Kanıt: [duman](../evidence/ui-02a/package-smoke.json) · [sentetik](../evidence/ui-02a/package-synthetic.json) · [yeniden başlatma](../evidence/ui-02a/package-restart.json) · [durumlar](../evidence/ui-02a/offline-states.json)

Loopback yakalamayla kabul: [PASS](UI_02A_ACCEPTANCE_REPORT.md). Sınırlar: fiziksel ağda denenmedi, paket imzalı değil, görsel kabul kullanıcıda.
