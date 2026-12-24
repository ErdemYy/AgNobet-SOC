# RC4 Kabul Raporu

23 Aralık 2026 · Paket `7489fe90…27cc3b0` · kaynak `1963c24`

| Kabul | Durum |
|---|---|
| Yakalamasız paket kabulü | **PASS** |
| Normal loopback | **PASS**, yalnız izole loopback: 2 tamamlandı, 1 arayüzden iptal. Başlatma 3 / 3 |
| Görsel kabul | Kullanıcıda: toplu inceleme *(görsel yerel arşivde)* |
| Fiziksel ağ | rc.4 ile NOT_DONE |
| Üretim | Onay yok |

## Paket

| Kontrol | Sonuç |
|---|---|
| ZIP, açılmış klasör ve derleme çıktısı | Aynı; 3.526 dosya ve manifest |
| Sürüm: sunucu, web, `RELEASE.json`, arşiv adı | `2.0.0-rc.4` |
| Sır, kişisel ad, görev metni, profil, ham ağ verisi | 0. İki sentetik PCAP, paket politikasının izin verdiği fixture |
| Modeller | Önceki sürümlerdeki iki araştırma modeli; etkinleştirme engelli. Yeni ağırlık yok |
| rc.3'e göre dosya farkı (web derlemesi dışında) | Eklenen ve silinen yok; on ürün dosyası, sürüm ve manifest değişti |

## Yakalama yapmadan denenenler

Kurgulanmış veriyle, ZIP'ten açılan uygulamada.

| Konu | Sonuç |
|---|---|
| Temiz profil, giriş, tanıtım, yarıda bırakma, ikinci giriş | Geçti; biten tanıtım yeniden açılmadı |
| Yönetici ve analist | Analistin kullanıcı, fiziksel ayar, laboratuvar ve kapatma istekleri 403 |
| Yetki düzeyi | API ve başlatıcı yönetici; web sunucusu ve tarayıcı standart |
| REST ve SSE | Oturum başına 2 akış, üçüncüsü 429; HTTP sürer. Çıkışta akış 1 saniyede kapandı |
| TR / EN | 116 sayfa görünümünde ham kod 0 |
| AI paneli | Kapalı geldi; açılınca zincir çalıştı, V1 sonucu değişmedi |
| Eski kayıtlar | Kişisel veri içermeyen rc.3 test profilinin **kopyası** açıldı; koşu kayıtları 2/2 aynı, asıl profile dokunulmadı |
| Kapanış ve yeniden başlatma | 204, çıkış kodu 0; alarm ve kararlar korundu |
| rc.4 → rc.3 → rc.4 | Alarm ve hesap sayıları aynı |

Kanıt: [package.json](../evidence/master-04-05/package.json). Ayrıntılı tablo: [test matrisi](RC4_TEST_MATRIX.md).

## Normal loopback

Kullanıcı Docker Desktop'ı kapattıktan sonra uygulandı. Ölçüm kaydı: [loopback.json](../evidence/master-04-05/loopback.json). Hak defteri [ilerleme kaydında](MASTER_04_05_PROGRESS.md); her satır başlatmadan hemen önce yazıldı.

Oturum başlamadan önce 30 saniyenin en düşük boş RAM'i A'da 6,1, B'de 7,32 GiB (sınır 6). Boş disk 22 GiB.

| # | Oturum | Sonuç | Süre | Yakalama | Paket | Alarm |
|---|---|---|---:|---:|---:|---:|
| 1 | A | Tamamlandı | 33,5 sn | 22,5 sn | 284 | 0 |
| 2 | B | Tamamlandı | 29,6 sn | 22,5 sn | 286 | 0 |
| 3 | B | Arayüzden iptal | 19,5 sn | 12,6 sn | 133 | 0 |

| Konu | Sonuç | Ayrıntı |
|---|---|---|
| Giriş ve tanıtım | **PASS** | İlk girişte dört adım açıldı, yenilemede adım korundu; B oturumunda yeniden açılmadı |
| Durdurma metni (B10) | **PASS, ilk kez gerçek koşuda** | "Durduruluyor" 1 ms, sunucu yanıtı 25 ms, test bitti 2.085 ms, yakalama bitti 2.568 ms. Aradaki yaklaşık yarım saniyede çubuk "Durduruluyor" kaldı; yanlış "İzleme sürüyor" yok |
| Durdurma işlemi | **PASS** | Üç basış tek istek gönderdi; istekten sonra yeni işlem başlamadı; 6 sn sonra paket sayısı aynı |
| Dedektör sağlığı, sayaçlar, topoloji | **PASS** | Her karşılaştırmada API ile aynı; giden + gelen + iç toplamı işlenen pakete eşit |
| Uç noktalar (B11) ve grafik (B12) | **PASS** | 2 uç; dört denetimde eksik saniye 0, yanlış "Boşluk" yok |
| Sayfa uzunluğu (B9, B16) | **PASS** | 820 px'te koşu sürerken 4.861–4.923 px (rc.3: 6.158–6.239). 390 px'te 4.663–4.758 px |
| Sensör okuma hataları (B13) | **Loopback'te 0** | Yoğun fiziksel trafikte doğrulanmadı |
| Gölge analiz | **PASS, kapalı** | Gölge süreci 0; analistin açma isteği 403 |
| Kapanış | **PASS** | 0,07 ve 0,56 sn; 204, çıkış kodu 0, süreç kalmadı |
| Arşiv ve yalıtım | **PASS** | 3 / 3 kayıt, iki zincir sağlam; yalnız loopback yakalandı; ham PCAP ve dış istek 0; güvenlik duvarı kural sayısı 575'te kaldı |
| Paket | **PASS** | Koşulardan sonra 3.526 / 3.526 dosya aynı |

Bu koşular tespit başarısını ölçmez ve DETECT-02B örneklemine girmez. Telefon ve tablet boyutları masaüstü tarayıcısında taklit edildi.

## Kalan sorunlar

1. Tespit başarısı bağımsız veriyle ölçülmedi.
2. B13 yoğun fiziksel trafikte doğrulanmadı ([kart](B13_PHYSICAL_OBSERVATION_CARD.md)). B14 çözülmedi.
3. B17 ve B18 yeni bulgular; düzeltilmedi ([liste](RC2_BACKLOG.md)).
