# DETECT-01A · DoS ve DDoS çevrimdışı doğrulaması

**Karar: başarı oranı üretilmedi.** Mevcut etiketli veri hassasiyet veya duyarlılık hesaplamaya yetmiyor. Bu rapor V1 motoru ile yeni araştırma/gölge incelemesini aynı girdilerde karşılaştırır. Üretim eşikleri, alarm politikası ve V1 kodu değişmedi.

| Alan | Durum |
|---|---|
| Değerlendirme birimi | Bir hedef ve V1 ile hizalı 10 saniyelik pencere |
| Girdiler | 13 sentetik senaryo (etiket kurgudan), 2 özel CICIDS2017 kesiti (kesit düzeyi etiket), 69 pencerelik etiketsiz Cuma özeti |
| Yeni kod | `research/detection/flood_shadow.py`, `research/detection/flood_benchmark.py`, `research/detection/tests/test_detect01a.py` |
| Değişmeyen | `deploy/professional-live/live_ids.py` eşikleri, `live_alerts.py`, kalite kuralları, API sözleşmeleri, arayüz |

## Gölge mekanizma ne yapıyor?

`review_floods` aynı paketleri V1'den bağımsız okur. Eşikleri her çağrıda `Thresholds.from_v1` ile V1 sınıflarından kopyalar. Test bu değerleri sabitler: 10 sn, 2.000 paket, 100 SYN, 20 kaynak, 3.000 istenmeyen paket, %50 baskın kaynak, %60 istenmeyen pay, 5.000 UDP/sn, 1.000 ICMP/sn. Hiçbir eşik bu çalışmada seçilmedi.

V1'in tek sayıda birleştirdiği kavramlar ayrı alanlardır:

| Kavram | Alan | Not |
|---|---|---|
| Trafik yoğunluğu | `inbound_packets`, `protocol_packets` | Hedefe gelen paketler, protokole göre |
| Veri görünürlüğü | `outbound_packets`, `coverage` | Ters yön paket sayısı gözlemdir. Yön kapsamı yalnız kayıt kökeninden gelir |
| Kanıt yeterliliği | `complete_window`, `observed_seconds` | Bildirilen kayıt aralığı pencereyi tam kapsamıyorsa negatif karar verilmez |
| Sensör sağlığı | `sensor_health` | `healthy` eksik yönü tamamlamaz. `degraded` yalnız negatif kararı çekimsere çevirir |
| Görünür ve bağımsız kaynak | `visible_sources`, `independent_sources` | Bağımsızlık bildirilmedikçe `null` |
| Tekrarlanan paketler | `syn_raw`, `syn_unique_tuples`, `syn_repeats` | Aynı dörtlünün tekrarı ayrı sayılır |
| Bağlantı gözlemleri | `syn_answered_tuples` | Hedeften SYN-ACK görülen benzersiz deneme. Tamamlanmış oturum iddiası değildir |
| UDP yön kanıtı | `udp_prior_reverse`, `udp_unmatched` | Port düzeyinde, kesin olarak daha önceki ters dörtlü |
| Saldırı adayı | `disposition`, `flood_class`, `evidence_level` | `candidate`, `no_candidate`, `abstain` |
| Doğrulanmış alarm | `verified_alarm=false` | Bağımsız teyit olmadan her zaman yanlış |

Karar sırası: kalite sorunu (eksik başlık, zaman gerilemesi, durum kapasitesi) varsa çekimser. Sonra yönü doğrulanmış sayılarla dağıtık dört koşul. UDP yön kanıtı eksikken yalnız UDP sayesinde geçen koşul çekimser kalır. Sonra tek kaynak hızı, ICMP hızı, UDP hızı. Aday yoksa eksik pencere ve bozuk sensör çekimser, aksi halde `no_candidate`. Sınıf `ddos` yalnız dört koşulla verilir. Tek görünür kaynak, bağımsızlık bildirilmişse `dos`, bildirilmemişse `flood_unattributed` olur.

