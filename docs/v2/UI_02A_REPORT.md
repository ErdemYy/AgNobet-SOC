# UI-02A · Canlı Tespit ve Sensör Sağlığı

22 Aralık 2026. Başlangıç `40f0229`, uygulama `3035060`. Üretim onayı veya görsel kabul değildir.

[Testler](UI_02A_TEST_REPORT.md) · [API](UI_02A_API_CHANGES.md) · [Windows paketi](WINDOWS_UI_02A_RELEASE_CANDIDATE.md) · Görüntüler *(görsel yerel arşivde)*

## Yapılanlar

| Konu | Önce | Şimdi |
|---|---|---|
| Dedektör sağlığı | Arayüzde yoktu | Canlı trafik sayfasında sekiz dedektör: durum, güvenilir pencere, tutulan kayıt, kapasite kaybı, çekimser karar, son geçerli ölçüm. Neden ve kayıp türü satır açılınca görünüyor |
| Komuta Merkezi | Dedektör bilgisi yoktu | Tek satırlık özet; ayrıntıya bağlantı |
| UDP/ICMP ısınması | "Düşük kalite" sayılıyor, nedeni görünmüyordu | "Isınıyor" durumu, gözlenen süre ve açıklama |
| Kapanış sonrası açık olay | Eski "0" kalıyordu | "Bilinmiyor"; sunucu dönünce yeniden okunuyor. Tehdit, sensör ve özet için de aynı |
| "0/3 sensör aktif" | Yakalama sürerken de tek bilgi buydu | Windows yakalama ve kayıtlı Suricata/Zeek sensörleri ayrı satırda |
| SSE | Her bileşen ayrı akış açıyordu | Sekme başına tek akış. 10 saniye gizli kalan sekme bağlantısını bırakıyor |
| HTTP'ye düşme | Akış iki kez denenmeden veri gelmiyordu | Akış reddedilince yoklama hemen başlıyor; metin verinin güncel olduğunu söylüyor |
| Sensör sağlığı | 23 değer tek listede | 6 temel değer; kalanı "Teknik ayrıntılar" altında |

Sunucudaki akış sınırları aynı: toplam 4, oturum başına 2.

## Gösterim kuralları

- Ölçülmeyen değer "Ölçülmüyor", henüz oluşmamış değer "—", okunamayan değer "Bilinmiyor". Hiçbiri sıfır yazılmıyor.
- Beacon dedektörünün kayıt sayısı API'de ölçülmediği için "Ölçülmüyor".
- Kapasite kaybı oturum boyunca görünür kalıyor ve "alarm olmaması tehdit olmadığını göstermez" notunu taşıyor.
- Tek bir dedektör kaydı bile okunamazsa liste eksik gösterilmiyor; tamamı bilinmiyor sayılıyor.
- Sayaçlar tespit doğruluğunu ölçmez; panelde yazıyor.

## Onayın dışına taşan küçük nokta

Onay "düşük kalite gerekçesi" alanı içindi. İstenen ısınma durumu ve son geçerli ölçüm zamanı API'de olmadığından üç gözlem alanı daha eklendi: `warmup`, `lastWindowAt`, `lastReliableWindowAt`. Hiçbir kural bunları okumuyor. Sinyaller, pencere kararları ve eski sayaçlar, DETECT-03A.1'de kabul edilen motorla kapasite baskısı altında da birebir aynı.

## Açık sınırlar

- `live_ids.py` değişti. DETECT-03A.1 normal trafik kabulü (P21) önceki paketi kapsar; UI-02A gerçek yakalamayla denenmedi.
- Kapasite kaybı ekranı için test sürecinde bir tablo sınırı 4.096'dan 4'e indirildi. Gerçek kapasite hakkında bilgi vermez.
- HTTP'ye düşme durumu birim testleriyle doğrulandı; ekran görüntüsü yok.
- Görüntüler Türkçe. İngilizce metinler tip denetimi ve testlerle doğrulandı, ayrı görüntüsü alınmadı.
- Fiziksel tablet ve telefon denenmedi; boyutlar tarayıcıda oluşturuldu.
- Dedektör sürüm numaraları artmadı; motorları dosya özeti ayırıyor.

`USER_VISUAL_ACCEPTED`: kullanıcı kararı. `PRODUCTION_READY`: hayır.
