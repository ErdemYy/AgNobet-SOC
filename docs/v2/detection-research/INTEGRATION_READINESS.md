# PAR-009A · Foundation entegrasyon hazırlığı

**Durum** — V1 korunuyor. Ortak sözleşme ve fiziksel kabul için kararlar açık. Bu belgede önerilen alanlar henüz yeni bir HTTP ya da SSE sürümü oluşturmaz.

## Commit edilmiş durum

| Referans | SHA |
|---|---|
| Başlangıç | `80baa609f4b94e7de61952602ce14c593451d534` |
| Araştırma kaynak teslimi | `e8689e5870810be235e07bdf7c0782f45234345c` |
| Gizlilik testi düzeltmesi | `35600fb81bce935943f841298e358c5e27d5646f` |
| Foundation HEAD | `5ca9108bbe1d2404bc99691911b92198e384dc1b` |
| Ortak ata | `f70a691f8bd1d1704761b5dc66ae3113315721b2` |

`git merge-base HEAD v2/foundation` ve iki dalın ortak atadan `git diff --name-only` çıktıları karşılaştırıldı. Foundation PAR-008 incelemesinden beri aynı commit'te. Foundation 61 yol, araştırma dalı kaynak tesliminde 44 yol ve ardından üç yeni belge. Ortak yol yok. Bu bir birleştirme provası veya birlikte çalışabilirlik onayı sağlamaz. Foundation çalışma dizini incelenmedi. Dosyalar yalnız Git nesnelerinden okundu.

## Uyum tablosu

| Alan | Bugünkü gözlem | Entegrasyonda korunacak kural |
|---|---|---|
| Capture Quality | `capture.py:quality_snapshot` ve `server.py:runtime_quality` iç erişim. `agnobet-runtime-quality-v1` içinde `agnobet-capture-quality-v1`. | Aynı oturumdan aynı örnek zamanı, kaynak, aşama ve süreklilik bilgisi. Bitmiş oturumu canlı göstermeyin. Geçmiş örneği başka oturuma taşımayın. |
| captureLoss | `capture_quality.py:proposed_capture_loss` Foundation `docs/v2/API_CONTRACTS.md` §2.3 ile anahtar ve tür düzeyinde uyumlu. | Uygulama sayaçlarından biri yoksa nesne null. Varsa featureCapacityDrops ve flowTableEvicted tamsayı, kernelDropped ve interfaceDropped tamsayı veya null, measuredAt ISO UTC. Akış ve cihaz atımları sürücü paket kaybı olarak toplanamaz. |
| Sağlık ve kanıt | Sensör sağlayıcısı, V1 `dataQuality`, UDP yön kanıtı ve fiziksel doğrulama birbirinden bağımsızdır. | `healthy` veya `ok` ile yön kapsamı doldurulamaz. Bilinmeyen yönü normal saymayın. Çevrimdışı incelemeyi motor kararına bağlamak onay bekliyor. |
| Köken | `apps/web/src/lib/live-network.ts` etkin kip ile yakalama kaynağını çapraz doğruluyor. | `live` yalnız `real_live`, `lab_live` yalnız `isolated_lab` etkin bağlamında. Çevrimdışı, araştırma, tarihsel ve DEMO kayıtlarını canlı saymayın. Boşta son kaynak kalabilse de güncel fiziksel ölçüm çıkarılamaz. |
| V3 | `runtime_contracts.py:measurement_v3` yalnız iç önizleme. V1/V2 kayıtlarına yazılmıyor. | Gözlem süresi, değerlendirilen ve dışlanan nominal süreler, aday, epizot, alarm ve birleşmeleri ayrı tutun. Eksik süre veya kesintide gözlem paydası, eksik kararda alarm sayısı null. `assumed_benign` bağımsız inceleme yerine geçmez. |
| Model | `research_model_v1` deneysel, aktive edilmemiş Windows profiline özel. | Artefakt bütünlüğü, özellik eşliği, araştırma durumu, veri kabulü ve operasyonel onay ayrı gösterilmeli. Eksik modelde araştırma durumu unavailable, aktivasyon blocked. `/ml/health` kayıt bilgisi başarı oranı vermez. |
| HTTP ve SSE | `server.py:live_get/live_stream` ile `live_network.py:LiveNetworkStudio.snapshot` aynı V1 görünümünü kullanıyor. | `agnobet.live.v1` ve schemaVersion 1 sabit. Yeni sunumda sürüm pazarlığı veya ayrı sürüm gerekli. İki taşıma yolunda aynı rol filtreleri, örnek ve birimler kullanılmalı. Oturum bitince son değer geçersizleşmeli. |
| RBAC | Yönetici ve analist okur. Yetki listesi ve fiziksel ayarlar yöneticide. Oturum yoksa 401, yetersiz rol veya eksik CSRF için 403. | Sunucu rolü, Host, Origin, CSRF, oturum, ağ izni ve tek seferlik onay korunur. SSE her olaydan önce oturum kontrolü yapar. |
| Sinyal sunumu | `new_tcp_connections` V1 koşul anahtarı ACK'siz SYN adedidir. `unsolicitedPackets` kuralın saydığı paketlerdir. | Metinler artık tekrar ve yön belirsizliğini gösteriyor. Sürümlü bir isim değişikliğine kadar bu anahtarları kurulmuş bağlantı ve kesin saldırı diye çevirmeyin. |

