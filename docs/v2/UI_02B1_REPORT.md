# UI-02B.1 Sonuç Raporu

22 Aralık 2026 · Başlangıç `fff24c5` · Uygulama `bde3fab` · **Teknik teslim tamam; görsel kabul kullanıcıda**

Arayüz üç soruyu ilk satırda yanıtlıyor: izleme çalışıyor mu, tehdit var mı, açık olay var mı? 17 bulgunun 14'ü kapandı, ikisi kısmen kapandı, sürüm değişikliği planlandı. Tespit motoru, eşikler ve alarm politikası değişmedi.

[Önce ve sonra](UI_02B1_VISUAL_COMPARISON.md) · [Testler](UI_02B1_TEST_REPORT.md) · [Ekran boyutları](UI_02B1_RESPONSIVE_REPORT.md) · Görüntüler *(görsel yerel arşivde)*

## Ne değişti

- **Komuta Merkezi:** İzleme, tehdit ve olay önde ve büyük; trafik hızı ve cihaz sayısı ikinci sırada. Trafik grafiği topolojinin yanına geldi. Suricata/Zeek kaydı sayfa sonunda tek satır.
- **Trafik grafiği:** Sabit 120 saniye. Oturum başı işaretli, boşlukta çizgi yok. Fare, dokunma ve ok tuşlarıyla saniye okunuyor; tablo görünümü var.
- **Topoloji:** Maskeli kısa kodlar, yerel ağ ve internet grupları, paket payına göre çizgi kalınlığı. Seçilen uç turkuaz, alarm kaynağı kırmızı. Cihaz türü tahmin edilmiyor.
- **Dedektör sağlığı:** Ortak havuz ile dedektörün kendi sınırı ayrı. Kayıp olunca hangisinin dolduğu yazıyor.
- **Kaynak adları:** Canlı ağ, İzole laboratuvar, Çevrimdışı kayıt, Simülasyon, Türetilmiş veri. API değerleri aynı.
- **İzleme kapalı:** Başlatma koşulları ve son oturum özeti; boş paneller kalktı.
- **Bağlantı kesik:** Tek uyarı ve son okuma saati. HTTP yedeği ayrı bir bilgi olarak görünüyor.
- **Öncelikli inceleme:** Eski "AI analizi" kartı. Kural tabanlı olduğu yazıyor. AI Analisti menüsü ve araştırma ekranları yerinde.
- **Canlı trafik sayfası:** Sabit bölüm bağlantıları, kısalan bağlantı tablosu, okunur dedektör ve alarm adları.

## Windows adayı

| | |
|---|---|
| Paket | `%USERPROFILE%\Documents\AgNobet-kits\UI-02B1\delivery\Agnobet-UI-02B1-Windows.zip` |
| SHA-256 | `552b89d2f0944e88ead958f9adb7b4813d65408dc2e2548b30af65a6386f3b56` |
| Manifest SHA-256 | `27638fd11de4a392907dd80eb762d864d3f8b4b9a0aaa37b79bf37e69435ce91` |
| Sürüm | `1.6.0` ([geçiş planı](VERSION_2_RC1_PLAN.md)) |

## Kalan sınırlar

- Görüntüler kurgulanmış veriyle alındı. Yeni arayüz gerçek yakalamayla **denenmedi**.
- Beacon tablosunun doluluğu, gelen/giden ayrımı ve boşluğun nedeni API'de yok.
- Uygulama yeniden açılınca son oturum özeti kaybolur.
- Telefonda ve etkin izlemede canlı sayfa hâlâ uzun.

## Durumlar

DETECT-02B **NOT_READY** · LIVE-03 **NOT_READY** · ML **BLOCKED** · üretim onayı yok

## Kullanıcı kararları

1. Görsel kabul.
2. Bu paketle kısa normal loopback kabulü.
3. Beacon doluluğu alanı ([öneri](UI_02B2_API_PROPOSAL.md)).
4. `2.0.0-rc.1` geçişinin zamanı.