## Sentetik uygunluk senaryoları

Etiketler kurgudan gelir. Bu tablo performans örneği değildir, davranış sözleşmesidir. Her senaryo `T0` penceresini etiketler.

| Senaryo | Etiket | V1 | Gölge | Fark |
|---|---|---|---|---|
| dos_syn_distinct | DoS | aday, DoS | aday, DoS · farklı denemeler | Aynı |
| dos_syn_repeated | DoS | aday, DoS | aday, DoS · tekrar SYN | Tekrar ayrımı görünür: 2.400 ham, 1 benzersiz |
| ddos_syn_32 | DDoS | aday, DDoS | aday, DDoS | Aynı, sahte kaynak notu eklenir |
| ddos_udp_unsolicited | DDoS | aday, DDoS | aday, DDoS | Aynı |
| udp_replies_missing_requests | belirsiz | aday, DDoS | çekimser · UDP yönü doğrulanmadı | V1 kesin karar veriyor |
| udp_download_requested | meşru | aday yok | aday yok | Aynı, 3.200/3.200 önceki ters dörtlü |
| udp_unrelated_reverse_port | DDoS | aday yok | aday, DDoS | V1'de başka porttaki temas sayımı bastırıyor |
| ddos_behind_nat | DDoS | aday, DoS | aday, kaynak belirsiz | V1 sınıfı yanlış. Gölge sınıfta çekimser |
| tcp_bulk_transfer | meşru | aday yok | aday yok | Aynı |
| flash_crowd_answered | meşru | aday yok | aday yok | 3.600 SYN'in tamamı yanıtlandı. İstenmeyen pay koşulu sağlanmadı |
| icmp_single_source | DoS | çekimser · konuşma ısınması | aday, DoS | V1 ICMP için de 30 sn geçmiş istiyor |
| icmp_single_source_warm | DoS | aday, sınıfsız | aday, DoS | Isınmadan sonra V1 yakalıyor |
| dos_truncated_record | DoS | aday yok | çekimser · eksik pencere | V1 sessizliği negatif gibi görünüyor |

Tespit düzeyinde (aday var/yok) belirsiz satır hariç 12 birim: V1 6 TP, 3 FN, 0 FP, 3 TN. Gölge 8 TP, 1 FN, 0 FP, 3 TN. V1 belirsiz satırda kesin aday verdi. Gölge çekimser kaldı. Sınıf düzeyinde V1 1 yanlış (NAT) ve 1 sınıfsız (ICMP), gölge 1 sınıfsız (NAT). Çekimserlik oranı V1 1/13, gölge 2/13. Etiketler kurgu olduğundan oran hesaplanmadı.

**Bu senaryolar gölgeyi haklı çıkarmak için kurulmadı mı?** Kısmen evet: PAR-009A'nın bildirdiği dört sorunu yeniden üretmek için seçildiler. Bu nedenle sayılar yalnız "beklenen davranış uygulanıyor mu" sorusunu cevaplar. Gölgenin meşru trafikte daha az yanlış alarm ürettiği gösterilmedi. Meşru negatif sayısı üçtür.

## Kayıtlı CICIDS2017 kesitleri

Dosyalar Git dışında, `package_policy.WITHHELD_PCAPS` ile boyut ve SHA-256 doğrulanarak okundu. Kesitler `prepare_showcase.py` ile yalnız hedef 192.168.10.50'ye ait başlıkları tutar. Raporda adres yok. Kapsam `unknown`, kaynak bağımsızlığı `unverified` girildi.

