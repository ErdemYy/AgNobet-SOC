# AI-01A · Model Karşılaştırması

22 Aralık 2026. [Ham sonuçlar](../evidence/ai-01a/results.json).

**Precision, recall, F1, PR-AUC, ROC-AUC ve yanlış alarm oranı bilerek yok.** Etiketler takvime dayanıyor; `METRIC_GATE` bağımsız etiket ister ve geçilmedi. Aşağıdakiler ham pencere sayımlarıdır. Pencereler birbirine bağlıdır: 3.065 saldırı penceresi yalnız **4 olaydan** gelir.

## Bütün bir olay dışarıda bırakıldığında

Hücre: yakalanan / kaçırılan saldırı penceresi · yanlış alarm / normal pencere. Eşik, eğitim tarafındaki normal kalibrasyon pencerelerinin en çok %1'i alarm verecek biçimde seçildi.

| Dışarıda kalan | İstatistiksel | Isolation Forest | Random Forest | LightGBM | Yalnız paket hızı |
|---|---|---|---|---|---|
| LOIC-UDP seli | 30 / 0 · 6 / 916 | 29 / 1 · 6 / 916 | 30 / 0 · 27 / 916 | 30 / 0 · 13 / 916 | 30 / 0 · 11 / 916 |
| HOIC seli | 323 / 1 · 2 / 1.082 | **0 / 324** · 4 / 1.082 | 315 / 9 · 5 / 1.082 | 324 / 0 · 5 / 1.082 | 323 / 1 · 2 / 1.082 |
| Bot, sabah | **0 / 1.088** · 4 / 1.835 | **0 / 1.088** · 10 / 1.835 | 1.088 / 0 · 29 / 1.835 | 1.088 / 0 · 29 / 1.835 | 0 / 1.088 · 4 / 1.835 |
| Bot, öğleden sonra | **0 / 1.623** · 17 / 2.155 | **0 / 1.623** · 17 / 2.155 | 1.620 / 3 · 6 / 2.155 | 1.621 / 2 · 5 / 2.155 | 0 / 1.623 · 12 / 2.155 |

## Bütün bir gün dışarıda bırakıldığında

Eğitim ve test artık farklı saldırı türleri içerir.

| Eğitim → test | İstatistiksel | Isolation Forest | Random Forest | LightGBM | Yalnız paket hızı |
|---|---|---|---|---|---|
| Bot → sel | 353 / 1 · 23 / 3.174 | 30 / 324 · 15 / 3.174 | **0 / 354** · 39 / 3.174 | **13 / 341** · 49 / 3.174 | 353 / 1 · 25 / 3.174 |
| Sel → bot | 0 / 2.711 · 11 / 2.814 | 0 / 2.711 · 9 / 2.814 | 973 / 1.738 · 64 / 2.814 | **4 / 2.707** · 23 / 2.814 | 0 / 2.711 · 11 / 2.814 |

Hiçbir model hiçbir pencerede çekimser kalmadı.

## Nasıl okunmalı

- **Denetimli modeller kampanyayı öğrendi.** Bot olaylarının ikisi aynı araç, aynı saldırgan ve aynı cihazlardır. Biri eğitimde varken diğeri bulunur; ikisi de yokken LightGBM 2.711 pencerenin 4'ünü bulur.
- **Sel tespiti model gerektirmiyor.** Tek başına paket hızı, istatistiksel modelle aynı sayıda saldırı penceresi yakalar.
- **Bot trafiği "sıra dışı" değil.** İstatistiksel model ve Isolation Forest onu hiç yakalayamadı.
- **Isolation Forest, HOIC'i kaçırdı.** Birkaç özellikte aşırı uç olmak, puanı eşiğin üstüne taşımaya yetmedi.

## Ayar denemeleri ve kontroller

Her aile için iki ek ayar, her katta denendi. Hiçbiri seçimde kullanılmadı ve yukarıdaki tabloyu nitelikçe değiştirmedi.

| Kontrol | Sonuç |
|---|---|
| Karıştırılmış etiketle LightGBM | Altı katın beşinde 0, birinde 10 / 1.623 |
| Yalnız "hangi özellik eksik" bilgisiyle LightGBM | Hiç saldırı bulmadı |
| Referanstan internet denemesi görülen pencereleri çıkarmak | İstatistiksel model aynı; Isolation Forest LOIC'te 29'dan 14'e düştü |

## Açıklanabilirlik

| Aile | Yöntem | En etkili özellikler |
|---|---|---|
| LightGBM | Modelin kendi katkı değerleri | `packets_per_second` (kazancın %70'i), `tcp_attempts_out`, `remote_hosts_contacted` |
| Random Forest | Ağaç önemi; pencere başına tek özelliği ortancaya çekme | `packets_per_second`, `tcp_attempts_out`, `attempts_out_refused_share` |
| Isolation Forest | Pencere başına tek özelliği ortancaya çekme | Bot: `tcp_attempts_out`; sel: `packets_per_second`, `udp_packet_share` |
| İstatistiksel | Puanın kendisi | LOIC: `packets_per_second`; HOIC: `tcp_attempts_in` |

Ortak yanlış alarm nedeni: normal cihazın dışa doğru bağlantı denemeleri veya yüksek bayt hızı. İlişkili özellikler önemi paylaşır; bunlar neden değil, modelin kullandığı ipuçlarıdır.

**Veri kayması:** İki günün normal pencereleri arasında hiçbir özellik 0,9 ayrılabilirlik sınırını geçmedi. Bu yalnız aynı ağ için geçerlidir. Önceki aşamada ağ değişince modeller çökmüştü.

## İleri araştırma önerisi

Üstünlük ilan edilmiyor; etiketler buna yetmez.

| Aile | Öneri | Gerekçe |
|---|---|---|
| LightGBM | **Sürsün**, bağımsız veri şartıyla | Bilinen davranışı öğrenebiliyor, pencere başına 0,36 ms, açıklaması doğrudan |
| İstatistiksel | **Sürsün**, hacim sapması için referans | Şeffaf, 2 KB, görmediği seli de yakaladı; ama paket hızını geçmedi |
| Random Forest | Karşılaştırma için kalsın | LightGBM'e benzer, daha yavaş (9 ms) |
| Isolation Forest | Bu hâliyle ilerlemesin | HOIC ve bot olaylarını kaçırdı; referans verisine duyarlı |
