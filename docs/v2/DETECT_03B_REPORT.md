# DETECT-03B · Yanıt Gözlemi

23 Aralık 2026 · Yalnız gözlem. **Alarm kuralı, eşik, önem derecesi ve kota değişmedi.**

## Sonuç

`single_source_flood` alarmının yanında artık, aynı 10 saniyelik pencerede bağlantı denemelerinin kaçının yanıt aldığı görünür. Karara girmez (`usedInDecision: false`).

**B14 açık: UNRESOLVED.** LIVE-03'teki alarmın paketleri saklanmadı; bu ölçüm geriye dönük hesaplanamaz. Yeni ölçüm o alarmın doğru ya da yanlış olduğunu söylemez.

## Sözleşme `agnobet-reply-observation-v1`

Kapsam: bir kaynak → hedef çifti, bir pencere, yalnız TCP.

| Alan | Anlamı |
|---|---|
| `synPackets` | Kuralın saydığı SYN paketleri |
| `attempts` | Farklı (kaynak port, hedef port) çiftleri. Port yeniden kullanılırsa bir kez sayılır, yani alt sınırdır |
| `repeatedSyn` | Aynı denemenin sonraki SYN paketleri |
| `evaluable` | İlk SYN'i pencere bitmeden en az 1 sn önce gelen denemeler. Payda budur |
| `replied` | Bunlardan hedeften SYN+ACK veya RST alanlar |
| `accepted` / `refused` | SYN+ACK görülen / yalnız RST görülen |
| `completed` | SYN+ACK sonrası kaynaktan ACK görülen (el sıkışma) |
| `peerData` | Tamamlanıp hedeften veri gelen |
| `replyShare` | `replied / evaluable` |

Oran bilinemiyorsa **0 değil `null`** yazılır ve nedeni verilir: pencere eksik, kapasite doldu, deneme yok, ters yön görülmedi, değerlendirilebilir deneme yok.

Kayda adres veya port eklenmez. Portlar yalnız açık pencerede bellektedir.

## Neyi kanıtlamaz

- Yüksek yanıt oranı trafiğin zararsız olduğunu göstermez. Ayakta kalan bir hizmet saldırı altında da yanıt verir.
- Düşük oran saldırı kanıtı değildir. Kapalı bir hizmet veya kayıp paket aynı görünür.

## Karar eşdeğerliği

Eski motor `5f379a5` ile yenisi aynı paketleri okudu. Sinyaller, sırası ve alarm kararları karşılaştırıldı.

| Girdi | Paket | Sinyal | Fark |
|---|---:|---:|---|
| hide_and_seek | 1.686.291 | 286 | Yok |
| muhstik | 496.959 | 1.435 | Yok |
| hakai | 23.623 | 256 | Yok |
| torii | 50.156 | 0 | Yok |
| mirai | 233.865 | 27 | Yok |
| hue_bridge | 21.664 | 3 | Yok |
| echo_dot | 398.312 | 0 | Yok |
| connection_spray (sentetik) | 390.000 | 3 | Yok |
| spoofed_udp (sentetik) | 400.000 | 4 | Yok |
| pressure_then_quiet (sentetik) | 428.000 | 40 | Yok |
| Kurulmuş 23 laboratuvar girdisi | – | 10 | Yok |

Bu tablo **aynı davranışı** gösterir, tespit başarısını değil.

## Maliyet

| Girdi (ikişer koşu) | Eski motor | Yeni motor |
|---|---|---|
| muhstik, µs/paket | 53,6 – 54,3 | 56,0 – 56,6 |
| muhstik, p99 µs | 129 – 131 | 136 – 137 |
| muhstik, en yüksek bellek | 83 MiB | 82 MiB |
| connection_spray, µs/paket | 53,2 – 53,4 | 54,7 – 55,4 |
| connection_spray, p99 µs | 89 – 90 | 92 – 97 |
| connection_spray, en yüksek bellek | 123 – 124 MiB | 132 MiB |

Yani paket başına yaklaşık **%3–4 ek işlem**, yoğun bağlantı girdisinde yaklaşık **8–9 MiB ek bellek**. İlk ölçüm başka komutlarla çakıştığı için tablo, tek başına yapılan ikinci ölçümdendir.

Çevrimdışı, tek süreç, tek bilgisayar. Canlı yakalama kapasitesi değildir. Bellek kendi sınırıyla tutulur: açık pencerede en çok 20.000 deneme; motorun ortak bütçesine dokunmaz.

## DETECT-02B uyumu

`final-2` kuralları ve hedefleri mühürler; bunlar değişmedi. Motor dosyası değişti, karar eşdeğerliği yukarıdadır. Önceki [uyum incelemesine](DETECT_02B_COMPATIBILITY_REVIEW.md) göre yeni mühür gerekmez, ama koşudan önce motor özeti kayda yazılmalıdır.

## Testler

- `test_detect03b.py`: 22 (sınırlar, eksik pencere, ters yön, kapasite, eski motorla eşlik).
- `test_live04a.py`: eklenen sınır testleriyle birlikte geçti.
- Windows takımının tamamı: 938 geçti, 19 atlandı.
- Arayüz: `reply-facts.test.tsx`, `stop-paths.test.tsx`.

Kanıt: [`engine-parity.json`](../evidence/detect-03b/engine-parity.json) · Betik: `research/detection/reply_parity.py`

## Sonraki karar

Yanıt oranını kurala katmak için etiketli, bağımsız normal ve saldırı verisi gerekir. O zamana kadar gözlem olarak kalır.
