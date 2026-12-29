# DETECT-01 · 13 sınıf için doğrulama planı

**Karar: mevcut etiketli kayıtların çevrimdışı incelemesine hazır.** Yeni izole laboratuvar koşusu için ayrı izin gerekir. LIVE-01R2 yalnız yerel görünürlüğü gösterdi. Etiketsiz 30,1 saniye başarı oranı, negatif referans veya ağ genelinde kapsama kanıtı değildir.

Dayanaklar [kapsam matrisi](detection-research/ATTACK_COVERAGE_MATRIX.md), [motor denetimi](detection-research/DETECTION_ENGINE_AUDIT.md), [PAR-009A](detection-research/PAR_009A_REPORT.md) ve [eski izole koşu](../evidence/attack-lab/ATTACK_LAB_RESULTS_2026-12-14.md). Lab sütunu yalnız tarihsel kanıttır. Bu sürümde hiçbir sınıf için canlı lab yapılmadı. 13 tehdit sınıfı 13 bağımsız Windows dedektörü anlamına gelmez.

## Öncelik 1 · DoS ve DDoS

Önce mevcut [PAR-009A testlerini](../../research/detection/tests/test_par009a.py) ve etiketli kesitlerin özetlerini dondurulmuş sürümle karşılaştırın. Üç ayrı olguyu kaydedin.

1. İstek geçmişi olan 3.200 UDP yanıtı ile aynı kaydın eksik yön görünümü farklı sonuç veriyor. İlgisiz ters port trafiği de sayımı bastırabiliyor. Yön ve eşleme kanıtı eksik sonucu belirsiz olarak raporlayın. Çekimserlik deneyi araştırma alanında kalsın.
2. Tekrarlanan SYN, bağımsız bağlantı sayısı değildir. Aynı oturumun tekrarları ve bağımsız oturum referansı için ham ve benzersiz sayıları yan yana kaydedin. DoS kesitindeki tepe 162 paket ve 17 ACK'siz SYN olduğundan bu kesiti otomatik pozitif saymayın.
3. DDoS kesitinde en çok iki sayılan kaynak ve 834 paket var. İki tek kaynak sinyalini dağıtık başarı saymayın. Dağıtık kuralın dört koşulunun her birini ve hedef-göreli gölge sonucunu ayrı inceleyin. NAT ve tek yön kısıtını belirtin.

Eşik, kanıt anahtarı, kota, alarm birleştirme, model ve karar politikası sabit kalır. Beklenen davranış ile etiket uyuşmazsa bunu kaçırma, yanlış alarm veya değerlendirilemeyen pencere olarak gerekçelendirin. Girdi etiketini sonuca göre değiştirmeyin.

## Kapsam matrisi

Pozitif ve negatif sütunları gerekli **kayıt türlerini** belirtir. Her satırda kabul, yeterli görünürlük altında doğru sınıf, hedef ve zaman eşleşmesini ve negatif kontrolde yanlış sınıf kararı olmamasını gerektirir. Eksik veri veya olmayan dedektör başarı sayılmaz.