### Davranış çakışmaları

1. **Başlatma yetkisi.** PAR-008 devir notundaki `canStart` yorumu daraltılmalı. `live_network.py:LiveNetworkStudio.snapshot` bu değeri yönetici rolünden türetiyor. PAR-009A hem HTTP hem SSE ile `canStart=true`, `npcap=FAIL`, `physicalLive=BLOCKED` birlikteliğini doğruladı. Foundation `components/command-center/command-center-view.tsx` bunu yalnız /live bağlantısını göstermek için kullanıyor. Bu davranış korunabilir. Gerçek başlatma için adaptör kararı ve `server.py:verify_start` zorunludur.
2. **Bilinmeyen ve desteklenmeyen değer.** Foundation `lib/command-center.ts:resolveSource` canlı uç 404 olduğunda tarihsel görünüm seçiyor. Hata veya erişim reddi kaynağı bilinmeyen bırakır. Windows `soc_api.py:RESPONSES` bazı desteklenmeyen görünümlere 200 ve boş/sıfır döndürüyor. Bunları ölçülmüş sıfır olarak sunmayın. Yeni sözleşmede profil yeteneği açıkça belirtilmeli. Destekli fakat okunamayan ya da bayat değer için null ve neden gerekir. Ölçülen sıfır sayısal 0 olarak kalmalı. Bugünkü null tek başına tüm nedenleri ayıramaz.
3. **Kaynak ayrımı ve hız kotası.** `live_alerts.py` parmak izini kaynakla ayırır. Yeni alarm kotaları dedektör ve genel düzeyde ortak kalır. Replay, eşzamanlı diğer kaynakların kotasını etkileyebilir. Kota izolasyonu ve yön eksikliğinde alarm yetkisinin daraltılması ayrı politika kararlarıdır.

`research/detection/tests/test_par009a.py` rol bazlı HTTP/SSE değer eşliğini, çıkışta SSE sonunu ve ölçülemeyen sayaç ile sıfır ayrımını doğrular. PAR-008 fixture ve testleri V3, eksik model ve kaynak ayrımını kapsar. Birleşik sürümde Foundation istemci testlerine geçersiz sürüm, yetki kaybı, kapanmış örnek, desteklenmeyen profil, sıfır ve null örnekleri eklenmeli. Tam Windows paketi ve frontend E2E ayrı doğrulama bekliyor.

## Fiziksel kabul kartı · ÇALIŞTIRILMADI

| Kontrol | Kabul şartı |
|---|---|
| Açık izin | Kullanıcı ayrıca cihazı, tek bağdaştırıcıyı, izinli ağı, zaman aralığını, durdurma sorumlusunu ve saklama süresini onaylar. Onay verilene kadar başlatma yok. |
| Amaç | Yalnız mevcut olağan trafiğin pasif gözlemi. Önerilen sınır tek `physical_live_monitoring` oturumu ve en fazla 60 saniye. Daha kısa izin veya güvenlik sınırı önce biter. Otomatik tekrar yok. |
| Ön kontrol | İzin sonrasında salt okunur Npcap AdminOnly PASS, dumpcap, yönetici bağlamı, kaynak bütçesi, ürün kabulü, hazır arayüz, ağ parmak izi ve etkin tek kullanımlık izin doğrulanır. Eksikse durulur. Ayar değişikliği ayrıca onaylanır. |
| Kapsam ve gizlilik | Yalnız yerel IPv4/IPv6 adresleri, promiscuous kapalı, 128 bayt başlık sınırı. Ham kayıt yok. Kısaltma maskeleme sağlamaz. Adres, içerik, SSID, oturum anahtarı ve yetki belirteci rapora girmez. |
| Başlatma ve iptal | Mevcut yönetici akışında manuel başlatma ve durdurma. Kullanıcı iptali, oturum sonu, ağ değişimi, sensör arızası veya yetki kaybında sonlandırma. İşçi ve süreç kapanışı ayrıca teyit edilir. |
| Ölçüm | Geçici kalite örneği sıfırlanmadan UTC başlangıç/ara/bitiş, sürüm, maskeli kapsam, paket adedi, yön bilgisi ve belirsizliği, veri yaşı, sayaç farkı ve resetler, ulaşılamayan alanlar, kapanış nedeni kaydedilir. Yalnız izinli maskeli özet tutulur. |
| Karar | Süre sınırı, kaynak ayrımı, kontrollü kapanış ve okunabilir ölçüm kanıtı birlikte incelenir. Sessizlik, kesinti veya eksik yön için sonuç belirsiz bırakılır. Sürücü kaybı ölçülmediyse null kalır. Tüm ağ, saldırı başarısı, yanlış alarm oranı, ML veya üretim kabulü çıkarılmaz. |

Bu kart [PAR-008 fiziksel hazırlık belgesini](PHYSICAL_NETWORK_READINESS.md) tamamlar. Saldırı sınıfı doğrulaması ancak ayrıca izinli, izole ve etiketli laboratuvar kapsamındadır.