| Kesit · pencere | Gözlenen sn | V1 | Gölge | Ham / benzersiz / yanıtlanan SYN | En yoğun kaynak paket | Görünür kaynak | Gelen / giden |
|---|---:|---|---|---|---:|---:|---|
| dos · 1 | 10 | aday yok | aday yok | 17 / 13 / 9 | 162 | 1 | 162 / 71 |
| dos · 2 | 5 | aday yok | çekimser · eksik pencere | 14 / 8 / 6 | 82 | 1 | 82 / 20 |
| ddos · 1 | 10 | aday, DoS (`single_source_flood`) | aday, kaynak belirsiz | 834 / 832 / 832 | 6.716 | 2 | 6.756 / 4.484 |
| ddos · 2 | 5 | aday, DoS | aday, kaynak belirsiz | 441 / 441 / 441 | 3.394 | 2 | 3.398 / 2.395 |

Benzersiz SYN toplamı dos için 21, ddos için 1.273. PAR-009A değerleriyle aynı.

**Etiket kaynağı.** Kesit adı ve `prepare_showcase.CASES` saatleri (Çarşamba 9:53, Cuma 15:57, 15 sn) CICIDS2017 yayıncı saldırı aralıklarının içinden seçilmiştir. DDoS kesiti için Git dışı `cicids2017-distrinet-20261207/ddos-distrinet-linked-windows.json` dosyası, DistriNet'in düzeltilmiş akış etiketlerinde aynı 15 saniyede 432, 370 ve 433 DDoS akış başlangıcı gösteriyor. DoS kesiti için yerel akış düzeyi teyit yok. Hizalanmış Çarşamba alt kümesinde bu aralıkta yalnız 3 meşru akış başlıyor. Alt küme tam değil. Kesitin hangi DoS alt türüne ait olduğu bu depoda bağımsız doğrulanmadı. Saat, yayıncının yavaş HTTP DoS aralığıyla uyumlu.

### Bulgu 1 · Kayıtlı DoS örneğinde sinyal çıkmaması

Tam pencerede en yoğun kaynak 162 paket ve 17 SYN gönderiyor. Hacim kuralının 2.000 paket tabanının çok altında. Bu bir eşik hatası değil, sınıf uyuşmazlığıdır: hacim dedektörleri düşük hızlı uygulama katmanı DoS'u kapsamaz. Eşiği bu kesite göre düşürmek aşırı uyum olur ve meşru web trafiğinde yanlış alarm üretir. İkinci pencere yalnız 5 sn gözlendi. V1 burada da sessiz kalıyor ve sessizlik negatif gibi okunabiliyor. Gölge bunu kanıt yetersizliği olarak işaretliyor. **Durum:** desteklenmeyen alt tür. Hizmet sağlığı veya uygulama günlüğü olmadan doğrulanamaz.

### Bulgu 2 · DDoS örneğinin dağıtık sınıflandırılamaması

Kurbanın gördüğü kaynak sayısı 2. Etiketsiz 69 pencerelik Cuma DDoS bağlamında (`ddos_friday_extended.json`, SHA-256 `92d8453a…bddfa9`, 5 sn pencereler) görünür kaynak en fazla 4. 20 ve üstü kaynaklı pencere yok. Dağıtık kuralın 20 kaynak koşulu bu veri setinin kurban görünümünde yapısal olarak sağlanamaz. Gönderenlerin bir ağ geçidi veya NAT arkasında birleşmesi bu gözlemle tutarlıdır. Bu depoda topoloji ayrıca doğrulanmadı.

V1 bu pencereleri `single_source_flood` ile işaretliyor. Saldırı varlığı doğru, sınıf (DoS) etiketle uyuşmuyor. Gölge aynı yoğunluğu aday olarak bildiriyor ve sınıfı `flood_unattributed` bırakıyor. Görünür adres sayısından gönderen sayısı çıkarılamaz.

Ayrıca bu kesitteki 832 benzersiz SYN denemesinin tamamı hedef tarafından SYN-ACK ile yanıtlanmış. Trafik yarı açık SYN taşkını değil, el sıkışması tamamlanan uygulama katmanı yükü gibi görünüyor. V1'in `new_tcp_connections` koşul adı ve "ACK olmadan SYN" açıklaması bu ayrımı göstermiyor.

