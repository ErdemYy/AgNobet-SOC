# Windows Adayı · DETECT-03A

22 Aralık 2026. Uygulama kaynağı `56c449e`. Bu belge `PRODUCTION_READY` kararı değildir.

| Alan | Değer |
|---|---|
| Yol | `%USERPROFILE%\Documents\AgNobet-kits\DETECT-03A\delivery\Agnobet-DETECT-03A-Windows.zip` |
| SHA-256 | `9fd93653a340b9ed226e6b2050306410f05470dd6774fd04c46b26cddf0e81a6` |
| Boyut | 106.939.490 bayt, manifestte 3.487 dosya |
| Manifest SHA-256 | `a1fd06b8353e619805fb0ed6739618c1347b8799bb9de5122f6f438c32d5a2a2` |

## Bütünlük

- Arşiv ve çıkarılmış klasör manifestle tam eşleşti; fazla dosya yok.
- Çalışma zamanı modülleri depoyla aynı.
- LATENCY-RC1'den fark yalnız `live_ids.py`, `live_alerts.py`, `server.py`. Web derlemesi aynı.
- Önceki beş teslim paketi ile Faz 1 ve A2 profillerinin özetleri değişmedi.

## Duman testi

Yalnız yerel uygulama ve loopback HTTP. [Duman](../evidence/detect-03a/package-smoke.json) · [Sentetik zincir](../evidence/detect-03a/package-synthetic-chain.json) · [Yeniden başlatma](../evidence/detect-03a/package-restart.json)

| Kontrol | Sonuç |
|---|---|
| Temiz profil, yönetici ve analist girişi | Geçti |
| Analistin yönetici işlemleri | Dördü de 403 |
| REST ve SSE | İki rolde çalıştı |
| Sensör | `idle`; fiziksel yakalama ve otomatik başlatma kapalı |
| Modeller | Dosyaları `verified`; etkin değil |
| Ön kayıt | `final-2`, mühürlü |
| Sentetik alarmın arayüze ulaşması | Geçti; gerçek veri olarak reddedildi |
| Eski paketin yazdığı alarm dosyası | Yüklendi, kayıt korundu |
| Kapanış ve yeniden başlatma | 204, çıkış kodu 0; kayıtlar ve hesaplar aynı |
| Dış istek | 0 |

İlk yeniden başlatma denemesi, pakette olmayan bir çevrimdışı kaydı istediği için yarıda kaldı. Deneme, eski alarm dosyasını kullanacak biçimde yeniden yazıldı ve yeni bir profilde geçti. Yarım kalan `restart-profile` klasörü silinmedi.

## Sınırlar

- Yeni paketle gerçek yakalama yapılmadı.
- Dedektör bazındaki yeni sayaçlar paketli uygulamada gerçek bir yakalama sırasında görülmedi; testlerle doğrulandı.
- Paket imzalı değil. Görsel kabul yapılmadı.
