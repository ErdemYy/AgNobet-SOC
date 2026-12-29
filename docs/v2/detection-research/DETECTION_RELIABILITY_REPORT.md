# PAR-009A · Tespit güvenilirliği

**Karar** — Eksik istek yönünde V1 dağıtık UDP adayı hâlâ alarm açabilir. İki dilde açıklama ve dedektör matrisi bu belirsizliği artık bildiriyor. Çekimserlik etkisi yalnız çevrimdışı ölçüldü. Eşik, alarm izni, parmak izi veya V1 alanı değişmedi.

## UDP için üç farklı soru

| Soru | Kanıt | Sınır |
|---|---|---|
| Ölçüm sağlayıcısı çalışıyor mu? | `capture_quality.py:QualityMonitor.poll` örnek zamanı, sayaç artışı ve eksikleri izler. | Sağlıklı bir sağlayıcı ters yönü görmeyen bir noktada olabilir. |
| Pencere kontrolleri geçti mi? | `live_ids.py:LiveIdsPipeline.quality` kapasite, zaman gerilemesi ve eksik taşıma başlığı oranını denetler. | `ok` yalnız bu kontrollerin geçildiğini belirtir. Hedefe özgü istek geçmişi doğrulanmaz. |
| UDP verisi önceden talep edilmiş olabilir mi? | `DistributedFlood.packet` hedefin aynı adrese daha önce UDP veya ACK'siz TCP SYN gönderdiğini kaydeder. | Adres çifti anahtarı port ve protokol ayrımı yapmaz. Oturum içindeki 50.000 kayıtlık tabloda zaman aşımı yok. Eski veya ilgisiz temas sayımı bastırabilir. Geç başlayan kayıt ya da tablodan çıkarma ters etki yaratabilir. |

`UdpIcmpFlood` ayrı kuraldır. UDP uçlarını portla tutar ve ilk görülen göndericiyi başlatan sayar. 30 saniyelik ısınma, konuşma tablosu sınırı, yanıt oranı ve başlık kontrolleri vardır. Önceki trafiğin başka bir hedefe ait olması mümkündür. Isınmanın bitmesi yön bütünlüğünü kanıtlamaz.

### Çevrimdışı deney

`research/detection/flood_review.py:review_udp` bir hedef, sağlanan geçmiş ve yarı açık bir pencere için çalışır. Tam UDP başlıklarında her gelen paket için daha önceki ters IP ve port eşleşmesini arar. Aynı zaman damgası yeterli değildir. Yön kapsamı fixture bilgisinden alınır ve varsayılanı bilinmeyendir. Önceki temas tüm gelen paketlerle eşleşmiş ve iki yönün kapsandığı ayrıca bildirilmişse `prior_contact`, aksi halde `abstain` döner. Çıktı adres içermez. Eşleşme yeniden kullanılan bir porttan da kaynaklanabilir. Uygulama düzeyinde istek veya saldırı kararı vermez. Bu yardımcı yalnız sınırlı çevrimdışı girdiler içindir.

| Deney | Mevcut davranış | Çevrimdışı inceleme |
|---|---|---|
| 32 eşten 3.200 UDP yanıtı, doğru önceki ters portlar | Yük adayı yok | 3.200 eşleşme, önceki temas |
| Aynı gelen baytlar, önceki 32 istek çıkarıldı | 3.200 paketlik dağıtık aday | Tek yön, çekimser |
| Yalnız bir eşin isteği kaldı | 31 görünür kaynak, 3.100 paket, kalite ok | 100 eşleşme, kısmi yön, çekimser |
| 32 adrese farklı portlarla temas | Aday yok | Sıfır eşleşme, ilgisiz ters trafik, çekimser |
| İstekler yanıtlardan sonra veya pencere dışında | Yalnız zaman sırası sınandı | Sonradan gelen istek geçmişe kanıt sağlamıyor |
| Bir UDP başlığı eksik | Dağıtık aday, genel kalite ok | 3.199 tam başlık, bir eksik, çekimser |
| İki yön gözlenmiş, bağımsız kapsam bilgisi eksik | İstekli indirmede aday yok | Kapsam bilinmiyor, çekimser |
| 30 saniyeyi geçen arka plan ve tek yönlü UDP | Ayrı `unanswered_udp_rate` adayı | Yön kanıtı yetersiz |
| Sentetik, bütün sayaçları sağlıklı sağlayıcı ve tek yön | Sağlık `healthy` | Çekimserlik sürüyor |

`test_missing_all_requests_preserves_v1_and_compares_abstention` aynı PAR-008 sinyalini iki bağımsız bellek motorunda sınar. Gerçek V1 kararı `alerted`. Yalnız test kopyasında `udp_direction_unknown` ile kalite düşürüldüğünde `abstained` ve sıfır alarm görülür. Ayrı motorlar tekilleştirmenin sonucu gizlemesini önler. Özgün kalite ve kanıt korunur. Çalışma zamanı bu deneysel bayrağı üretmez.

