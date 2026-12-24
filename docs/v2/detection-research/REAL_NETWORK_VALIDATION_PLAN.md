# PAR-004 · Gerçek ağ görünürlüğü ve doğrulama

Bu belge sonraki aşamanın ölçüm tasarımıdır. Hiçbir yetki, yakalama veya saldırı deneyi başlatmadı. Önceki oturumların izinleri yeniden kullanılamaz. Fiziksel yakalama, Npcap, Windows güvenlik ayarları, firewall ve ayrıcalıklı işlemler için kapsamı belli ayrı kullanıcı onayı gerekir.

## Gözlem noktaları

| Seçenek | Görülebilen | Görülemeyen veya bozulabilen | Kabulden önce |
|---|---|---|---|
| Mevcut Windows uç noktası | Seçilen adaptörün yerel adresine gelen veya oradan giden IPv4/IPv6 paketlerinin ilk 128 baytı | Başka iki cihazın trafiği, ARP, tünel içi, kesilen adlar, başka arayüzler | GUID ve ağ kimliği bağı, yerel adres ile filtre güncelliği, iptal ve yetki süresi |
| Yetkili ağ geçidi sensörü önerisi | Geçitten geçen yönlendirilmiş akışlar. İç tarafta, adres dönüşümünden önce cihaz ayrımı daha elverişli | Aynı VLAN'da yerel kalan trafik, başka çıkışlar, asimetrik yollar, VPN içi | Onaylı alt ağ/yön listesi ve yön başına arayüz sayaçları. NAT öncesi ve sonrası kopyaları ayrı işaretle |
| Yetkili mirror/SPAN sensörü önerisi | Yalnız seçilen port ve VLAN'ların aynalanan yönleri. İç segment davranışı, ayrıca izin verilirse L2 kanıtı | Aynalanmayan portlar, Wi-Fi içinde kalan iletişim, kapasite aşımı, çift kopya ve VLAN etiketi kaybı | Ağ yöneticisinin kaynak listesi, iki yön doğrulaması, ayna çıkışı kapasitesi ve düşüm sayacı |

Son iki satır tasarım seçeneğidir. Hiçbiri tek başına bütün ağ kapsamı varsaymaz. Uç noktanın host filtresini kaldırmak bu tasarımın parçası değildir. Yeni sensörde ayrı yönetim kanalı, sensör kimliği, veri minimizasyonu, yetkili kapsam ve süreli onay tasarlanmalı. `apps/ingest/src/agnobet_ingest/sensor_inbox.py` yalnız kontrollü laboratuvar kabul ediyor. Fiziksel veriyi laboratuvar etiketiyle göndermek yasaktır.

### Windows hattında doğrulanan sınırlar

- `deploy/professional-live/live_network.py` içindeki `PhysicalLiveSetting` varsayılan kapalı. `NetworkAuthorizationStore` altı beyan, ağ parmak izi ve arayüz bağı kullanır. `server.py` içindeki `verify_start` ve `physical_guard` ile `live_measurement.py` içindeki tek kullanımlık onay birlikte değerlendirilir. Üst sınır 30 dk ve 2.000.000 paket. Ağ denetimi aralığı 10 sn olduğundan dolaşım sonrası durma gecikmesi ölçülmeli.
- **Belge ve kod farkı.** `docs/reports/AGNOBET_PHASE4K_PHYSICAL_COMPLETION_TR.md` yalnız Private bildiriyor. Bugünkü `SUPPORTED_CATEGORIES` Private, Public ve DomainAuthenticated içeriyor. `test_live_network.py::test_physical_decision_lists_every_reason_and_needs_the_acceptance_switch` bunu sahte adaptörle doğruluyor. Ağ kategorisi izin sağlamaz. Eski hata kodu ve beyan metni incelenmeli.
- `deploy/professional-live/capture.py` içinde `capture_args` host sınırlı IP filtresi, promiscuous kapalı, stdout ve snaplen 128 kullanır. Fiziksel spool reddedilir. `consume` fiziksel DNS soneklerini saklamadan önce etiketler. Başlık kırpılması içerik bulunmadığını garanti etmez. İlk baytlar bellekte işlendiğinden ham içeriğin saklanmaması ayrıca sınanmalı.
- `Capture.start` stderr'i atıyor. `status` üzerinden sürücü düşümü elde edildiği gösterilemedi. `observe` içinde IDS hataları sayılıyor, hedef pencere işleminde `ValueError` sessiz geçilebiliyor. Yalnız görünür paket sayısına bakarak kayıpsızlık ilan edilmemeli.
- Geçmiş kabul `docs/evidence/phase4k-live-network/physical-live-acceptance-20261213.json`. İlk GUID kalıcılığı düzeltme sonrası aynı profilde tekrar kontrol edilmiş. Yeni derleme için bağımsız doğrulama gerekir.