### Bulgu 3 · UDP yön belirsizliği

V1 `DistributedFlood.contacted` adres çifti anahtarı kullanır. Önceki isteklerin silindiği kayıtta 3.200 UDP yanıtı dağıtık aday oluyor. Gölge port düzeyinde ve kesin önceki ters dörtlü arar. Yön kapsamı kayıt kökeninden `both_directions` olarak bildirilmedikçe UDP katkısına dayanan kararı çekimser bırakır. Sağlıklı sensör bildirimi bunu değiştirmez (`test_sensor_health_is_not_direction_or_traffic_evidence`).

### Bulgu 4 · İlgisiz ters yön trafiğinin bastırması

Hedefin aynı adreslerle başka bir portta konuşmuş olması V1'de 3.200 istenmemiş UDP paketini "istenmiş" sayıyor ve adayı yok ediyor. Port düzeyinde eşleme bu bastırmayı kaldırıyor. Bedeli: tablo eşleşmesi yeniden kullanılan porttan da gelebilir. Port düzeyi eşleme gerçek istek-yanıt ilişkisini kanıtlamaz.

### Bulgu 5 · SYN tekrarları ve bağımsız denemeler

Gölge ham SYN, benzersiz dörtlü ve SYN-ACK görülen dörtlüyü ayrı raporluyor. Karar V1 ile aynı ham sayı koşulunu kullanıyor. Yalnız kanıt düzeyi `rate_with_repeated_syn` olarak düşüyor. Aynı dörtlünün 2.400 tekrarı da bir saldırı olabilir. Tekrarları adaydan çıkarmak sayım yöntemi değişikliğidir ve onay gerektirir. Yeniden iletim, kayıt tekrarı ve port yeniden kullanımı başlıktan ayırt edilemez.

### Bulgu 6 · NAT ve eksik görünürlük

Görünür kaynak sayısı NAT'ta azalır, sahte kaynakta artar. Gölge iki yönü de belirtir: 20 kaynak koşulu geçse bile `visible_sources_may_be_spoofed`, tek kaynakta `nat_may_hide_senders`. Tek uç sensör yalnız kendine ulaşan yükü görür. Üst ağdaki kesinti ve hizmet etkisi görünmez.

## Ayrı değerlendirilen durumlar

| Durum | Kanıt | V1 | Gölge |
|---|---|---|---|
| Tek kaynak | 4 sentetik + 0 bağımsız kayıt | 3/4 aday (ICMP ısınmada çekimser, kesik kayıt sessiz) | 3/4 aday, kesik kayıt çekimser |
| Dağıtık kaynak | 4 sentetik + 2 kayıt penceresi (görünür 2 kaynak) | Sentetikte 2/4 doğru sınıf. Kayıtta sınıf DoS | Sentetikte 3/4 doğru, 1 sınıfsız. Kayıtta sınıfsız |
| Meşru trafik | 3 sentetik | 0 aday | 0 aday |
| Belirsiz kanıt | 1 sentetik + 2 eksik kayıt penceresi | Kesin aday veya sessizlik | Çekimser veya sınıfsız aday |

## Sınırlar

Fiziksel yakalama, aktif tarama, paket gönderimi, ağ replay'i, model ve alarm motoru değişikliği yapılmadı. `live_alerts.AlertEngine` çağrılmadı. V1 sonuçları `LiveIdsPipeline` sinyalleri ve `UdpIcmpFlood.abstentions` kaydıdır. Gölge yalnız bir hedefi inceler. Çok hedefli ve uzun süreli kayıtlar, sayaç sıfırlanması, bellek sınırına yakın durum ve gerçek NAT topolojisi sınanmadı. Sonuçlar yalnız incelenen girdiler için geçerlidir.
