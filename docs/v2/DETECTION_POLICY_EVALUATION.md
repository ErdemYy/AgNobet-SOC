# Tespit Politikası Değerlendirmesi · DETECT-01B

21 Aralık 2026. V1 referans olarak değişmeden kaldı (`deploy/professional-live/live_ids.py`). Operasyonel eşik ve alarm politikası değişmedi. Bütün yeni yöntemler `research/detection` altında, çevrimdışı ve gölge kipte çalışır. `verified_alarm` her zaman `false` döner.

## 1. Yedi politika kararının uygulanması

| # | Kullanıcı kararı | Uygulama | Nerede | Durum |
|---|---|---|---|---|
| 1 | UDP istek eşlemesini port düzeyinde araştır, gölgede doğrula | Hedefin daha önce gönderdiği (eş, eş portu, hedef portu) üçlüsüne karşılık gelen UDP `udp_prior` sayılır. Diğerleri `udp_unmatched`. | `flood_shadow.FloodReview.observe` | Gölgede. Sentetik `udp_unrelated_reverse_port` ve `udp_download_requested` senaryolarında doğru. |
| 2 | Yalnız yön ve kanıt yeterliliği belirsizse çekimser kal, UDP'yi topluca bastırma | Çekimserlik yalnız `coverage` iki yönü doğrulamıyorsa **ve** dağıtık eşik yalnız eşleşmemiş UDP sayesinde geçiliyorsa (`udp_direction_unverified`). Yön doğrulanmışsa UDP adayı verilir. | `flood_shadow._decide` | Gölgede. 2018 verisinde iki kapsama beyanı ayrı raporlanır (§3). |
| 3 | SYN paketi ile benzersiz bağlantı denemesini ayrı ölç | `syn_raw`, `syn_unique`, `syn_answered`. Tek kaynak seviyesi `rate_and_distinct_attempts` ya da `rate_with_repeated_syn`. | `flood_shadow` | Gölgede. V1 eşiği değişmedi. |
| 4 | Bağımsız kaynak doğrulanamıyorsa arayüzde kesin DoS/DDoS yerine "kaynağı doğrulanmamış flood adayı" göster | Arayüzde **yalnız görüntüleme** değişti. `single_source_flood`, `distributed_flood` ve `udp_icmp_flood` alarmlarının başlığı "Kaynağı doğrulanmamış flood adayı" oldu. V1 `attackType` değeri kanıt olarak altında gösterilir. Motor açıkça `independentSourcesVerified: true` göndermedikçe bu etiket kalır. API sözleşmesi ve alarm yükü değişmedi. | `apps/web/src/lib/live-ids.ts` (`floodEvidence`), `windows-live/live-alerts.tsx` | Uygulandı. Vitest, ESLint, TypeScript ve build geçti. |
| 5 | Eksik veya kesik pencerede kanıt yetersizliğini göster | Gölgede `partial_window` ve kalite çekimserliği. Arayüzde, `dataQuality.status` "ok" değilse flood alarmına "Kanıt yetersiz" çipi eklenir. | `flood_shadow`, `live-alerts.tsx` | Uygulandı. V1 canlı motoru kısmi pencereyi ayrıca işaretlemiyor. Arayüz yalnız mevcut kalite bayraklarını kullanır. |
| 6 | ICMP ısınmasını koru | V1 `HISTORY_SECONDS = 30` değişmedi. 2018 değerlendirmesi her birim için 31 sn geçmiş verir. | `cic2018_eval.HISTORY_SECONDS` | Korundu |
| 7 | Düşük hızlı uygulama DoS'u araştırma kapsamına al | Gereken telemetri ve görünürlük sınırı yazıldı. Başlık düzeyinde güvenilir tespit mümkün değil. Uygulama veya proxy telemetrisi gerekir. | `LIVE_FEATURE_CONTRACT.md` §5 | Araştırma. Etiketli veri olmadığı için kural ya da eşik önerilmedi. |

