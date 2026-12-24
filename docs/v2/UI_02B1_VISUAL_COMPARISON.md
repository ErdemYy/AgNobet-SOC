# UI-02B.1 Görsel Karşılaştırma

22 Aralık 2026 · Bulgular: [UI-02A incelemesi](UI_02A_VISUAL_REVIEW.md) · Görüntüler: önce ve sonra *(görsel yerel arşivde)* · **Görsel kabul kullanıcıda**

14 bulgu kapandı, ikisi (G16, G17) kısmen kapandı, biri (G14, sürüm) yalnız planlandı.

Doğrulama: **B** birim testi · **G** iki paketin aynı kurguyla görüntüsü · **D** görüntü aracının yerleşim denetimi

| # | Önce | Şimdi | Doğrulama | Kalan sınır |
|---|---|---|---|---|
| G1 | 5 saniyelik veri "120 sn" ekseninin tamamına yayılıyordu | Eksen her zaman 120 saniye. Oturumdan önceki bölüm boş, "Oturum başı" işaretli. İki sayfa aynı bileşeni kullanıyor | B, G | 120 saniye API'nin sınırı; daha uzun geçmiş yok |
| G2 | Saat etiketleri panelden taşıyordu | Etiketler grafik ızgarasının kendi satırında | D: 8 boyutta taşma 0 | — |
| G3 | Bütün adlar "IPv4 peer ·…" | Kısa kod önde (`b5fe9553`). Seçince sınıf, paket, bağlantı ve pay | D: denetimin gördüğü kesilen metin 0 (önce 29 görüntüde vardı), B | Gerçek cihaz adı ölçülmüyor |
| G4 | Yerel, özel ağ ve loopback aynı simge | Bu bilgisayar, yerel ağ, internet, çoklu yayın, loopback ve bilinmeyen ayrı; uçlar gruplu | B, G | Cihaz türü bilinmiyor ve yazılmıyor |
| G5 | Süs olan yeşil nokta "sağlıklı" okunuyordu | Topolojide nokta yok | G | — |
| G6 | Bütün çizgiler aynı | Kalınlık paket payına göre dört kademe; sayı ve yüzde satırda | B, G | API en yoğun 10 çifti verir; pay bunların içindedir |
| G7 | İki büyük boş panel | Tek bant: başlatma koşulları ve son oturum. Tehditler ve olaylar yukarıda | B, G | Uygulama yeniden açılınca son oturum bilgisi yok |
| G8 | Aynı hata altı yerde | Tek uyarı ve son okuma saati; kartlarda yalnız "Bilinmiyor". HTTP yedeği ayrı ve kırmızı değil | B, G | — |
| G9 | Ortak ve özel kapasite karışıyordu | "Ortak havuz" ve "Ayrı tablo" ayrı. Kayıp metni hangi sınırın dolduğunu söylüyor | B, G | Beacon tablosunun doluluğu API'de yok ([öneri](UI_02B2_API_PROPOSAL.md)) |
| G10 | "AI analizi" neyin kapalı olduğunu anlatıyordu | "Öncelikli inceleme", "Kural tabanlı" etiketiyle en önemli sinyal | B, G | Gerçek yapay zekâ değerlendirmesi yok |
| G11 | Bir kaynağa üç ad | Tek sözlük, TR ve EN. Lab oturumu artık "Canlı" diye geçmiyor | B, G | API değerleri aynı |
| G12 | Alarm paneli lab sırasında "Canlı" sekmesinde | Yakalanan kaynağın sekmesi açılıyor; kullanıcının seçimi korunuyor | B, G | — |
| G13 | Paket sütunu kesiliyordu | Tablo sabit genişlikte, kısa kodlarla sığıyor | D | Gerçek koşuda "Kaynak → hedef" adı kesildi ([R2](UI_02B1_ACCEPTANCE_REPORT.md#bulgular)) |
| G14 | "Sürüm 1.6.0" | **Değişmedi.** Tek yerde değiştirmek yanlış olurdu | — | [Geçiş planı](VERSION_2_RC1_PLAN.md) |
| G15 | "PHYSICAL · BLOCKED", "OFFLINE REPLAY", ham dedektör adları | Türkçe karşılıkları. `distributed_dos_candidate` → "Dağıtık DoS adayı" | B, G | Teknik kimlik yalnız ayrıntıda; araştırma ekranlarında bazı terimler İngilizce |
| G16 | Canlı sayfa uzun, gezinme yok | Sabit bölüm bağlantıları. İzleme kapalıyken 4.405 → 3.323 piksel, etkinken 5.968 → 5.389 | D | Etkinken sayfa hâlâ uzun |
| G17 | Telefonda trafik önde, izleme durumu sonda | İlk ekranda izleme, tehdit, olay ve dedektör sağlığı | G | Sayfa kısalmadı: 2.052 → 2.235 piksel. Topoloji 2 yerine 6 ucu okunur gösteriyor |

## İnceleme sırasında bulunup düzeltilenler

- Canlı sayfa, bağlantı kesikken "İzleme kapalı" diyordu. Artık "Bilinmiyor".
- İngilizce yan menü sağdan taşıyordu. Menü İngilizcede biraz daha geniş; adlar tek satırda ve tam.
- Dar masaüstünde yan menüdeki kullanıcı adı kesiliyordu. Artık alt satıra geçiyor.
- Son olaylarda uzun başlık yalnız "…" kalıyordu; telefonda saat kesiliyordu.
- Merkez cihazın alarmı bütün çizgileri kırmızı yapıyordu. Artık yalnız kaynağı işaretliyor.
