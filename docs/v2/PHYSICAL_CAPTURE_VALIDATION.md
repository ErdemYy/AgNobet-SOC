# LIVE-01 · Fiziksel yakalama ön kontrolü

21 Aralık 2026 · **BLOCKED** · Yalnız salt okunur kontroller

Kullanıcı kendi Windows bilgisayarında, izleme yetkisi bulunan Wi-Fi ağına bağlı tek fiziksel bağdaştırıcıda en fazla 60 saniye doğal trafiği gözlemleme kapsamını onayladı. Ham kayıt, etkin trafik, ağ değiştirme ve otomatik tekrar kapsam dışı. Manuel başlatma aşamasına ulaşılmadı.

| Kontrol | Kanıt | Değerlendirme |
|---|---|---|
| INTEG-02 | ZIP SHA-256 `19e4bd6d2e5916082cc12b8d69992e9ba4479cc4ccba177e515ce6b59db0b52d` | Beklenenle aynı |
| Envanter | Manifest SHA-256 `486fea45f6b2124bcbb99f4389fd2479a4b806cb9ff6ab6ce8784e92728e2aca`. Arşiv, dış kopya ve çıkarılmış manifest eşleşti. | ZIP ve çıkarılmış dizinde 3.482/3.482 dosya doğrulandı. |
| İşletim sistemi | 64 bit Windows NT 10.0.26300.0, yerel fiziksel adaptörlerin durum ve ortam türüne göre sayımı | Bir etkin Native 802.11. Kimlik kaydedilmedi, cihaz seçilmedi. |
| Npcap | Paket içi npcap_preflight.check() salt okunur PASS. 1.89, Running, AdminOnly 1, LoopbackSupport 1, WinPcapCompatible 0 | Sürücü yapılandırması uygun. Sensör çalışması sınanmadı. |
| Wireshark | dumpcap.exe dosya sürümü 5.0.0 ve tshark.exe mevcut | Çalıştırma ve adaptör açma sınanmadı. |
| Windows yetkisi | WindowsPrincipal yönetici rolü false. Paketle aynı Win32 IsUserAnAdmin çağrısı 0. | **administrator_required** |
| Kaynaklar | windows_budget.snapshot ile tek örnekte kullanılabilir RAM ≥ 2 GiB, commit payı ≥ 1 GiB, disk ≥ 512 MiB | Asgari rezervler sağlandı. Tam açılış bütçesi ve yük altındaki performans bilinmiyor. |

## Durdurma kararı

`capture.py:discover` yükseltilmiş süreç olmadan adaptör keşfini reddediyor. `server.py:verify_start` fiziksel başlangıç öncesinde aynı koşulu yeniden denetliyor. Uygulamadaki yönetici rolü Windows süreç yetkisini sağlayamaz. Bu sonuç kod ve işletim sistemi denetiminden gelir. Yakalama isteği gönderilmedi.

Paket kodunda `PhysicalLiveSetting` boş profilde kapalı, `autoStart=false`. Yönetici oturumu, Origin/CSRF, ağ ve adaptörle eşleşen etkin yetki, tek kullanımlık onay ve elle başlatma gerekiyor. Bunlar bu koşuda çalışma zamanında denenmedi. Ağ kimliği, özel ağ kategorisi ve sensör uygunluğu kesinleşmedi.

Fiziksel komutta `-p`, yerel adres filtresi ve süre/paket sınırları var. Varsayılan 60 saniye, izinle verilen süreyle değişebiliyor. Son onaydan önce gerçek `grantedSeconds` değerinin 1–60 arasında olduğu doğrulanmalı. Beş saniye gecikmeli ek zamanlayıcı süreyi uzatma izni vermez. Durdurma ve yetki iptali görülmeden başlanmamalı. `live_guard` ve `physical_guard` denetimleri fiziksel oturumda sınanmadı.

Ön kontrolde ve sonrasında dumpcap süreç sayısı 0. LIVE-01 profili, sunucu, işçi veya yakalama süreci açılmadı. Durdurma, bayat veri sunumu ve zamanında kapanış kabulü ölçülemedi. Güvenlik ayarı değiştirilmedi. Yalnız toplu durumlar kaydedildi.
