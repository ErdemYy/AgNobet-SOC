# İlk fiziksel ağ kabulü için ön koşullar

**NOT_VERIFIED** — PAR-008 kapsamında fiziksel bağdaştırıcı sorgusu, gerçek yakalama, Npcap yönetimi veya saldırı testi yapılmadı. Bu belge izin vermez. İlk onay yalnız belirli bir bilgisayar ve açıkça izinli ağ üzerinde olağan trafiğin kısa süreli pasif gözlemini kapsamalı.

## Başlatmadan önce

| Kontrol | Kabul için gereken kanıt |
|---|---|
| Kapsam ve sahiplik | Kullanıcının ayrıca vereceği izin, cihaz ve arayüz, zaman aralığı, durdurma sorumlusu, veri saklama ve silme süresi. Yetki türü `own_home_network`, `own_lab_network` veya belgelenmiş `written_permission`. |
| Görünürlük | `capture.py:capture_args` fiziksel yolda promiscuous modu kapatır, IPv4/IPv6 ve yerel adres filtresi kullanır. Aynı LAN'daki diğer iki uç arasındaki trafik, tüm ağ, ARP ve NAT arkasındaki cihaz sayısı kapsanmaz. |
| Sürücü ve uygulama | Ayrı izin sonrasında salt okunur doğrulama. Beklenen dumpcap, çalışan Npcap, AdminOnly denetimli PASS, yönetici bağlamı, hazır adaptör ve yeterli kaynak. Eksikse durun. Kurulum, yetki veya güvenlik ayarı değişikliği ayrı karar gerektirir. |
| Yetkilendirme | Ürün düzeyinde opt-in, oturum sahibi yönetici, doğru origin ve CSRF, bağdaştırıcı ile ağ parmak izine bağlı etkin izin, tek kullanımlık yakalama onayı. Yeniden keşifte `server.py:verify_start` bütün kapıları tekrar sınar. |
| Gizlilik | Fiziksel yolda ham PCAP spool yasak. 128 baytlık kısaltma içeriği tamamen kaldırmaz. Bellekteki veriye erişimi sınırlayın. IP'leri oturuma özel HMAC ile maskeleyin. Adres, DNS içeriği, oturum sırrı, yetki belirteci, SSID ve parmak izini rapora taşımayın. |

`live_network.py:SUPPORTED_CATEGORIES` bugün Private, Public ve DomainAuthenticated kabul eder. Unknown başlangıçta reddedilir. Bazı açıklamalar ve `network_category_not_private` hata adı daha dar kapsam çağrıştırır. Kategori tek başına izin sağlamaz. İlk deneme için sahibinin açıkça izin verdiği özel bir ağ önerilir. Bu fazda kategori politikası değiştirilmedi.

## Sınırlar ve durdurma

- Ağ yetkisi varsayılan beş dakika, en fazla 30 dakika ve bir fiziksel oturumdur. `live_measurement.py` içinde `physical_live_monitoring` üst sınırı 30 dakika ve 2.000.000 pakettir. `Capture` temel varsayılanı 60 saniye ve 100.000 pakettir. Gerçek oturumda verilen daha kısa izin ve geçerli limitler uygulanır. İlk gözlem için planlanan süreyi onayda açıkça yazın.
- 15.000 paket/saniye aşımı durdurur. Akış tablosu ve cihaz listesi ayrı ayrı 256 kayıtla sınırlı. dumpcap Job sınırı 256 MiB. Ek zamanlayıcı süre sonundan beş saniye sonra çalışır.
- Başlatma yalnız mevcut yönetici akışıyla yapılmalı. Başlamadan önce kullanıcı durdurma yolunu ve yetki iptalini görebilmeli. `LabServer.live_guard` yaklaşık saniyede bir oturum ve izin sürekliliğini sınar. `physical_guard` ağ kimliğini, Npcap ve yönetici durumunu yaklaşık on saniyede bir yeniden kontrol eder. Bunlar gerçek zaman garantisi vermez.
- İptal, oturum kapanması, süre sonu, izin uyuşmazlığı, ağ değişimi, koruma arızası veya beklenmedik süreç çıkışında bitiş nedenini kaydedin. İşçinin ve dumpcap'in kapandığını bağımsız doğrulayın. Uzayan durumda kabulü durdurun. Yeni yetki eski oturumu uzatmamalı. İptal denemesi için yeni fiziksel oturum gerekiyorsa yeniden izin alın.

## Kayıt ve kabul kararı

Başlangıç, ara örnek ve kapanış için UTC zamanı, sürüm, maskeli kapsam, izinli süre, gözlenen paket ve yönler, son veri yaşı, ölçülemeyen alanlar, sayaç farkları, sıfırlamalar, kapasite olayları, işleme hataları ve bitiş nedeni kaydedilmeli. RAM ve CPU için izinli ölçüm kaynağını belirtin. Sonucu zaman damgalı, erişimi kısıtlı ve bütünlük özeti bulunan bir kayıtta saklayın. Mevcut kalite özeti geçicidir. Kapanış öncesinde iç uyarlayıcıdan maskeli örnek alma ve saklama yöntemi kararlaştırılmalı.

Bilinmeyen sürücü ve arayüz kaybı null kalmalı. Sessiz aralıkları kesinti kanıtı olmadan kayıp saymayın. Yön eksikliği, bilinmeyen kapsam, güvenilir biçimde sonlanmayan süreç veya bozuk kayıt bağımsız inceleme gerektirir. İlk kabul yalnız yerel görünürlük, güvenli kontrol ve ölçüm sürekliliği içindir. `physical_live_monitoring` otomatik V3 benign ölçümü oluşturmaz. Bunun için ayrı `benign_measurement` amacı ve uygun yetki gerekir. Olağan trafik bağımsız etiket olmadan doğrulanmış benign sayılamaz.

Saldırı sınıfı başarısı için ileride ayrıca onaylanmış izole laboratuvar, iki yönlü ve etiketli referans, bağımsız olay incelemesi ve kesinti analizi gereklidir. Bu çalışma ağ geçidi, mirror port veya katman 2 yakalama kapsamı açmaz.
