# LIVE-01R2 · 21 Aralık 2026

**PENDING_USER_CONFIRMATION · 0 fiziksel oturum · 0 saniye.** Windows tek etkin fiziksel Wi-Fi için iki sorguda da Private bildirdi. Ürün aynı kategoriyi doğruladı. [LIVE-01](LIVE_01_REPORT.md) ve [LIVE-01R](LIVE_01R_REPORT.md) engelleri bu koşuda görülmedi.

Başlangıç `integration/v2` · `78469b2e0f39a53a76aee234973f069235c648b7` · temiz çalışma ağacı.

## Ön kontrol

| Alan | Gözlem |
|---|---|
| INTEG-02 | ZIP ve manifest SHA-256 önceki doğrulamayla eşleşti. Üç manifest aynı. Arşiv ve çıkarılmış pakette 3.482/3.482 dosya doğrulandı. |
| Windows | Yönetici rolü etkin, IsUserAnAdmin 1. Üç güvenlik duvarı profili açık. Ayar değiştirilmedi. |
| Npcap ve Wireshark | Paket denetimi PASS. 1.89 Running, AdminOnly 1, LoopbackSupport 1, WinPcapCompatible 0. dumpcap 5.0.0 ve tshark mevcut. |
| Kaynaklar | Açılış bütçesi geçti. Ön kontrolde sistem CPU %11,58 ve kullanılabilir RAM 5.208.637.440 bayt. |
| Ürün | Gömülü başlatıcı, ayrı profil, secure_profile değerlendirmesi secure. Web ve API yalnız loopback üzerinde. Yönetici girişi başarılı. Eksik CSRF ve yanlış Origin ayrı ayrı HTTP 403. Geçerli istekle keşif başarılı. |
| Sensör | Tek fiziksel adaptör hazır, ağ etiketi mevcut. Otomatik başlatma kapalı. Durdur düğmesi boşta görünür ve devre dışı. |

## Arayüz ve kapanış

11:44:30–11:46:52 UTC arasında Komuta Merkezi 140, Canlı Trafik 139 SSE güncellemesi aldı. Tümü idle durumundaydı. İki sayfada yakalanan JavaScript hatası 0. Anonim sensör ekranı *(görsel yerel arşivde)* fiziksel izleme ayarı kapalıyken alındı.

Yönetici kapanış isteği HTTP 204, başlatıcı çıkış kodu 0. 47631 ve 47632 üzerinde dinleyici kalmadı. Önce ve sonra dumpcap süreç sayısı 0. Profilde PCAP bulunmadı. Geçici profil ve ölçüm dosyaları silindi.

## Bekleyen kabul

Ürün iki eksik koşul bildirdi. Fiziksel izleme etkinleştirilmemişti ve ağ yetkisi oluşturulmamıştı. Kullanıcının genel kapsam izni mevcut. Yetki dayanağı, ağ sahipliği veya yöneticiliği, diğer kullanıcıların bilgilendirilmesi ve [kayıt planı](LIVE_01_ACCEPTANCE_CARD.md) için yanıt bekleniyor. Ürün beyanları kullanıcı adına işaretlenmedi. Tek kullanımlık izin oluşturulmadı ve son başlatma onayı alınmadı.

Yeni oturumda ön kontroller tekrarlanmalı. Durdurma ve iptal yolları gösterilmeli. Son manuel onaydan sonra tek kullanımlık izin en fazla bir dakika olmalı. Gerçek trafik, yönler, kayıp, canlı SSE sürekliliği, topoloji, yük altında performans, yakalama gizliliği ve işçi kapanışı doğrulanmadı. Model etkinleştirilmedi, saldırı testi yapılmadı, üretim onayı verilmedi.

[Anonim ölçümler ve durumlar](LIVE_01R2_METRICS.json) · SHA-256 `a603486342d1f76402fa212b6ef8d0e46c5c005e54ec702a783a980c2ea985f2`
