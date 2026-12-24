# RC3 Kabul Raporu

23 Aralık 2026 · Paket `cacd03fe…93cf6c` · kaynak `b8579af`

| Kabul | Durum |
|---|---|
| Paket duman testi | **PASS** |
| Normal loopback | **PASS**, yalnız izole loopback: 2 tamamlandı, 1 arayüzden iptal. Başlatma 3 / 3 |
| Görsel kabul | Kullanıcıda: toplu inceleme *(görsel yerel arşivde)* |
| B14 | **UNRESOLVED** |
| Fiziksel ağ | rc.3 ile NOT_DONE |
| Üretim | Onay yok |

## Paket

| Kontrol | Sonuç |
|---|---|
| Manifest, ZIP ve açılmış klasör | 3.525 / 3.525; bütün denemelerden sonra da aynı |
| Sürüm: sunucu, web, `RELEASE.json`, arşiv adı, ekran alt bilgisi | `2.0.0-rc.3` |
| Sır, kişisel ad ve ev klasörü taraması | 0. Bulunan e-postalar üçüncü taraf paketlerin kendi dosyalarında |
| AI-02B tablosu, profil, veritabanı | Yok. Önceki sürümlerdeki iki araştırma modeli duruyor, etkinleştirmesi engelli. İki sentetik PCAP, paket politikasının izin verdiği fixture |
| rc.2'ye göre yeni Python dosyası | 7: gölge analiz (3), çıkarıcı (3), yanıt gözlemi (1) |

## Açılmış paketle denenenler

| Konu | Sonuç |
|---|---|
| Temiz profil, ilk giriş, tanıtım, yarıda bırakma, yeniden giriş | Geçti. Biten tanıtım yeniden açılmadı |
| Yönetici ve analist | Analistin kullanıcı, fiziksel ayar, laboratuvar ve kapatma istekleri 403 |
| Yetki düzeyi | API ve başlatıcı yönetici; web sunucusu, sürücü, tarayıcı standart |
| REST ve SSE | Oturum başına 2 akış, üçüncüsü 429; HTTP sürer. Çıkışta akış 1 saniyede kapandı |
| rc.2 test profilinin kopyası | Açıldı, 1 alarm göründü, koşu kayıtları 2/2 değişmedi, asıl profile dokunulmadı |
| Eski biçimli alarm dosyası ve yeniden başlatma | Alarm ve kararlar korundu |
| Gölge analiz | Kapalı geldi; açılınca zincir çalıştı, V1 sonucu değişmedi |
| rc.3 → rc.2 → rc.3 geri dönüş | Alarm ve hesap sayıları aynı |
| Kapanış | 204, çıkış kodu 0, portlar boş |

Bunlar kurgulanmış veriyle, yakalama yapmadan denendi. rc.2 profili olarak kişisel veri içermeyen `synthetic-profile` kullanıldı.

## Normal loopback

İlk denemede boş RAM 5,3 GiB olduğu için başlatılmamıştı. Kullanıcı Docker Desktop'ı kapattıktan sonra uygulandı. Ölçüm kaydı: [rc3-loopback.json](../evidence/master-ai03/rc3-loopback.json).

### Ön kontrol

| Koşul | Sonuç |
|---|---|
| Kararlı boş RAM | 30 saniye boyunca 6,78–6,81 GiB; oturum başlarında 6,35 ve 6,41. Sınır 6 |
| Boş disk, Npcap AdminOnly | 26,2 GiB; açık |
| ZIP, manifest ve açılmış dosyalar | Aynı; koşulardan önce ve sonra 3.525 / 3.525 |
| `b8579af` → `a37416b` | Belgeler, kanıtlar, üç test sürücüsü ve iki sözlük dosyası. `deploy`, `apps/api` ve `research` değişmedi |
| `555e87b` | Sözlüklerde yalnız iki satır sonu boşluğu. Derlenen kod ve metin değerleri aynı; **paket çalışma zamanını etkilemiyor** |
| `final-2` | Mühür sağlam |

### Koşular

| # | Oturum | Sonuç | Süre | Yakalama | Paket | Giden / gelen | Alarm |
|---|---|---|---|---|---|---|---|
| 1 | A | Tamamlandı | 33,9 sn | 22,5 sn | 280 | 129 / 151 | 0 |
| 2 | B | Tamamlandı | 29,6 sn | 22,4 sn | 280 | 127 / 153 | 0 |
| 3 | B | Arayüzden iptal | 17,6 sn | 10,7 sn | 104 | 46 / 58 | 0 |

### İstenen doğrulamalar

