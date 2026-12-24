# MASTER-04 + MASTER-05 Raporu · RC4

23 Aralık 2026 · Başlangıç `f2760d1` · Paket kaynağı `1963c24` · Son SHA teslim mesajında

## Karar özeti

- **Çalışan paket:** `2.0.0-rc.4`, açılmış ZIP'ten; yakalamasız kabul **PASS**. Normal loopback **PASS**: 2 tamamlandı, 1 arayüzden iptal, alarm 0. Haklar 3 / 3 kullanıldı.
- **Bağımsız veriyle kanıtlanan tespit sonucu: yok.** Hiçbir sınıf için başarı oranı verilmiyor.
- **En önemli engel:** bağımsız etiketli veri.
- RC3 görsel kabulü verildi. RC4 görsel kabulü ve üretim onayı kullanıcıda.

Belgeler: [kabul](RC4_ACCEPTANCE_REPORT.md) · görsel inceleme *(görsel yerel arşivde)* · [test matrisi](RC4_TEST_MATRIX.md) · [sürüm notları](RC4_RELEASE_NOTES.md) · [13 sınıf](DETECTION_COVERAGE_MATRIX_RC4.md) · [tespit doğrulaması](DETECTION_VALIDATION_RC4.md) · [ilerleme](MASTER_04_05_PROGRESS.md)

## B9–B16

| # | Durum | Kanıt |
|---|---|---|
| B9 | **PASS** (kurgulanmış veri ve loopback) | Koşu başında Senaryolar bir kez kapanıyor; kullanıcı açarsa açık kalıyor. Sekiz boyutta taşma, kesik metin, örtme ve küçük hedef 0 |
| B10 | **PASS**, kurgulanmış veriyle (altı durum) ve ilk kez gerçek koşuda; yanlış "İzleme sürüyor" yok | Tık, istek, yanıt, kart, çubuk ve sunucu teyidi tek saatte kaydediliyor ([ölçüm](../evidence/master-04-05/stops.json), [gerçek koşu](../evidence/master-04-05/loopback.json)) |
| B11 | **PASS** (çevrimdışı ve loopback) | Az uç, tam 256, sınır dışında kalan, bilinmeyen toplam ve yönü belirsiz uç ayrı testlerde |
| B12 | **PASS** (çevrimdışı ve loopback) | Oturum öncesi, ölçülmüş sıfır, eksik ve tamamlanmamış saniye ayrı; grafik, tablo ve API aynı kayıtta aynı |
| B13 | **PASS çevrimdışı, fiziksel NOT_TESTED** | Saat ileri, saat değişimi, gecikme ve kesinti testleri geçti. Sıradaki adım [gözlem kartı](B13_PHYSICAL_OBSERVATION_CARD.md) |
| B14 | **UNRESOLVED** | Yeni doğrudan kanıt yok. Eşik değişmedi ([gerekenler](DETECTION_VALIDATION_RC4.md)) |
| B15 | **PASS** | Bütün sayfalar, iki rol, iki dil: rc.3'te 67 yerde ham kod, rc.4'te 0 ([tarama](../evidence/master-04-05/raw-codes.json)). Teknik kimlikler bilerek kod biçiminde kaldı |
| B16 | **PASS** | Aşağıda |

### B16: tablet

Aynı kurgulanmış kayıt, rol ve ekran. Masaüstü tarayıcıda taklit; gerçek tablette denenmedi. Gerçek loopback koşusunda 820 px genişlik 4.861–4.923 px ölçüldü (rc.3: 6.158–6.239).

| Ekran | rc.3 | rc.4 | Fark |
|---|---:|---:|---:|
| 820×1180 TR | 6.336 px | 4.939 px | −%22,0 |
| 820×1180 EN | 6.249 px | 4.959 px | −%20,6 |
| 768×1024 TR | 6.366 px | 4.989 px | −%21,6 |
| 1024×768 TR | 6.752 px | 5.682 px | −%15,8 |
| 390×844 TR | 4.526 px | 4.545 px | +%0,4 |
| 1440×900 TR | 4.752 px | 4.752 px | 0 |

- %20 hedefi iki tablet portre boyutunda tutuldu. Yatay 1024×768 hedefin altında kaldı.
- Senaryolar yeniden açılınca 820×1180: 7.170 → 5.779 px.
- İlk ekranda erişilen düğme 9 → 10, görünen değer 7 → 8. Görünür satır 25, değişmedi. Bütün ayrıntılara en çok 1 tıklama.
- Bölüm kaldırılmadı, yazı küçültülmedi, iç kaydırma eklenmedi. Tam liste: [ölçüm](../evidence/master-04-05/tablet.json).

## Kod kalitesi

- Ruff depo geneli **geçmiyor**: 9.149 eski bulgu. RC3'ün ürün kodunda getirdikleri temizlendi. Kalan 182 yeni kayıt, pytest `assert` kuralıdır.
- RC3'te değiştirilen testler incelendi; iki gevşeme koruma testleriyle kapatıldı ([ayrıntı](RC4_TEST_MATRIX.md)).
- Alarm kararları `f2760d1` ile aynı: 34 girdi, 2.119 sinyal, 207 alarm, fark 0.
- `final-2` başta, paket denetiminde ve sonda sağlam. Koşu, imza veya yeniden mühürleme yok.

## Tespit doğrulaması

- 13 sınıf: 1 destekleniyor (hızlı TCP taraması), 7 kısmi gösterge, 2 araştırma, 3 desteklenmiyor.
- Etiketli olayları alarmlarla eşleyen çevrimdışı araç hazır ve testli. Olay yoksa oran `null` kalır.
- **Bağımsız veri yok; hiçbir sınıf için başarı oranı yok.** Eldeki yedi kayıt geliştirmede kullanılmış.
- DETECT-02B hazır değil: yürütme yolu (P19) yok, gecikme koşuların yalnız üçte birinde ölçülebiliyor, motor mühürden sonra değişti.

## Motorlar ve geri yükleme

| Konu | Sonuç |
|---|---|
| Suricata 8.0.8 | Sentetik kayıtta 711 olay, 0 ret; tekrarlı, bozuk ve sırasız satırlarda aynı sonuç |
| Zeek 9.0.1 | 619 olay, 0 ret; aynı denemelerde aynı sonuç |
| Bulunan sınır | `conn.log` kaybolursa 390 olay düşüyor ve sistem bunu bildirmiyor. Düzeltilmedi |
| Geri yükleme provası | **PASS**: şifreli yedek, ayrı ve boş hedef; yanlış anahtar, değişmiş bayt ve yarım dosya baştan reddedildi |
| Geri yükleme pytest | **BLOCKED**: test koruması Docker'ı yasaklıyor; izinli bir yol yok |

Motorlar Windows paketinde değil; canlı motorlar engelli.

## Açık riskler

1. Tespit başarısı bilinmiyor: bağımsız etiketli veri yok.
2. B13 yoğun fiziksel trafikte denenmedi; B14 çözülmedi.
3. Gölge analiz açıkken V1, rc.3 denemesinde %5–19 yavaşladı. Yeniden ölçülmedi.
4. Kaybolan `conn.log` sessiz kalıyor (B18). Telefonda yedi sayfada küçük dokunma hedefi var (B17). İkisi de [iş listesinde](RC2_BACKLOG.md).
5. Ana API ve servisler kendi sürüm numaralarını koruyor (`1.0.0rc2`, `0.1.0`); [kayıtlı karar](VERSION_2_RC1_PLAN.md) gereği rc.4'e çevrilmedi.