**Onay gerektiren değişiklik** — Yön belirsizliği bulunan UDP katkısını ayrı işaretleyip, yalnız bu katkıya dayanan uyarıları çekimser bırakma seçeneği. Eksik görünürlükte yanlış alarmı azaltabilir. Gerçek tek yönlü yükler de bastırılabilir. Karma pencerede bağımsız TCP/ICMP kanıtı kaybolmamalı. Karardan önce görünürlük kaynağı, geçmişin yeterliliği, sayaç sıfırlanması ve iki yönlü etiketli karşılaştırma üzerinde anlaşılmalı. Tüm UDP adaylarına toplu olarak uygulanmadı.

## Kayıtlı DoS ve DDoS kesitleri

`research/detection/tests/test_par009a.py:test_recorded_window_limits` yerel dosya boyutunu ve SHA-256 değerini `package_policy.WITHHELD_PCAPS` ile karşılaştırır. `test_live_ids.REPLAY_INPUTS` altındaki dosyalar Git'e eklenmez. Dosya yoksa test açıkça atlanır. Aşağıdaki değerler `LiveIdsPipeline` içindeki gerçek dedektörlerin pencere sayaçlarından okundu. Her iki dosyada da eksik taşıma başlığı, zaman gerilemesi ve kapasite olayı sıfır. Bunlar kaydın tüm yönleri içerdiğini kanıtlamaz.

| Kesit ve 10 sn pencere | En yoğun yönlü çiftte paket / ACK'siz SYN | En yüksek dağıtık sayaç / o hedefe toplam | Sayılan kaynak | En büyük kaynak payı | Sayılan pay |
|---|---:|---:|---:|---:|---:|
| dos 1 | 162 / 17 | 17 / 162 | 1 | %100 | %10,49 |
| dos 2 | 82 / 14 | 14 / 82 | 1 | %100 | %17,07 |
| ddos 1 | 6.716 / 830 | 834 / 6.756 | 2 | %99,52 | %12,34 |
| ddos 2 | 3.394 / 441 | 441 / 3.398 | 1 | %100 | %12,98 |

Pencereler paket zamanına hizalıdır. Sondaki pencere EOF ile kapanır. Kesitler sırasıyla yaklaşık 14,81 ve 14,58 saniye kapsar. İki pencere 20 saniye tam gözlem sağlamaz.

- **dos** — 335 paket içinde hiçbir çift 2.000 paket ve 100 ACK'siz SYN koşullarına ulaşmıyor. Dağıtık sayaç da düşük. Sinyal çıkmaması bu kesitte beklenen kural sonucudur. Düşük hızlı bir hizmet kesintisi bu veriden doğrulanamaz.
- **ddos** — 17.033 paket var. Tek kaynak kuralı iki pencerede de geçer. PAR-008 tekrarında iki sinyal bir offline alarmda birleşti. Dağıtık kural önce 3.000 sayılan paket tabanında durur. İncelemede diğer üç koşul da sağlanmadı. En az 20 görünür kaynak, en fazla %50 baskın kaynak payı ve en az %60 sayılan trafik payı gerekiyor. Tüm paketlerin toplamı bu paydaların yerine kullanılamaz.

## Tekrarlar ve NAT

`SingleSourceFlood.packet` ACK içermeyen SYN paketlerini sayar. V1 koşul anahtarı `new_tcp_connections` uyumluluk için korundu. Açıklama artık bağlantı kurulmuş gibi konuşmuyor. Aynı sentetik çerçevenin 2.000 tekrarı ve 2.000 farklı kaynak portu aynı koşul sayaçlarını verdi. Pencere içinde kaynak/hedef adres ve port dörtlüsü sayısı sırasıyla 1 ve 2.000. Özel kesitlerde toplam SYN / pencere bazında farklı dörtlü sayıları dos için 31 / 21, ddos için 1.275 / 1.273. Fark, yeniden iletim, kayıt tekrarı veya dörtlü yeniden kullanımı arasında tek başına ayrım yapamaz.

Sabit 3.200 SYN ile 32 görünür adres dağıtık, bir görünür adres tek kaynak adayı verdi. Bu karşılaştırma görünür kaynak sayısının etkisini gösterir. Gerçek NAT cihazı veya bağımsız gönderen sayısı ölçülmedi. Bağlantı veya tekrar ölçüsüne geçiş sınıflandırmayı değiştireceğinden ayrı onay gerekir. Bu kesitler eşik ayarı veya başarı oranı tahmini için kullanılmadı.
