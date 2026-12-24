# RC2 Görsel Karşılaştırma

23 Aralık 2026 · **TEST / OFFLINE:** görüntüler kurgulanmış kayıtlardan, gerçek ağ trafiği değil. "Test sürüyor" durumu da taklit edildi. "Önce" rc.1, "sonra" rc.2 paketidir. Nihai görsel kabul kullanıcınındır.

Toplu inceleme *(görsel yerel arşivde)*

| Konu | Önce | Sonra |
|---|---|---|
| Komuta Merkezi, izleme sürerken | 1440 *(görsel yerel arşivde)* | 1440 *(görsel yerel arşivde)* · 1920 *(görsel yerel arşivde)* · 390 *(görsel yerel arşivde)* |
| Dedektör sağlığı | 1440 *(görsel yerel arşivde)* | 1440 *(görsel yerel arşivde)* · 820 *(görsel yerel arşivde)* · 360 *(görsel yerel arşivde)* |
| Beacon kapasitesi | 1440 *(görsel yerel arşivde)* | 1440 *(görsel yerel arşivde)* · 390 *(görsel yerel arşivde)* |
| Canlı sayfa, test sürerken | 390 tam *(görsel yerel arşivde)* | 390 tam *(görsel yerel arşivde)* · 360 *(görsel yerel arşivde)* · 820 *(görsel yerel arşivde)* |
| Durdurma | 390 *(görsel yerel arşivde)* | Durduruluyor *(görsel yerel arşivde)* · Durduruldu *(görsel yerel arşivde)* · Reddedildi *(görsel yerel arşivde)* · Bağlantı yok *(görsel yerel arşivde)* |

## Sayfa uzunluğu, test sürerken

Senaryolar bölümü kapalıyken. Kullanıcı testi bu bölümü açarak başlatınca sayfa [uzun kalıyor](RC2_ACCEPTANCE_REPORT.md).

| Genişlik | Önce | Sonra |
|---|---|---|
| 390 | 6.807 px | **4.376 px** |
| 360 | 6.911 px | 4.504 px |
| 820 | 6.852 px | 6.069 px |
| 1440 | 4.648 px | 4.624 px |

rc.1'in gerçek koşusunda 390 genişlikte 7.006 px ölçülmüştü.

"<%0,1" görüntülerde ortak havuzda görünür. Beacon satırında aynı gösterim, API yanıtı değiştirilerek ayrıca denetlendi: 0 kayıt "%0", 1 kayıt "<%0,1".