## 2. Yöntem: 2018 kayıtlarında V1 ile gölge

`research/detection/cic2018_eval.py` dosyasının `PREREGISTERED` bloğu ilk çalıştırmadan önce sabitlendi:

- **Birim.** V1'e hizalı 10 sn hedef penceresi. İki 5 sn yarısı aynı ve `Embargo` olmayan bağlamı taşımalı.
- **Örneklem.** Sınıf başına tohumlu sıra (`detect01b`) ve sabit sayılar:
  - p1 Benign 30
  - p1 LOIC-UDP 6. Pencere başına yaklaşık 1 milyon paket olduğundan hesap sınırlı.
  - p2 Benign 30
  - p2 HOIC 30
  - ben10 Benign 30
- **Segment.** Her birim için ayrı V1 boru hattı ve gölge incelemesi kurulur. Birim başlangıcından 31 sn önce başlar (ICMP ısınması), birim sonundan 2 sn sonra kapanır. Segmentler örtüşmez.
- **Kapsama beyanı.** İki beyan ayrı raporlanır:
  - `unknown`: kayıt yalnız kurban görünümü olarak beyan edilir.
  - `both_directions`: kurbanın kendi gönderdiği paketler de kayıtta.
- **Kaynak atfı.** `unverified`, çünkü görünür adresler bağımsız gönderici kanıtı değildir.
- **Etiket.** `schedule_context`. Kapı bu yüzden geçilemez. Oranlar `null` kalır.
- **Okuma.** Üyeler `deflate_pcap` ile bellekte açılır. Diske bir şey yazılmaz. Süreç çalışma kümesi 57–64 MB ölçüldü.

## 3. Sonuçlar

Kanıt: `docs/evidence/detect-01b/cic2018-eval.json` (SHA-256 `2d7d7aba…b36047`). Toplam 126 birim işlendi; ulaşılamayan birim yok. Süreler: ben10 2 sn, p2 549 sn, p1 3.322 sn.

**Birim düzeyinde ham karar sayımları.** Birim, 10 sn hedef penceresidir. Bunlar paket ya da akış sayısı değildir. Kapı `NOT_MET` olduğu için precision, recall, F1 ve PR-AUC `null` kalır. Engelleyiciler: `label_source_schedule_context` ve `insufficient_independent_captures`.

| Bağlam (takvim etiketi) | Birim | V1 | Gölge, `both_directions` | Gölge, `unknown` |
|---|---:|---|---|---|
| ben10 Benign | 30 | 30 aday yok | 30 aday yok | 30 aday yok |
| p1 Benign (kurban) | 30 | 30 aday yok | 30 aday yok | 30 aday yok |
| p2 Benign (kurban) | 30 | 30 aday yok | 30 aday yok | 30 aday yok |
| p2 DDoS-HOIC | 30 | 10 aday, sınıf **dos** (`single_source_flood`); 20 aday yok | 10 aday, `flood_unattributed`; 20 aday yok | aynı |
| p1 DDoS-LOIC-UDP | 6 | 6 aday, `flood_unattributed` (`udp_icmp_flood`) | 6 aday, `flood_unattributed` (`udp_rate`) | 6 **çekimser** (`udp_direction_unverified`) |

**Bulgular**

