# LIVE-01R2 · Fiziksel gözlem sonucu

**Kısmi doğrulama · 21 Aralık 2026.** İkinci denemede tek fiziksel Wi-Fi üzerinde iki yönde yerel trafik görüldü. 30,1 saniyede **7.379 paket ve 5.803.820 bayt** işlendi. Durdurma ve izin iptali doğrulandı. Sürücü kaybı bilinmiyor. Komuta Merkezi grafik saati hatalı.

`integration/v2` · kaynak `c62ea77c5d1759431158229f61b5be92fedfe120`. [LIVE-01](LIVE_01_REPORT.md), [LIVE-01R](LIVE_01R_REPORT.md) ve [LIVE-01R2 ön kontrolü](LIVE_01R2_REPORT.md) tarihsel kayıtlardır.

## Kapsam ve izin

Kullanıcı kendi bilgisayarı ve güvendiği ağ üzerindeki yetkisini, diğer kullanıcıları bilgilendirdiğini veya tek kullanıcı olduğunu, geçici profilin silinmesini ve anonim kanıtları onayladı. Sohbetteki ev ağı onayına dayanarak `own_home_network` seçildi. Gözlemi kullanıcı onayladı, durdurmayı yerel doğrulama betiği yönetti. Her deneme ayrı manuel onay, ayrı korumalı profil ve tek kullanımlık izinle yapıldı.

INTEG-02 ZIP, üç manifest ve 3.482 dosyanın arşiv ve disk özetleri eşleşti. Windows yönetici bağlamı, tek etkin Native 802.11, Private, Npcap 1.89 Running ve AdminOnly 1 doğrulandı. Güvenlik duvarı profilleri etkin kaldı. Kaynak bütçesi geçti. Ürün yönetici oturumu açtı. Eksik CSRF ve yanlış Origin isteklerinin ikisi de 403 döndürdü. Otomatik başlatma kapalıydı. Ürün yeniden keşifte ağ ve adaptör eşleşmesini, fiziksel izleme ayarını ve yetkiyi denetledi. Durdurma ve iptal düğmeleri kontrol edildi.

Yalnız `physical_live_monitoring`, yerel IPv4/IPv6 filtresi, promiscuous kapalı, 128 bayt kesit ve bellekte işleme kullanıldı. Kesit kısaltması içeriğin belleğe hiç gelmediği anlamına gelmez. Adresler ürünün oturuma özel HMAC etiketleriyle işlendi. Raporda adres ve etiket yok. LAB, replay ve araştırma verileri katılmadı. Tarama, saldırı, müdahale ve model etkinleştirme yapılmadı.

## Ayrı denemeler

1. **12:02:30 UTC · erken duruş.** Geçici doğrulama betiği normal `starting` aşamasını bitiş saydı ve 0,1 saniyede durdurdu. 0 paket işlendi. Bu sonuç ağ sessizliği kanıtı değildir. İzinler iptal edildi ve profil silindi. [İlk kayıt](LIVE_01R2_ATTEMPT_01.json) · Kapanış *(görsel yerel arşivde)*.
2. **12:05:13.138–12:05:43.252 UTC · planlı duruş.** Kullanıcı yeni bir denemeyi ayrıca onayladı. Geçici betik başlangıcı en çok beş saniye bekleyecek şekilde düzeltildi. Yedi durum geçişi kontrol edildi. Ürün kodu değişmedi. Tek kullanımlık izin 12:05:09.144 UTC'de oluşturuldu ve 59 saniye verildi. Ek zamanlayıcı izin sonundan dokuz saniye önce durdurmaya ayarlandı. Planlı durdurma daha erken gerçekleşti. Aşağıdaki ölçümler yalnız ikinci denemeye aittir.

## Trafik ve ölçüm kalitesi

| Ölçüm | Sonuç |
|---|---|
| Kaynak | `live` · fiziksel yerel trafik · gelen ve giden yönler görüldü |
| Protokol | TCP 7.259, UDP 120. Toplam 7.379 |
| Ortalama | 245,04 paket/sn ve 192.731 bayt/sn. Payda başlangıç ile kayıtlı bitiş arasındaki 30,113622 saniye |
| Tepe | Saniyelik seride 986 paket/sn. 15.000 sınırının altında |
| Kapanış öncesi | 24 maskeli uç nokta, 70 etkin bağlantı, listelenen 10 çift, arayüzde en çok 5 topoloji düğmesi. Tüm LAN'ın cihaz sayısı çıkarılamaz. |
| Sensör | 41 HTTP okumasında 23 farklı kalite zamanı. İlk 4 okumada bilinmiyor, 37 okumada kısmi. Son veri yaşı en çok 1,335 sn. Kalite örnekleri arasında en çok 4,429 sn. |
| İşleme | Ayrıştırma hatası, IDS hatası, IDS kapasite olayı ve cihaz tahliyesi 0. Sayaç sıfırlaması veya sağlayıcı hatası görülmedi. |
| Kayıp | Çekirdek, arayüz, kuyruk, özellik kapasitesi ve akış tablosu tahliyeleri ölçülmedi. Kayıp oranı null. |
| Algılama | Ürün 13 dedektör tanımı bildirdi. Görünen canlı olay 0. Dedektör başarımı veya trafiğin zararsız olduğu doğrulanmadı. |