| Sınıf | Mevcut dedektör | Gerekli telemetri ve sınır | Çevrimdışı kanıt | Eski canlı lab | Pozitif kontrol | Negatif kontrol | Sınıfa özel kabul |
|---|---|---|---|---|---|---|---|
| DoS | single_source_flood, udp_icmp_flood | Hedef, hız, SYN, iki yön, servis sağlığı. Tek uç hizmet etkisini kanıtlamaz | PAR-009A ve ICMP birim testi | SYN ve UDP var, ICMP açık | Etiketli tek kaynak ve hizmet etkisi | Meşru aktarım, SYN tekrarı, UDP yanıtı | Tekrarlar yeni bağlantı diye yorumlanmaz. Protokol ayrı raporlanır |
| DDoS | distributed_flood, ddos_relative_window gölge | Kaynak çeşitliliği, yoğunlaşma, istek geçmişi. NAT ve yön kaybı | PAR-009A kesiti dağıtık ölçütleri karşılamadı | Dağıtık örnek var | Bağımsız etiketli çok kaynaklı pencere | Popüler hizmet, ters port, eksik yön | Dört koşul görünür. Tek kaynak ve gölge sinyali ayrı |
| Port taraması | portscan_behavior | Port/hedef çeşitliliği ve cevaplar. Windows kuralı TCP ile sınırlı | Kayıtlı 3/3 epizot, 7 negatif | Loopback var | Etiketli tarama epizodu | Yetkili envanter ve olağan servis | Epizot eşleşir, tekrar alarmı ayrılır |
| Kimlik doğrulama suistimali | auth_abuse_rate, SSH korelasyonu | Bağlantı ve sunucu sonucu. Şifreli oturum sonucu görünmez | Sentetik SSH, FTP birim | SSH bağlantı örneği | Sonucu doğrulanmış başarısız giriş dizisi | Yeniden bağlanan istemci | Hız göstergesi ile doğrulanmış giriş hatası ayrılır |
| DNS tünelleme | dns_anomaly, ana DNS kuralı | Ad, tip, cevap, uzunluk. DoH/DoT ve kırpma engeli | Sentetik | Birleşik DNS örneği | Etiketli tünel kaydı | CDN ve güvenlik ajanı | Genel DNS uyarısı tek başına tünel kabulü sağlamaz |
| DGA | Ana dga, Windows dns_anomaly | Etiket dağılımı ve NXDOMAIN. Şifreli DNS görünmez | Sentetik | Yalnız birleşik DNS | Ayrı aile ve zaman kesiti | Rastgele bulut adları | DGA etiketi genel anomaliden ayrılır |
| Botnet | IOC ve beacon göstergeleri | Akış, zaman ve cihaz kanıtı. Paylaşılan IP üyelik kanıtı değildir | CTU-13 aktarımı başarısız | Sınıf kabulü yok | Bağımsız aile etiketi | Benzer periyodik servis | Aile dışı doğrulama olmadan üyelik hükmü yok |
| C2 beaconing | beacon_periodicity | Yön, zaman, boyut, IOC. Kısa oturum yetersiz | Periyodiklik var, C2 eşleşmesi yok | Periyodik örnek | Etiketli C2 zaman dizisi | Güncelleme ve izleme ajanı | Periyodiklik ile C2 doğrulaması ayrılır |
| Veri sızdırma | outbound_volume | Yön, bayt oranı ve varlık rolü. İçerik ve izin görünmez | Sentetik yükleme ve indirme | Loopback var | Etiketli dış aktarım | Yedekleme ve indirme | Yön doğru, hacim tek başına ihlal sayılmaz |
| ARP sahteciliği | Özel kural yok | ARP, IP/MAC, VLAN, DHCP. IP filtresi ARP'yi dışlar | Yok | Yok | Yetkili etiketli L2 kayıt | Meşru failover | L2 kaynağı ve kural bulunana kadar kapsam dışı |
| Şüpheli MITM | Özel birleşik kural yok | Güven zinciri ve uç günlüğü. Başlıklar yetersiz | Kabul yok | Yok | Doğrulanmış güven ihlali | Kurumsal proxy ve yenileme | Bağımsız uç kanıtı olmadan belirsiz |
| Yanal hareket | Keşif→SSH korelasyonu, prototip | İç ağ akışı, kimlik ve varlık rolü. Diğer iki uç görünmez | Birim ve sentetik | Sınıf kabulü yok | Etiketli varlık zinciri | Yetkili yönetim oturumu | Aynı varlık ve zaman bağı iki bağımsız kayıtla doğrulanır |
| Olağandışı davranış | robust_z araştırma, hedef-göreli gölge | Uzun dönem host geçmişi. Soğuk başlangıç ve rol değişimi | Sentetik benchmark | Etiketli kabul yok | Bağımsız etiketli sapma | Tatil, vardiya, yeni cihaz | Referans yeterli olmalı, gölge aday alarm sayılmaz |

## Uygulama ve karar kaydı

- **Çevrimdışı aşama.** Kayıt özeti, lisans, bağımsız etiket, kaynak, sürüm, pencere sınırları ve değerlendirme birimi doğrulanır. Mevcut olmayan kontrol eksik kalır. Sentetik birim sonuçları, etiketli tekrar ve araştırma ayrı defterlere yazılır.
- **İzole lab.** Ayrı kullanıcı izni, izolasyon, rol, kapsam, süre, kapasite ve durdurma denetimi olmadan başlatılmaz. Fiziksel ağ izni devralınmaz. Kayıt kimliği, beklenen epizotlar, negatifler ve bitiş koşulları önceden belirlenir.
- **Çıktı.** Sınıf başına beklenen ve gözlenen epizotlar, eşleşme, ilk sinyal gecikmesi, kaçırma, yanlış alarm, belirsiz pencere, sayaç sıfırlaması ve kalite boşluğu raporlanır. Aday, sinyal, alarm ve olay ayrı sayılır. Paydası veya etiketi eksik oran null kalır. Sonuç yalnız incelenen kayıt için geçerlidir.