1. **Normal trafikte yanlış aday yok.** 90 Benign birimin hiçbirinde ne V1 ne gölge aday üretti. Bu negatiflerin hacmi kurbanda 5 sn'de en çok 37 paket olduğundan zor negatif değildir. Yanlış alarm oranı hakkında genelleme yapılamaz.
2. **DDoS kuralı bu kayıtta hiç tetiklenmedi.** HOIC'de 10–14, LOIC-UDP'de 9–11 görünür kaynak var. V1'in `MIN_SOURCES = 20` koşulu sağlanmıyor. DETECT-01A'daki CICIDS2017 bulgusuyla aynı yapısal sınırlama: görünür kaynak sayısı saldırının dağıtık olup olmadığını göstermiyor.
3. **HOIC'de V1 eşik sınırında.** Aday çıkan 10 birimde en büyük kaynak 2.000–2.004 paket gönderdi (V1 eşiği 2.000). Kaçan 19 birimde bu sayı 1.148–1.914 paket. Bütün SYN'ler benzersiz ve yanıtlanmış (`syn_raw = syn_unique = syn_answered`). Yani HOIC tamamlanmış HTTP bağlantılarından oluşan bir uygulama katmanı flood'udur. V1'in yakaladığı kısım tesadüfen eşiğin hemen üstünde kalan pencerelerdir. V1 bu pencereleri **DoS** diye sınıflıyor. Gölge aynı pencereleri `flood_unattributed`, `nat_may_hide_senders` ve `handshakes_answered` olarak işaretliyor; sınıf hatası yapmıyor ama tespit sayısı da artmıyor.
4. **Takvim etiketinde gürültü var.** Bir HOIC birimi (18:05:50 UTC) yalnız 4 gelen paket içeriyor. Takvim aralığında olduğu hâlde saldırı yok. Takvim etiketinin bağımsız sayılmamasının somut gerekçesidir.
5. **UDP politikası 2018 verisinde beklendiği gibi davrandı.** LOIC-UDP birimlerinde kurban 10 sn'de yaklaşık 1 milyon UDP paketi aldı. Önceki bir isteğe eşleşen paket yok (`udp_prior_reverse = 0`). Kurban 91–101 paket gönderdi.
   - Kayıt iki yönü içerdiği için `both_directions` beyanı bu kayıt için doğrudur. Bu beyanla gölge, V1 ile aynı birimlerde aday verir.
   - Kapsam bilinmiyorsa gölge çekimser kalır. Bu UDP'nin topluca bastırılması değildir; çekimserlik yalnız yön kanıtı eksik olduğunda devreye girer (politika 2).
6. **ICMP:** Bu kayıtlarda etiketli ICMP flood yok. ICMP ısınması sınanamadı.

## 4. Çözülen ve çözülmeyen sorunlar

| Sorun (PAR-009A ve DETECT-01A) | Durum |
|---|---|
| Ham DEFLATE kayıtları okunamıyordu | **Çözüldü.** Sınırlı, salt okunur, CRC doğrulamalı okuyucu ve 12 test. |
| NAT veya sahte adres nedeniyle kesin DoS/DDoS sınıfı | **Arayüzde çözüldü.** Gölge de sınıf vermiyor. V1 motoru hâlâ `single_source_dos_candidate` üretir; değiştirmek alarm politikası kararıdır. |
| İlgisiz port eşlemesiyle UDP maskeleme | Gölgede çözüldü. 2018'de eşleşme olmadığından ayrıca sınanamadı. |
| Eksik pencerenin negatif gibi görünmesi | Gölgede çözüldü. Arayüzde kalite bayrağıyla gösteriliyor. |
| SYN tekrarı ile benzersiz bağlantı karışması | Gölgede ayrı ölçülüyor. HOIC'de tekrar yok. Tekrarlı SYN senaryosu yalnız sentetik. |
| Uygulama katmanı ve HTTP flood (HOIC) | **Çözülmedi.** Hacim eşiği 30 birimin 10'unda, eşik sınırında tetikleniyor. Uygulama telemetrisi ya da bağlantı hızı özelliği gerekir. Eşik değişikliği önerilmez. |
| 20 kaynak koşulunun gerçek DDoS kayıtlarında sağlanmaması | **Çözülmedi.** Görünür kaynak sayısı dağıtıklığın ölçüsü değil. Yeni bir yöntem için bağımsız etiketli veri gerekir. |
| Düşük hızlı DoS | Kapsam dışı. Telemetri ihtiyacı belgelendi. |
