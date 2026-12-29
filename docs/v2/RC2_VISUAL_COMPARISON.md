# RC2 Görsel Karşılaştırma

23 Aralık 2026 · **TEST / OFFLINE:** görüntüler kurgulanmış kayıtlardan, gerçek ağ trafiği değil. "Test sürüyor" durumu da taklit edildi. "Önce" rc.1, "sonra" rc.2 paketidir. Nihai görsel kabul kullanıcınındır.

*Toplu inceleme (görüntü yalnız yerelde)*

| Konu | Önce | Sonra |
|---|---|---|
| Komuta Merkezi, izleme sürerken | 1440 (yalnız yerelde) | 1440 (yalnız yerelde) · 1920 (yalnız yerelde) · 390 (yalnız yerelde) |
| Dedektör sağlığı | 1440 (yalnız yerelde) | 1440 (yalnız yerelde) · 820 (yalnız yerelde) · 360 (yalnız yerelde) |
| Beacon kapasitesi | 1440 (yalnız yerelde) | 1440 (yalnız yerelde) · 390 (yalnız yerelde) |
| Canlı sayfa, test sürerken | 390 tam (yalnız yerelde) | 390 tam (yalnız yerelde) · 360 (yalnız yerelde) · 820 (yalnız yerelde) |
| Durdurma | 390 (yalnız yerelde) | Durduruluyor (yalnız yerelde) · Durduruldu (yalnız yerelde) · Reddedildi (yalnız yerelde) · Bağlantı yok (yalnız yerelde) |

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
