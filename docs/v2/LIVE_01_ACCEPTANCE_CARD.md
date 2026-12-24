# LIVE-01 · İlk pasif gözlem için kullanıcı kabul kartı

**BEKLEMEDE · NOT_VERIFIED** — Bu kart izin vermez. Boş alan, kapsam değişikliği veya doğrulanamayan ön koşul varsa başlatmayın. INTEG-02 sırasında fiziksel oturum açılmadı.

## Kullanıcının dolduracağı kapsam

| Alan | Onaylanan değer |
|---|---|
| Cihaz, sahibi ve izinli ağın maskeli kodları | … |
| Yetki dayanağı ve izin kaydı | own_home_network / own_lab_network / written_permission … |
| Tek yerel fiziksel bağdaştırıcının maskeli kodu | … |
| Paket SHA-256, gözlemci ve durdurma sorumlusu | … |
| UTC başlangıç ve kesin bitiş, süre (1–60 saniye) | … |
| Kısıtlı kayıt konumu, erişebilecek kişi, silme tarihi ve sorumlusu | … |
| Maskeleme yöntemi, izinli CPU/RAM ölçüm kaynağı | … |

**Açık onay** — “Yukarıda belirttiğim cihaz, ağ ve tek bağdaştırıcıda yalnız olağan yerel trafiğin belirtilen süre boyunca bir kez pasif gözlenmesini ve belirtilen sınırlı kaydı onaylıyorum.” Kullanıcı adı veya onay referansı … · UTC … · imza …

## Başlatma kontrolü

- [ ] Yetkili kişi kapsamı ve süreyi ayrıca onayladı. Ürün opt-in, yönetici oturumu, Origin ve CSRF geçerli. Güncel ağ parmak izi ve adaptör izni eşleşiyor. Tek kullanımlık onay geçerli. Başlatma anında tüm kapılar yeniden doğrulanıyor.
- [ ] İzin sonrasında salt okunur kontrolde beklenen dumpcap, çalışan Npcap, AdminOnly PASS, yönetici bağlamı, hazır sensör, yeterli CPU/RAM/disk doğrulandı. Ayar değiştirmeyin. Otomatik başlatma ve müdahale kapalı.
- [ ] Amaç yalnız `physical_live_monitoring`. Promiscuous kapalı, IPv4/IPv6 yerel adres filtresi etkin. Tüm LAN, üçüncü taraflar, saldırı üretimi, tarama, replay ve model işlemleri kapsam dışı.
- [ ] Süre sınırı gerçekten uygulanabiliyor. En kısa izin, **60 saniye** veya ürünün daha erken sınırı geçerli. Bağımsız zamanlayıcı ve elle durdurma hazır. Durdurma ve izin iptali yolları görünür.
- [ ] Ham PCAP ve dışa aktarım kapalı. 128 bayt kısaltma içeriği tamamen gizlemez. Bellek erişimi kısıtlı. Yerel günlükler ve ürün kayıtları dahil saklama ve zamanında silme uygulanabiliyor. Raporda yalnız maskeli özet tutulacak. IP için oturuma özel HMAC kullanın. Adres, SSID, DNS içeriği, yük, parmak izi, sır ve belirteç kaydetmeyin.

## Ölçüm ve durdurma

Başlangıç, ara örnek ve kapanış öncesinde aynı oturumun UTC zamanı, kaynak ve aşaması, sensör sağlığı, son veri yaşı, yönler, paket sayısı ve farkları, sıfırlama, kapsam uyarıları, işlem hataları, kapasite sayaçları, CPU/RAM ve ölçülemeyen alanlarını kaydedin. Oturum bittikten sonra kapanış nedeni ve saatini ekleyin. DEMO, LAB, REPLAY ve araştırma verilerini ayırın.

**Hemen durdurun** — Kullanıcı talebi, süre sonu, izin veya oturum kaybı, ağ/adaptör değişimi, sensör ya da koruma arızası, bayat örnek (çalışırken 5 saniyeyi aşması), beklenmeyen veri kaydı, kaynak baskısı, 15.000 paket/s aşımı veya beklenmedik süreç çıkışı. Üründen durdurun, izni iptal edin, işçi ve dumpcap kapanışını bağımsız doğrulayın. Süre aşımı veya kapanış belirsizliğinde kabul vermeyin. Yeniden deneme yeni onay gerektirir.

| Karar | Gerekli kanıt |
|---|---|
| Sınırlı kabul | Doğru kaynak, iki yön görünür, taze ve sıralı örnekler, tutarlı sayaçlar, açıklanmayan kayıp veya hata yok, süre içinde denetimli kapanış ve maskeli kayıt bütünlüğü doğrulanmış. |
| Belirsiz | Sessizlik, eksik yön, kesinti, sıfırlama, pozitif kayıp veya belirsiz kapsam ayrı incelenir. Sessizlik tek başına kayıp göstermez. |
| Ret | Kapsam, izin, gizlilik, kayıt bütünlüğü veya durdurma güvencesi ihlali. |

Ölçülmeyen `kernelDropped` ve `interfaceDropped` **null** kalır. Gözlenebilen kaybı aynı oturumun sayaç farklarıyla raporlayın. Payda veya kapsam bilinmiyorsa oran vermeyin. Uygulama tahliyelerini ve kapasite sınırlarını sürücü kaybına eklemeyin. Bilinmeyen kayıp için kayıpsızlık kabulü verilemez.

Sonuç … · bitiş nedeni … · kayıt SHA-256 … · silme teyidi … · kullanıcı kararı ve UTC …

Bu karar yalnız yerel görünürlük, süreklilik ve güvenli kontrolü kapsar. V3 benign ölçümü, yanlış alarm oranı, ML başarımı ve üretim ayrı değerlendirilir. [Fiziksel ön koşullar](detection-research/PHYSICAL_NETWORK_READINESS.md) · [Entegrasyon sınırları](detection-research/INTEGRATION_READINESS.md)