| Konu | Sonuç | Ayrıntı |
|---|---|---|
| Giriş ve tanıtım | **PASS** | İlk girişte dört adım açıldı, yenilemede adım korundu, izleme başlamadı. B oturumunda yeniden açılmadı |
| Dedektör sağlığı | **PASS** | Sekiz dedektör, bütün karşılaştırmalarda API ile aynı. İki sayfa arasındaki en uzun fark 16 ms |
| Gelen ve giden trafik | **PASS** | Arayüz API ile aynı; giden + gelen + iç toplamı her örnekte işlenen pakete eşit |
| Uç nokta sayıları (B11) | **PASS** | 2 uç: 1 bu bilgisayar, 1 loopback karşı ucu. "256+" durumu oluşmadı |
| Grafik sürekliliği (B12) | **PASS** | Dört denetimde tek kesintisiz çizgi, eksik saniye 0, yanlış "Boşluk" notu yok |
| Sayfa uzunluğu (B9) | **Telefonda PASS, tablette kısmi** | 390 px: 4.663–4.786 (rc.2: 6.615–6.761). 820 px: 6.158–6.239 (rc.2: 6.886) |
| Durdurma metni (B10) | **PASS, kurgulanmış veriyle** | rc.2 1,1 sn yanlış "İzleme sürüyor" yazdı; rc.3 iki denemede de yazmadı. Gerçek koşuda kare kaydı yok |
| Sensör okuma hataları (B13) | **Loopback'te 0** | Bütün örneklerde 0. Hata yoğun fiziksel trafikte görülmüştü; orada doğrulanmadı |
| Gölge analiz | **PASS, kapalı** | Yedi denetimde kapalı, sonuç 0, gölge süreci 0. Analistin açma isteği 403 |
| Arayüzden durdurma | **PASS** | Üç basış tek istek gönderdi. Üretici 0,19 sn'de durdu, yeni işlem başlamadı, 6 sn sonra paket sayısı aynı |
| Kapanış | **PASS** | 0,29 ve 0,17 sn; 204, çıkış kodu 0, süreç kalmadı, portlar boş |
| Arşiv | **PASS** | İki zincir de sağlam, 3 / 3 kayıt. İptal edilen koşu değerlendirmeye alınmıyor. Ham PCAP yok |
| Yalıtım | **PASS** | Yalnız loopback yakalandı. Dış istek yok, güvenlik duvarı kural sayısı 575'te kaldı |

"Veri durumu: Kısmi" beklenen durum: çekirdek paket kaybı ölçülmüyor.

### CPU ve RAM

| | rc.2 | rc.3 |
|---|---|---|
| Kabul koşusunda RAM, ortalama; oturum A / B | 181 / 172 MiB | 188 / 171 MiB |
| Kabul koşusunda RAM, en yüksek; A / B | 307 / 305 MiB | 329 / 307 MiB |
| Eşit koşulda CPU, 3 × 30 sn | %3,8 | **%3,4** |
| Eşit koşulda RAM | 160 MiB | **148 MiB** |

CPU yüzdesi tek çekirdeğe göredir. rc.3 koşularında trafik sırasında ortalama %8,2–8,3, anlık en yüksek %142 ölçüldü. Bu değer rc.2 koşusuyla (%6,0–6,7) karşılaştırılmaz: bu kez gözlemci fazladan AI Analisti sayfasını açık tuttu ve daha sık okudu. Karşılaştırma için eşit koşul ölçümü geçerlidir; kurgulanmış veri ve iki açık sayfayla yapıldı. Gerileme görülmedi.

### Ölçülmeyenler

- **Alarmlı yol, kapasite kaybı, 30 saniyelik ısınmanın bitişi:** NOT_OBSERVED. Trafik yaklaşık 20 saniye sürdü; süre uzatılmadı.
- **Tespit başarısı:** Ölçülmedi. Koşular DETECT-02B örneklemine dahil değil.
- **Telefon ve tablet:** Masaüstü tarayıcısında taklit edildi.

### Uygulama notları

- B oturumunun ilk açılma girişimi, uygulama başlamadan RAM sınırında (5,92 GiB) durdu. Neden, gözlemcinin kendi dosya denetimiydi. Koşu hakkı harcanmadı.
- Bu gecikme yüzünden bellekte tutulan test parolası kayboldu. Kabul profilinin `admin` parolası, uygulama kapalıyken ürünün kendi aracıyla sıfırlandı. B'de tanıtımın yeniden açılmaması bu sıfırlamadan sonra gözlendi.
- Korunan 10.735 dosyanın karşılaştırma kaydı A oturumundan sonra alındı; B'den sonra değişen yok. A için ayrı bir önce/sonra kaydı yok.
- `RC3\acceptance-profile` yalnız bu üç koşuyu içerir. `RC3\user-profile` oluşturulmadı.

## Kalan sorunlar

1. **B14:** TCP 53 alarmı çözülmedi; bağımsız etiketli veri gerekir.
2. **B13:** Yoğun fiziksel trafikte doğrulanmadı; ayrı izin gerekir.
3. **B15 (yeni):** AI Analisti'nde Türkçe metin yerine `research_shadow_only` kodu görünüyor.
4. **B16 (yeni):** Tablet genişliğinde canlı trafik sayfası hâlâ 6.200 px dolayında.

Ayrıntı: [iş listesi](RC2_BACKLOG.md). Yeni bulgular bu aşamada düzeltilmedi; yeni paket gerektirir.
