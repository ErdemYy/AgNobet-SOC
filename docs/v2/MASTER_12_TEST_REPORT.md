# MASTER-12 · Test raporu

27 Aralık 2026 · Trafik kaydı sürerken, yalnız hafif ve çevrimdışı testler çalıştırıldı. En çok iki işlem birlikte kullanıldı. Bütün cihaz verileri uydurmadır.

Aşağıdaki sayılar MASTER-12 anına aittir; sonraki çalışma için [MASTER-12B test sonuçları](MASTER_12B_REPORT.md#test-sonuçları).

## Sonuçlar

| Denetim | Sonuç |
|---|---|
| Arayüz birim testleri (tamamı) | 1148 geçti |
| TypeScript, ESLint (`src`) | Temiz |
| Renk karşıtlığı (`v2_contrast.mjs`) | Bütün çiftler geçti |
| Sunucu: cihaz hafızası, modem çevirici, envanter, tablet bağlantısı, tablet uygulaması, paket kuralları | 262 geçti, 2 atlandı |
| Sunucu: canlı ağ, kullanıcı yönetimi, yetki, kaynak bütünlüğü, tek yakalama | 80 geçti, 3 atlandı |
| Ruff (`ruff_ratchet.py`) | Yeni bulgu yok |
| Android kaynakları, `android-36` ile yalnız derleme | Hata ve uyarı yok; APK yapılmadı |
| Harita, başsız Chromium'da gerçek girdiyle | Tekerlek, sürükleme, iki parmak, klavye, döndürme, hareketi azaltma geçti |
| Taşma: 320, 375, 390, 820, 1180, 1280, 1366, 1440 piksel | Yatay taşma yok |

Tarayıcı denemesi paketlenmiş uygulamayla değil, bileşenleri uydurma cevaplarla gösteren geçici bir sayfayla yapıldı. O sayfa depoda yoktur.

## İstenen durumlar

| Durum | Nerede |
|---|---|
| Hiç cihaz yok; kaynak bilinmiyor; bir cihaz | `devices-view.test`, `test_device_memory` |
| 10, 50, 256 cihaz ekranda; 300 cihaz sunucuda | `devices-view.test`, `test_300_devices_and_the_limit_of_the_memory` |
| Aynı cihaz IPv4 ve IPv6 | `test_ipv4_and_ipv6_are_one_record_and_a_shared_address_too` |
| Değişen IP; eski kayıtlar | `test_network_inventory`, `test_device_memory` |
| Yeni cihaz bildirimi, tekrar etmemesi | İki tarafta da |
| Yetkisiz erişim; kullanıcı değişimi | `test_the_routes_are_for_administrators…`, `test_one_account_never_sees_another`, `devices-view.test` |
| Tablet bağlantısının kopması | `test_tablet_app`, `live-feed.test` |
| Türkçe ve İngilizce | `devices-view.test`, `dictionaries.test`, `test_tablet_app` |
| Klavye ve dokunma | `devices-view.test` ve tarayıcı denemesi |
| Sunucu ile arayüz aynı sözleşmede | Ürün kodunun ürettiği DEMO cevaplar `device-memory.test` içinde okunur |

## Testlerin bulduğu ve düzeltilen hatalar

- `{"all": 1}` bütün kayıtları silebiliyordu; artık yalnız `true` kabul edilir.
- Grup sayısı ile açılan gruptaki sayı farklıydı (ağ geçidi iki kez).
- Yakınken fareyle basınca harita kayıyor, tıklama boşa gidiyordu.
- Tablet döndürülünce yazılan ad kayboluyordu.

## Kayıttan sonraya kalanlar

1. Bütün sunucu testleri (`deploy/professional-live`, tamamı) ve depo geneli testler.
2. `apps/web/e2e-windows` tarayıcı testleri (47631 numaralı kapıyı ister) ve `next build`.
3. Windows paketi ve APK üretimi, temiz kurulum denemesi.
4. Gerçek ağda komşu önbelleği: öğrenme süresi, yeni cihaz bildirimi, gizli adresli telefon.
5. Gerçek bir modem çıktısıyla en az bir sağlayıcı.
6. Gerçek tablet: [liste](MASTER_12_TABLET_REVIEW.md#gerçek-tablet-testi-için-gerekenler).
7. Ekran okuyucuyla elle deneme.