## Ölçüm defteri önerisi

Her seri için oturum takma adı, kapsam tipi, yön, sensör ve kural sürümü, zaman kaynağı, sayaç birimi, başlangıç/bitiş, örnekleme kesintileri ve kalite nedeni saklanır. İçerik, gerçek adres, MAC, GUID, SSID, DNS adı veya kalıcı cihaz kimliği araştırma çıktısına alınmaz. Aşağıdaki metrikler geliştirme hedefidir.

| Katman | Ölçüm ve hesap | Geçersizlik durumu |
|---|---|---|
| Görünürlük | Onaylı segment × yön × protokol hücrelerinde bağımsız trafik kanıtı bulunanlarla sensör gözlemini karşılaştır. Görülen, kapsam dışı, sessiz ve bilinmeyen hücreleri ayır. | Sessiz hücre başarılı sayılmaz. Kapsam yüzdesi yalnız bağımsız referans varsa hesaplanır. |
| Kayıp | Aynı filtre, yön ve zaman için referans `R`, sensörde eşleşen benzersiz paket `M`. `(R−M)/R` yalnız R>0 ve eşleme geçerliyse. Sürücü düşümleri, SPAN çıkışı, uygulama kuyruğu, ayrıştırıcı retleri ve IDS eksikleri ayrı delta serileri. | Sayaç reseti, farklı BPF, çoklu kopya, offload, zaman kayması veya bilinmeyen sayaç anlamı varsa oran bilinmiyor. Katman yüzdeleri toplanmaz. |
| Sağlık | Her ölçüm diliminde son veri yaşı, süreç durumu, paket/sn, tepe kuyruk, gerileme, kapasite, IDS istisnaları, CPU süresi, RSS ve bekçi durumu. Boşta kalma ile süreç kesintisini ayır. | Sayaç ve heartbeat yoksa görünürlük belirsiz. Hata ve kapasite dönemlerini temiz negatif sayma. |
| Veri kalitesi | Eksik taşıma başlığı / taşıma paketi, DNS kesilmesi, çift yön kapsamı, eksik sayaç, normalleştirme reddi, tekilleştirme, çekimserlik ve geç kayıt. | `live_ids.py` kapasite, zaman gerilemesi veya %20 üstü eksik başlıkta kaliteyi düşürür. `live_alerts.py` kalite bozuksa alarmdan çekinir. Kırpılmış içeriği sıfırla doldurma. |
| Gecikme | Aynı saat ekseninde ilk nitelikli olay, karar için yeterli gözlem, pencere kapanışı, sinyal, kalıcı alarm ve görüntüleme anları. Aşama farklarını ve toplam p50/p95/p99 değerlerini kaynak bazında raporla. | Saat eşlemesi yoksa uçtan uca ölçüm verme. Kaçırılanları ayrı say. Oturum sonu zorla kapatılan pencereyi işaretle. |

## Saha kabul sırası

1. Önce kayıtlı veriyle negatif kontroller ve sayaç tutarlılığı. Bu faz burada biter.
2. Daha sonra ayrı onayla yalnız yetkili uçta olağan kullanım. Web, aktarım, medya ve boşta koşullarını ayrı oturumlarda ölç. Amaç, süre, saklama, operatör, izin iptali ve durdurma kaydı doğrulansın. Eşik kalibrasyonu ve son değerlendirme oturumları ayrılsın.
3. İptal, kimlik değişimi, süre, paket/hız sınırı veya sensör hatasında mevcut durdurma kapıları kullanılsın. Koşu sonu süreç, veri kalıntısı, yetki ve maskeleme denetlensin. Kayıp sayaçları erişilemezse eksiklik açık kalsın.
4. Bağımsız ağ geçidi veya ayna yetkisi verilirse eş kapsamlı pasif referans karşılaştırması yapılsın. Sınıf doğrulaması için etiketli offline veri veya ayrıca onaylanmış izole lab kanıtı kullanılsın. Fiziksel üretim ağında saldırı senaryosu planlanmadı.
5. [Protokoldeki](BENCHMARK_PROTOCOL.md) eşikler ve köken kontrolleri sağlansa bile otomatik terfi yok. Veri sahibi ve güvenlik sorumlusu sonuç ile saklama politikasını ayrıca değerlendirmeli.
