# MASTER-15 · Testler ve paket

28 Aralık 2026 · Paket `2.0.0-rc.13`, kaynak `8248e70`

Hepsi hazır kayıtlarla veya kurgulanmış trafikle yapıldı. **Hiçbiri fiziksel ağ kanıtı değildir.**

## Sonuçlar

| Takım | Sonuç |
|---|---|
| Windows arka ucu (90 dosya, dört bölüm) | **1.485 geçti**, 24 atlandı |
| Python araştırma | **968 geçti** (yapay zekâ 534, diğer 434) |
| Web birim testleri (Vitest) | **1.225 geçti** |
| TypeScript, ESLint, renk karşıtlığı | 0 hata |
| Ruff (yeni dosyalar) | 0 hata |
| Servisler, veritabanı istemeyen | **734 geçti**, 1 atlandı |
| Servisler, geçici PostgreSQL ve Redis ile (Docker) | **269 geçti** |
| Sunucu sürümünün tarayıcı testleri | **190/190** |
| Windows sürümünün tarayıcı testleri | **63/63**, bellek yüzünden üç bölümde |
| Sekiz kural, rc.12 ile karşılaştırma | 34 girdide **0 fark** (2.119 işaret, 207 uyarı); [kanıt](../evidence/master-15/lesson-parity.json) |
| Akış puanı ile kayıtlı puan | 5 kayıt, tek tek ve birlikte: **hepsi aynı**; [kanıt](../evidence/master-15/lesson-equal.json) |

Docker'da veri tabanını yedekten geri yükleyen tek test önceki sürümlerdeki gibi koşuya alınmadı. Geçici iki konteyner kapatıldı; öteki konteynerler olduğu gibi duruyor.

## Paket denemeleri

Hepsi rc.13'ün çıkarılmış klasörüyle, yeni deneme profillerinde yapıldı.

| Deneme | Sonuç |
|---|---|
| Ders ekranı, model dosyaları bu bilgisayardayken | Geçti. Varsayılan kapalı; yalnız trafik ölçümü; yalnız test izniyle üç gerçek model dosyası; ağ değişimi; çökme; aynı hesapla yeni giriş |
| Ders ekranı, model dosyası yokken | Geçti; üç kart da nedenini yazıyor |
| Türkçe ve İngilizce, 1440, 820, 390, 360 piksel | Taşma, küçük düğme, hata ve dış bağlantı 0 |
| Temel açılış, kapanış, iki kez başlatma, eski uyarı kaydı | Geçti |
| `AGNOBETI_AC.cmd`, yeni profille | Geçti; izleme kendiliğinden başlamıyor |
| Kayıtlı analiz, model denemesi, eski araştırma gösterimi, gölge izleme | Geçti |
| Giriş, kaynaklar, kodlar, dokunma, tablet, durdurma, bağlantı, yapay veri | Geçti |
| Paketteki hesap ile kaynaktaki hesap | Aynı puanlar (iki tablo, 226 pencere) |

Üç model açıkken pakette ölçülen: pencere başına ortada 0,09 ms (%95'i 1,1 ms altında), 23 MB bellek, ölçülen kayıp 0. Bir pencerenin sonucu, pencere bittikten ortada 3,2 saniye sonra geldi (3 saniyesi bilerek beklenir). Sürücünün düşürdüğü paket sayısı kurgulanmış trafikte ölçülemez; ekran "Şu an ölçülemiyor" yazar, sıfır yazmaz.

## İstenen denetimler

| Denetim | Nasıl gösterildi? |
|---|---|
| Tek model ve üçü birlikte aynı puan | Beş kayıt, her pencere, altı hane |
| Bekleyen pencere, geç gelen sonuç | Arka uç testleri; kapanıştan sonra gelen sonuç atılıyor |
| Eksik, değişmiş veya süresi geçmiş model | Arka uç testleri; dosyasız durum pakette de denendi |
| Çöken ve takılan süreç | Gösterim kapanıyor, izleme ve kurallar sürüyor; çökme pakette ve tarayıcıda da denendi |
| Süre, izleme, oturum, ağ ve bellek sonu | Her biri için ayrı test; kendiliğinden yeniden açılmıyor |
| Yönetici olmayan, tablet, başka oturum | Sunucu puan vermiyor; analist pakette ve tarayıcıda da denendi |
| Kaynak karışması | Kayıtlı veri bu ekrana giremiyor; ekran yalnız kendi biçimini kabul ediyor |
| Gizlilik | Yanıtta adres yok; diske ve tarayıcı deposuna puan yazılmıyor |
| Eski 11 koşul | Kodu değişmedi, testleri geçiyor, izin kapalı |

## Bulunan ve düzeltilen sorunlar

- **"Son gösterim" özeti, nadir bir zamanlamada aynı bilgisayardaki sonraki girişe görünebiliyordu** (yalnız sayılar, puan yok). Paket denemesi buldu; artık yalnız gösterimi açan oturum görüyor ve oturumla birlikte siliniyor (`24f2e55`).
- Paketteki kılavuz eski sekme adını kullanıyordu; düzeltildi.
- Test tarafında:
  - Kayıtlı oynatmanın bir testi puan yerine milisaniye farkına bakabiliyordu. Artık puanların farklı olmasını istiyor; ölçüt sıkılaştı.
  - Araştırma özelliklerini kullanan ürün dosyalarının listesine ders süreci eklendi.
  - Kalan süre testinin sahte sunucusu geri saymıyordu.
  - Ders testleri, hiç oturum açılmamış bir uygulama bekleyen testlerin arkasına alındı.
  - Bir tarayıcı testi analist oturumunu bitirip yenisini bırakmıyordu.
  - Paket denemesi, aynı hesapla ikinci girişin birincisini bitirdiğini hesaba katmıyordu.

## Bellek koruması

Boş bellek azken bazı denemeler durdu ve bellek boşalınca baştan yapılıp geçti. Korumaya dokunulmadı. Deneysel canlı analiz açılmak için **yaklaşık 2,7 GB boş bellek** ister; yoksa "Yeterli boş bellek yok" yazar. Sunumdan önce ağır programları kapatın.

## Paket

| | |
|---|---|
| Dosya | `AgNobet-kits\MASTER-15\2.0.0-rc.13\delivery\Agnobet-2.0.0-rc.13-Windows.zip` |
| Boyut | 107.910.625 bayt |
| SHA-256 | `57d411623f7d412d3a8219917ea060546bd9062b5d5718d7edfe1a8516c8da57` |
| Liste (manifest) | 3.626 dosya, 0 uyuşmazlık; ZIP ile çıkarılmış klasör aynı |
| İçinde olmayanlar | Model dosyaları, kişisel kayıt, indirilen veri, kullanıcı ve bilgisayar adı (arandı, 0 sonuç) |
| rc.12 | Duruyor, SHA-256 değişmedi (`90c3a200…`) |

Yayımlanmadı, imzasızdır. Kurulu sürüm ve masaüstü kısayolu değişmedi. `AGNOBETI_AC.cmd`, önceki paketlerle aynı deneme profilini açar; parolanız aynıdır.

## Yapılmayanlar

- Fiziksel ağda ölçüm ve canlı puan. Yakalama başlatılmadı.
- Yayın, push, birleştirme.
- Eski araştırma gösteriminin kanıtları rc.13 için yenilenmedi; altı koşul bu sürümde "sınanmadı" görünür.