| UTC | Aşama | Paket | Önceki tablo satırına göre artış | Bayt |
|---|---|---:|---:|---:|
| 12:05:13.207 | Başlıyor | 0 | — | 0 |
| 12:05:27.855 | Çalışıyor | 6.836 | 6.836 | 5.632.147 |
| 12:05:43.234 | Durdurma öncesi | 7.379 | 543 | 5.803.820 |

Protokoller ve saniyelik seri kapanış toplamlarıyla eşleşti. Seride 27. saniye için satır yok. Bu tek başına kesinti veya kayıp göstermez.

## Arayüz ve performans

İki sayfanın her birinde SSE üzerinden 1 başlangıç, 28 çalışma ve 4 kapanış güncellemesi görüldü. En uzun aralık Canlı Trafik'te 1,847 sn, Komuta Merkezi'nde 1,845 sn. Her ikisinde de son sayaç 7.379 oldu. Canlı Trafik paket göstergesinde 28 farklı değer okundu. Sayfa hatası görülmedi. HTTP anlık görüntü medyanı 10 ms, en yüksek 784 ms. Ekrana çizim gecikmesi ayrıca ölçülmedi.

**Grafik saati hatası.** Trafik grafiğinde *(görsel yerel arşivde)* 00:31 civarı etiketler varken sensör *(görsel yerel arşivde)* yerel saati 15:05 olarak gösteriyor. [Yakalama serisi](../../deploy/professional-live/capture.py) monoton saniye üretiyor. [Grafik](../../apps/web/src/components/command-center/panels.tsx) bu değeri Unix zamanı gibi biçimlendiriyor. Rapor UTC oturum kayıtlarını kullanır.

Windows'ta psutil ile başlatıcı ve altındaki Python, Node ve dumpcap süreçleri yaklaşık 0,46 sn aralıkla örneklendi. Tarayıcı hariç 65 örnekte mantıksal işlemci sayısına bölünmüş CPU ortalaması %0,597, tepe %2,514. Toplam çalışma kümesi ortalama 146,12 MiB, tepe 149,12 MiB. Paylaşılan bellek birden fazla sayılabilir.

## Kapanış ve gizlilik

12:05:43.234 UTC'de ürünün durdurma yolu çağrıldı. Ürün `user_stopped` kaydetti. Arayüz sonlandı durumuna geçti ve durdurma düğmesi devre dışı kaldı. 65 süreç örneğinde birer dumpcap, sonraki 7 örnekte sıfır görüldü. Oturum bitiş kaydı, durmuş durum ve başlatıcı çıkışı doğrulandı. İşçi iş parçacığı ayrı kimlikle ölçülmedi.

Yakalama izni ve ağ yetkisi iptal edildi. Fiziksel izleme kapatıldı. Yönetici kapanışı 204, başlatıcı çıkışı 0. 47631 ve 47632 üzerinde dinleyici ve sistemde dumpcap kalmadı. Ham kayıt kapalıydı, geçici profillerde PCAP bulunmadı. İki profil de silindi. Görüntüler kimlik içermeyen panellerden alındı, topoloji etiketleri kapatıldı.

| Karar | Durum |
|---|---|
| LIVE_CAPTURE_STATUS / REAL_NETWORK_STATUS | VERIFIED_LOCAL_SCOPE |
| SENSOR_STATUS / TELEMETRY_STATUS | PARTIAL · ölçülmeyen kayıp sayaçları |
| FRONTEND_LIVE_STATUS | PARTIAL · güncelleme doğrulandı, grafik saati hatalı |
| PRIVACY_STATUS | PASS_OBSERVED_SCOPE |
| ATTACK_VALIDATION_STATUS / ML_ACTIVATION_STATUS | NOT_TESTED / BLOCKED |
| PRODUCTION_STATUS / USER_VISUAL_ACCEPTED | NOT_APPROVED / kullanıcı kararı bekleniyor |

## Anonim kanıtlar

Canlı özet *(görsel yerel arşivde)* · Protokoller *(görsel yerel arşivde)* · Topoloji *(görsel yerel arşivde)* · Tehditler *(görsel yerel arşivde)* · Kapanış *(görsel yerel arşivde)*. Canlı görüntüler ara örneklerdir.

- [Deneme 1](LIVE_01R2_ATTEMPT_01.json) SHA-256 `bd75a76fafa91ceb963ecd15ecd0cae8f82bc098b96e0b884db77a67ca873364`
- Deneme 2 *(yerel arşivde)* SHA-256 `8041c127788b59bd681e3bc8521240c19182ba0422e819f4866a3f7fa79f24fc`
