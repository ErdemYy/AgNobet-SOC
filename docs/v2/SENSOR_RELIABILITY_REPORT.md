# Sensör Okuma Güvenilirliği (B13)

23 Aralık 2026 · LIVE-04A

**Sonuç:** Hata çevrimdışı yeniden üretildi ve düzeltildi. LIVE-03'te durmuş olan sensör değil, sağlık okumasıydı. LIVE-03'teki saat farkının **kaynağı kanıtlanmadı**: hata nedeni o oturumda kaydedilmemişti.

## Hata nasıl oluşuyor

Sağlık okuması, son paketin zamanı okuma anından ilerideyse okumayı reddediyordu. İki zaman iki ayrı saatten gelir: paketi sürücü, okumayı uygulama damgalar. Birkaç milisaniyelik fark, yoğun trafikte yeterlidir.

Gerçek sensör sınıflarıyla, bellekte kurulan paketlerle (700 paket/sn, 150 okuma):

| Uygulama saatinin gecikmesi | Önce: başarısız okuma | Sonra |
|---|---:|---:|
| 0 ms | 0 | 0 |
| 1 ms | 82 | 0 |
| 5,5 ms | 150 | 0 |
| 15,6 ms | 150 | 0 |

Bu bilgisayarda Python 3.12'nin saati kesin Windows saatinin en çok 5,5 ms gerisinde ölçüldü. LIVE-03'te veri yaşı 1,3 ms'ye kadar inmişti ve dört hatanın dördü yoğun trafikteydi. Bulgular bu nedenle **uyumlu**, ama kanıt değil.

## Neden 2–4 saniye sürdü

Sağlık okuması, ağ güvenlik denetimiyle aynı iş parçacığındaydı. O denetim 10 saniyede bir Windows'a ağı sorar; burada **1,8–2,6 saniye** sürdü. Bu sırada okuma yapılamaz. Hata bu ana denk gelirse sonraki okuma gecikir. LIVE-03'te böyle olduğu doğrulanmadı.

## Elenen nedenler

| Aday | Ölçüm | Sonuç |
|---|---|---|
| HTTP zaman aşımı | LIVE-03: ortanca 15,5 ms, en çok 650 ms | Neden değil; hata sunucu içinde |
| SSE/HTTP uyuşmazlığı | LIVE-03'te eşlik tam | Neden değil |
| Kilit beklemesi | En çok 0,02 ms | Neden değil |
| Durum ve telemetri üretimi | Ortanca 0,5 ms, en çok 10 ms | Neden değil |
| Yoğun hesap | 700–5.500 paket/sn'de 0 hata | Neden değil |
| Arayüzün sorgulaması | Okumayı tetiklemez | Neden değil |
| Sensörün durması | Paket serisinde boşluk yok | Durmadı |

Süreler bellekte ölçüldü; canlı yakalama kapasitesi değildir.

## Düzeltme

1. **Kesin saat.** Windows'ta uygulama da kesin sistem saatini kullanır.
2. **Sınırlı pay.** Paket en çok 1 saniye (bir okuma aralığı) ileride görünebilir; yaşı 0 sayılır ve olay sayılır. Daha fazlası yine reddedilir. 5 saniyelik "bayat" sınırı değişmedi.
3. **Ayrı iş parçacığı.** Ağ denetimi okumayı artık geciktirmez. Okuma döngüsü beklenmedik biçimde bozulursa yakalama durur.
4. **Teşhis sayaçları.** `qualityDiagnostics`: hata sayısı, nedeni (sabit sözcük), son hata zamanı, saatin kaç okumada ve en çok kaç ms ileride olduğu. Adres veya içerik taşımaz; hiçbir karar bunları okumaz.
5. **Metin.** "Kullanılamıyor" yerine "Okunamadı" ve "Yakalama sürüyor; yalnız son sağlık okuması alınamadı." Duran yakalama ayrı durumlarla gösterilir.

Zaman aşımı yükseltilmedi, hata gizlenmedi. Başarısız bir okuma kapsamayı oturum sonuna kadar "belirsiz" bırakmaya devam eder.

## Kalan

Gerçek ağda doğrulama yok. Bir sonraki yetkili gözlemde `qualityDiagnostics` okunmalı: hata sıfır ve `clockAhead` küçükse neden doğrulanmış olur.
