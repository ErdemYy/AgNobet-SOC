# LIVE-03 · Arayüz doğrulaması

Gerçek oturumda ekran değerleri aynı andaki API verisiyle karşılaştırıldı.

| Konu | Sonuç |
|---|---|
| Komuta Merkezi göstergeleri | **Eşit**, 3/3 okuma |
| Ağ topolojisi: paket, pay, çizgi kalınlığı | **Eşit**, 3/3 okuma |
| Dedektör tablosu | **Eşit**, 4/4 okuma |
| İki sayfanın aynı durumu göstermesi | 205 saniyede uyuşmazlık yok |
| Grafik saati ve 120 saniyelik eksen | **Doğru**; LIVE-01R2'deki saat hatası görülmedi |
| Grafik çizgisi | İlk okumada birebir. Sonraki ikisinde kısmen (aşağıda) |
| Sensör sağlığı | "Kısmi" ve "Ölçülmüyor" doğru gösterildi |
| Öncelikli inceleme | Boş; yalnız kritik ve yüksek sinyali gösterir, alarm orta |
| Alarm ekranı | 1 alarm, API ile aynı |
| SSE kesilince HTTP | 0,5 saniyede HTTP'ye geçti, 15 saniyede SSE'ye döndü |
| Durdurma metinleri | "Durduruluyor…" sonra "Durduruldu." |
| Telefon boyutu (390×844) | Durdur hep görünür; canlı sayfa 5.257 px |
| Sayfa hatası / dış istek | 0 / 0 |

**Grafik çizgisi:** Trafik artınca ölçek 10.000'e çıktı. Çizim koordinatı bu ölçekte yaklaşık ±2,5 paket yuvarlanıyor, birebir karşılaştırma ise yuvarlamayı kabul etmiyor. Anlık değer ve saat eşitti; 11:22 görüntüsünün biçimi API serisiyle uyumlu (119 noktanın 99'u piksel payı içinde). Son iki okuma için **birebir eşitlik doğrulanmadı**.

**Alarmın Komuta Merkezi'ne gelişi:** Alarm 11:21:00'de oluştu. 11:21:16 dolayındaki telefon görüntüsünde "Açık olay" hâlâ 0, canlı sayfada alarm 1'di; sonraki okumada 1 oldu. Gecikme ölçülmedi.

## Bulgular

| # | Bulgu |
|---|---|
| B11 | "Gözlemlenen cihaz: 256" ve "Ağdaki cihazlar" internet uçlarını cihaz gibi sunuyor. 256 ayrıca tablo sınırı; sayının dolduğu belirtilmiyor |
| B12 | Grafikte eksik saniye yokken "Boşluk: o saniye için kayıt yok" notu çıkıyor |

Öneriler [iş listesinde](RC2_BACKLOG.md). Ürün kodu değişmedi.

## Görüntüler

Toplu *(görsel yerel arşivde)* · komuta-merkezi *(görsel yerel arşivde)* · trafik-grafigi *(görsel yerel arşivde)* · ag-topolojisi *(görsel yerel arşivde)* · canli-trafik *(görsel yerel arşivde)* · dedektor-sagligi *(görsel yerel arşivde)* · udp-icmp-isinma *(görsel yerel arşivde)* · sensor-sagligi *(görsel yerel arşivde)* · oncelikli-inceleme *(görsel yerel arşivde)* · alarm-durumu *(görsel yerel arşivde)* · durduruluyor *(görsel yerel arşivde)* · durduruldu *(görsel yerel arşivde)* · sonra-komuta-merkezi *(görsel yerel arşivde)* · sonra-canli-trafik *(görsel yerel arşivde)* · telefon-komuta-merkezi *(görsel yerel arşivde)* · telefon-canli-trafik *(görsel yerel arşivde)*
