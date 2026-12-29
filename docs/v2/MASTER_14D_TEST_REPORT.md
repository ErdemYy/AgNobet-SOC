# MASTER-14D · Testler ve paket

28 Aralık 2026 · Paket `2.0.0-rc.12`, kaynak `f1363627` · Paketten sonra yalnız test dosyaları, rapor araçları ve belgeler değişti; ürün kodu aynı.

## Sonuçlar

| Takım | Sonuç |
|---|---|
| Windows arka ucu (89 dosya, dört bölüm) | **1.423 geçti**, 24 atlandı |
| Python araştırma | **965 geçti** (yapay zekâ 531, diğer 434) |
| Web birim testleri (Vitest) | **1.176 geçti** |
| TypeScript, ESLint | 0 hata |
| Servisler, veritabanı istemeyen | **734 geçti**, 1 atlandı |
| Servisler, geçici PostgreSQL ve Redis ile (Docker) | **269 geçti** |
| Sunucu sürümünün tarayıcı testleri | **190/190** |
| Windows sürümünün tarayıcı testleri | **56/56**, tek koşuda |
| Sekiz kural, rc.11 ile karşılaştırma | 34 girdide **0 fark** (2.119 işaret, 207 uyarı); [kanıt](../evidence/master-14d/release-parity.json) |

Docker'da veri tabanını yedekten geri yükleyen tek test önceki sürümlerdeki gibi koşuya alınmadı. Geçici iki konteyner kapatıldı; sizin iki konteyneriniz ve verileri olduğu gibi duruyor.

## Paket denemeleri

Hepsi ZIP'ten çıkarılmış rc.12 ile, yeni deneme profillerinde yapıldı.

| Deneme | Sonuç |
|---|---|
| İlk açılış, giriş, ilk kullanım, bütün sayfalar | Geçti: 139 ekran, taşma 0, hata 0, dışarıya bağlantı 0 |
| **Kayıtlı oynatma** | Geçti: 2 kayıt × 4 model, komut satırıyla aynı sonuç; 50–51 MB |
| Model denemesi | Geçti: komut satırıyla aynı sonuç |
| Araştırma gösterimi (yapay kanıtla) | Geçti: 14 denetim; izin verme, süre, durdurma, çıkış |
| Gölge analiz, dokunma, tablet, durdurma, bağlantı, kaynak, kural kodları | Geçti |
| Yetki, oturum, CSRF, yabancı adres ve güvenli kapanış | Geçti |
| Yeniden başlatma, eski uyarı dosyasıyla | Geçti: uyarılar ve sayaçlar korundu, parola yeniden yazılmadı, yakalama başlamadı |

Dokunma denemesi dar ve geniş ekranlarda küçük, örtülü veya çakışan düğme bulmadı. Durdurma denemesindeki "sunucu durduğunu bildirmedi" yazısı bilerek kurulan bir hata durumudur; ekran bunu doğru söylüyor.

## İstenen denetimler

| Denetim | Nasıl gösterildi? |
|---|---|
| Aynı kayıt aynı sonucu verir | 5 kayıt × 4 model; hız değişimi, duraklatma ve atlama tek seferlik hesapla birebir aynı |
| Hız doğru mu? | 30 saniyelik ölçüm: 1,00x · 2,00x · 5,00x · 10,2x |
| Veriler karışmıyor | Oynatma canlı izlemenin hiçbir sayısını, uyarısını veya kaydını değiştirmedi |
| Model hatası uygulamayı kapatmıyor | Bozuk model, çöken ve takılan süreç testleri |
| Çıkışta analiz duruyor | Tarayıcı ve arka uç testleri |
| Açıklama puanla uyumlu | Cümleler aynı dilimin puanından hesaplanır; yalnız işaretli dilimde görünür |
| İzin sınırlı ve ayrı | Süre dolunca, durdurunca, çıkışta ve yeniden açılışta kapanır |

## Bulunan ve düzeltilen sorunlar

- **Oynatmayı yeniden başlatma, bellek yetmeyince eski oynatmayı da bozuyordu.** Artık eskisi olduğu gibi kalıyor (`c0523ef`).
- Oynatmanın bellek payı ölçülene göre düzeltildi (`daaf37b`).
- Ekranda payların neyi ölçtüğü ve kayıt etiketinin yeri düzeltildi (`0828191`).
- Test tarafında: özellik kodunu kullananların listesine oynatma eklendi; paket denemesi hızı kendisi seçiyor; bir tarayıcı testinin seçicisi, önceki denemenin sonucu açık kaldığında iki başlık buluyordu. Hiçbir ölçüt değiştirilmedi.

## Bellek koruması

Boş bellek 2 GB'ın altına indiğinde uygulama **kendini korumak için kapanır**. Oyun motoru açıkken paket denemeleri bu yüzden birçok kez durdu ve iki arka uç testi kaldı. Korumaya dokunulmadı. Bellek boşalınca denemelerin hepsi baştan yapıldı ve geçti; o arka uç bölümü de tek koşuda 258/258 geçti.

Bu, sunum için de geçerlidir: önce ağır programları kapatın.

## Paket

| | |
|---|---|
| Dosya | `AgNobet-kits\MASTER-14D\2.0.0-rc.12\delivery\Agnobet-2.0.0-rc.12-Windows.zip` |
| Boyut | 107.875.642 bayt |
| SHA-256 | `90c3a2001b5ee42d3dd18e4f24faa6cbde7d51f85cac54e168a82a0a5feb67e0` |
| Liste (manifest) | 3.623 dosya, uyuşmayan 0; ZIP ile çıkarılmış klasör aynı |
| İçinde olmayanlar | Kişisel model, kişisel kayıt, indirilen veri |
| rc.11 | Duruyor, SHA-256 değişmedi (`8cb541fc…`) |

Yayımlanmadı, imzasızdır. Kurulu sürüm ve masaüstü kısayolu değişmedi.

## Yapılmayanlar

- **Gerçek ağda ölçüm.** Fiziksel yakalama başlatılmadı; canlı gecikme, kuyruk ve paket kaybı bilinmiyor.
- **Fiziksel telefon ve tablet.** Dokunma, tarayıcıda taklit edilen ekranlarda denendi.
- **MASTER-12 ile birleşmiş kod.** Yalnız çakışacak dosyalar arandı.
