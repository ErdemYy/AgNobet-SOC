# MASTER-12 · Tablet incelemesi

27 Aralık 2026 · Kod okundu ve düzeltildi. **Gerçek tablet ve Tailscale ile denenmedi**, APK üretilmedi.

## Bulunanlar

| # | Sorun | Sonuç | Durum |
|---|---|---|---|
| 1 | Eşleştirme sürerken başka uygulamaya geçmek cevabı düşürüyordu | Düğme "Bağlanıyor…" yazısında kilitli kalıyordu | Düzeltildi: eşleştirmenin kendi sırası var |
| 2 | Android, arka planda tarayıcı sürecini kapatırsa cevap verilmiyordu | Uygulama çökerdi | Düzeltildi: bekleme ekranına döner |
| 3 | Uzun aradan dönünce eski sayfa denetlenmeden görünüyordu | Eski veri güncel sanılabilirdi | Düzeltildi: 60 saniyeden uzun arada sayfa örtülür, bilgisayar cevap verince açılır; yazılanlar korunur |
| 4 | İlk kayıptan sonraki soru 10 saniye bekliyordu | Kopma geç anlaşılıyordu | Düzeltildi: 4 saniye |
| 5 | Klavye, tema veya yoğunluk değişince ekran baştan kuruluyordu; yer saklanmıyordu | Ana sayfaya dönülüyordu | Düzeltildi |
| 6 | Uygulamanın kendi ekranları yalnız Türkçeydi | İngilizce tablette anlaşılmaz | Düzeltildi: `Words.java`, tabletin dilini izler |
| 7 | Donmuş sayfa geri gelince canlı veri eski görüntüyü taşıyordu (`live-feed.ts`) | Eski sayılar güncel görünürdü | Düzeltildi: 10 saniyeden eskiyse atılır, yeniden okunur |

## İncelenip yeterli bulunanlar

- **Oturum:** Kullanıldıkça uzar; açık akışlar 30 saniyede bir yeniden denetlenir. 90 gün kullanılmayan tablet düşer.
- **Geçersiz kod:** Kısa kod, yanlış rakam, süresi dolmuş kod, farklı hesap ve ulaşılamayan bilgisayar ayrı cümlelerle söylenir; ham hata kodu yoktur.
- **Kaldırılan tablet:** Bağlantı hemen kesilir ve yeni kod istenir.
- **Sertifika:** Kimlik değişmişse çerez gönderilmeden bağlantı reddedilir.
- **Dokunma alanları:** Cihaz ekranında dokunmatik cihazlarda en az 44 piksel.
- **Dikey ve yatay:** 820×1180 ve 1180×820 boyutlarında taşma yok (tarayıcıda, uydurma veriyle).

## Yetki

Tabletin yetkisi genişlemedi: Android izinleri yine iki tanedir (ağ, ağ durumu). Yeni rotalarda tablet cihazları görebilir, ad ve not yazabilir, "Gördüm" diyebilir. Hafızayı açma, durdurma ve silme yalnız bilgisayardadır; sunucu bunu ayrıca denetler.

## Bilinen eksik

Bilgisayar bütün tabletleri birlikte kaldırır; tek tableti kaldırma yoktur. Bu çalışmada değiştirilmedi.

## Gerçek tablet testi için gerekenler

1. Trafik kaydının bitmiş olması.
2. Bu dalın birleştirilip hem Windows paketinin hem APK'nın yeniden üretilmesi.
3. Tablette ve bilgisayarda aynı hesapla açık Tailscale.
4. Sırasıyla: ekleme; ekleme sırasında Tailscale'e geçip dönme; 2 dakika arka plan; uçak modu ve geri dönüş; AğNöbet'i kapatıp açma; tableti kaldırma; döndürme; İngilizce tablet dili; ekran okuyucu; haritada iki parmak.
