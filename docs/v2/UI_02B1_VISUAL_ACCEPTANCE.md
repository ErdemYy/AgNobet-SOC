# UI-02B.1 Görsel İnceleme

22 Aralık 2026 · **Görsel kabul verilmedi.** Bu belge kararı kolaylaştırmak içindir, karar yerine geçmez.

**Tek dosyada önce/sonra:** gorsel-inceleme.png *(görsel yerel arşivde)*. Altı ekran, solda UI-02A, sağda UI-02B.1. İki taraf da gerçek laboratuvar koşusu, 1920x1080.

Tek tek görüntüler: liste *(görsel yerel arşivde)*. Hepsi TEST / LAB; adresler maskeli.

## Gerçek koşuda ne değişti

| Ekran | Önce | Şimdi | Kalan |
|---|---|---|---|
| Komuta Merkezi, etkin | Grafik ilk ekranın altında kalıyordu | Topoloji ve grafik yan yana, bütün kartlar 1920'de ilk ekranda | İki uçla topoloji paneli büyük ölçüde boş |
| Trafik grafiği | 7 saniye tüm genişliğe yayılıyordu | Gerçek 120 saniye, oturum başı işareti, boşluk notu | Kısa oturum grafiğin küçük bir bölümünü doldurur; bilerek böyle |
| Topoloji | Merkez cihazın adı kesiliyordu | Kısa kod, paket ve pay okunuyor | R3 |
| Dedektör sağlığı | "Ölçülmüyor" | "Ayrı tablo", ortak havuz ayrı | R4; beacon doluluğu API'de yok |
| İzleme kapalı | Üç boş panel | Başlatma koşulları ve son oturum | R1; sayfanın altı boş |
| Uygulama kapalı | Aynı hata birçok kartta | Tek uyarı, son okuma saati, "Bilinmiyor" | Sayfanın altı boş |
| Tablet, telefon | — | Taşma yok, durum ilk ekranda | Telefonda sayfa hâlâ uzun (G17) |

R1–R5 [kabul raporunda](UI_02B1_ACCEPTANCE_REPORT.md#bulgular).

## Kullanıcıdan beklenen karar

1. **Kabul:** R1–R5 UI-02B.2'de düzeltilir.
2. **Koşullu kabul:** Hangi bulgunun önce düzeltilmesi gerektiği belirtilir.
3. **Ret:** Değişmesi istenen ekranlar belirtilir.

Öneri: koşullu kabul; R1, R2 ve R4 sürüm geçişinden önce düzeltilsin. Üçü de analistin okuduğu bilgiyi etkiliyor.
