# Veri Kökeni Raporu · DETECT-01B

21 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `00c46bc`

Bu rapor yerel araştırma kayıtlarının salt okunur envanteridir. Hiçbir dosya değiştirilmedi, silinmedi ya da diske açılmadı. Yeni veri indirilmedi. Fiziksel yakalama, ağ üzerinden replay ve aktif tarama yapılmadı.

## 1. Kaynak bütçesi

| Kaynak | Ölçülen | Karar |
|---|---|---|
| `C:` boş alan | 29 GB (%95 dolu) | `part_1` açık hâli 18,3 GB. Diske çıkarma diski %98'e taşır, bu yüzden **yapılmadı**. |
| Boş RAM | 4,4 GB / 16 GB | Okuyucu en çok 1 MiB sıkıştırılmış ve 4 MiB açılmış veri tutar. Değerlendirme süreci 64 MB çalışma kümesiyle ölçüldü. |

Bütün okuma `research/detection/deflate_pcap.py` ile bellekte, akış hâlinde yapılır. Kaynak dosya `rb` kipinde açılır, bayt yazılmaz. Testler dosyanın SHA-256 değerinin ve değişiklik zamanının okumadan sonra aynı kaldığını doğrular.

## 2. `.deflate` biçimi

- Dosyalar zlib (`78 xx`) ya da gzip (`1f 8b`) başlığı taşımıyor. İlk baytlar `ec bd`, `ec fd`.
- `download-manifest.json` her üye için `method: 8` kaydediyor. Bu, ZIP'teki DEFLATE yöntemidir.
- Üyeler yayıncının `pcap.zip` arşivinden bayt aralığıyla (`data_start`–`data_end`) kesilmiş **ham DEFLATE akışlarıdır**.
- Doğrulama yöntemi: `zlib.decompressobj(-15)`. Açılan veri pcap başlığı `d4c3b2a1` ile başlar (v2.4, Ethernet).
- Çapraz kontrol: `capEC2AMAZ-O4EL3NG-172.31.69.10.deflate` açılınca, aynı klasördeki önceden açılmış `.pcap` ile bayt bayt aynı çıkar (SHA-256 `a9809e5f…69b60`).

## 3. Bütünlük

Her üye için üç denetim yapıldı:

1. sıkıştırılmış dosyanın SHA-256 değeri manifestle karşılaştırıldı,
2. üye sonuna kadar açıldı ve CRC-32 hesaplandı,
3. açılmış boyut ZIP merkez dizinindeki değerle karşılaştırıldı.

| Grup | Üye | Sıkıştırılmış | Açılmış | SHA-256 | CRC-32 | Boyut |
|---|---|---:|---:|---|---|---|
| paket_b | `capEC2AMAZ-O4EL3NG-172.31.69.26` | 28.320.019 | 48.385.666 | ✓ | ✓ | ✓ |
| paket_b | `…172.31.69.26a` | 9.806.860 | 13.122.020 | ✓ | ✓ | ✓ |
| paket_b | `…172.31.69.29` | 48.853.432 | 76.878.855 | ✓ | ✓ | ✓ |
| paket_b | `…172.31.69.30` | 49.310.413 | 78.349.250 | ✓ | ✓ | ✓ |
| paket_c | `UCAP172.31.69.28 part 1` | 2.051.148.639 | 18.275.068.082 | ✓ | ✓ | ✓ |
| paket_c | `UCAP172.31.69.28 part 2` | 265.136.925 | 2.123.980.800 | ✓ | ✓ | ✓ |
| paket_c | `capEC2AMAZ-O4EL3NG-172.31.69.10` | 45.740.004 | 63.392.864 | ✓ | ✓ | ✓ |

- `part_1` 61,8 saniyede, diğer üyeler 6 saniyenin altında açılıp doğrulandı.
- Sonuç: yedi üyenin yedisi de bozulmamış ve kesilmemiş.
- Kesik bir üye, sonda fazladan bayt, CRC farkı ve boyut farkı okuyucuda hata olarak yükselir. Kısmi okuma bütünlük onayı sayılmaz.

## 4. Kaynak ve lisans

| Veri | Yayıncı ve URL (manifestten) | Lisans durumu |
|---|---|---|
| CSE-CIC-IDS2018 21 Şubat (`paket_c`) | Canadian Institute for Cybersecurity ve CSE. `cse-cic-ids2018.s3.ca-central-1.amazonaws.com/Original Network Traffic and Log data/Wednesday-21-02-2018/pcap.zip` | **Doğrulanmadı.** Depoda yayıncının kullanım koşullarına ait yerel bir kayıt yok. Araştırma amaçlı kullanılıyor, yeniden dağıtılmıyor. Yayın veya ticari kullanımdan önce koşullar yayıncı sayfasından okunmalı. |
| CSE-CIC-IDS2018 2 Mart (`paket_b`) | Aynı kova, `Friday-02-03-2018/pcap.zip` | Aynı durum |
| CTU-13 Sc6 ve Sc12 (`paket_a`) | `mcfp.felk.cvut.cz/publicDatasets/CTU-Malware-Capture-Botnet-47` ve `-53` | **Doğrulanmadı.** Yerel kayıt yok. |
| CICIDS2017 kesitleri | CIC. LIVE-02/DETECT-01A replay girdileri. | **Doğrulanmadı.** |
| UNSW-NB15 | `docs/ml/dataset-catalog.md` | Kayıtlı: akademik kullanım serbest, ticari kullanım yazar onayı ister. |

- Manifest 3.452.336.127 baytın indirildiğini kaydediyor.
- İndirmeden önce 112,5 GB, sonra 108,7 GB boş alan vardı.
- İndirme 7 Aralık 2026'da, kullanıcının Paket A/B/C onayıyla yapıldı (`V1_BOTNET_DDOS_NEXT_DATA_ACCEPTANCE_TR.md`).

## 5. Etiket kökeni (`paket_c_windows.json`, SHA-256 `46b5918a…`)

- 5 saniyelik hedef pencerelerinin her biri bir `context` etiketi taşır: `Benign`, `Embargo`, `DDoS-LOIC-UDP` ya da `DDoS-HOIC`.
- Etiketler **yayıncının saldırı takvimindeki saat aralıklarından** türetilmiş. Pencere zamanları bu aralıkların UTC'ye (+4 saat) çevrilmiş hâline denk düşüyor:
  - LOIC-UDP takvimi 10:09–10:43, etiketli pencereler 14:09:00–14:43:05 UTC.
  - HOIC takvimi 14:05–15:05, etiketli pencereler 18:05:10–19:05:05 UTC.
- `Embargo`, aralık sınırlarının çevresindeki pencerelerdir. Değerlendirmelerde dışarıda bırakılır.
- `ben10` (`172.31.69.10`) gün boyu yalnızca `Benign` etiketlidir (12:29:55–21:30:10 UTC). Bu host'un saldırı almadığı varsayımı ayrıca doğrulanmadı.
- **Köken boşluğu:** Bu dosyayı üreten betik depoda ve yerel klasörde yok. Yalnızca çıktısı var. Etiketin yeniden üretilmesi takvim aralıklarının ve kurban seçiminin (`172.31.69.28`) yeniden kurulmasına bağlı.
- Kurban adresi önceki çalışmadan alındı. Yayıncının akış CSV'leri yerelde olmadığı için bağımsız olarak doğrulanmadı.

| Bölüm | Bağlam | 5 sn pencere | Paket | Pencere başına en çok paket | Aralık (UTC) |
|---|---|---:|---:|---:|---|
| p1 (`part_1`) | Benign | 569 | 1.197 | 34 | 12:32:50–14:06:55 |
| p1 | Embargo | 21 | 2.633.911 | 487.461 | 14:07:00–14:43:40 |
| p1 | DDoS-LOIC-UDP | 409 | 200.384.252 | 504.170 | 14:09:00–14:43:05 |
| p2 (`part_2`) | Benign | 999 | 3.209 | 37 | 17:55:45–21:29:40 |
| p2 | Embargo | 32 | 34.235 | 5.593 | 18:03:10–19:07:05 |
| p2 | DDoS-HOIC | 692 | 5.384.915 | 10.031 | 18:05:10–19:05:05 |
| ben10 | Benign | 4.776 | 93.223 | 2.274 | 12:29:55–21:30:10 |

Kurbanın (`p1`, `p2`) "Benign" pencereleri pencere başına en çok 34–37 paket içerir. Saldırı pencereleriyle aradaki hacim farkı 100 ile 15.000 kat arasındadır. Bu nedenle bu veri bir sınıflandırıcının ayırma gücünü değil, yalnızca hacim kuralının tetiklenip tetiklenmediğini gösterebilir.

## 6. Önceki kullanım

| Kullanım | Belge | Sonuç |
|---|---|---|
| Faz 5B UDP/ICMP gölge değerlendirmesi | `deploy/professional-live/evaluate_udp_icmp_shadow.py` | Pencere özetleri kullanıldı |
| Faz 5B C0–C3 karşılaştırması | `docs/evidence/threat-detection-phase5b/ddos_c0_c3.py` | `2018_HOIC`, `2018_LOIC_UDP` |
| Pencere modeli denemeleri | `paket_c_ddos_results.json` | LOIC→HOIC AUC 0,965 ama eşikte recall 0. HOIC→LOIC AUC 1,0. 2018→2017 AUC 0,50–0,59. |
| multinet D1–D4 | DETECT-01A | Tümü `genuinely_new_test: false` |

**Sonuç:** CSE-CIC-IDS2018 21 Şubat verisi bu projede defalarca incelendi, eşik ve model seçimlerinde kullanıldı. Bağımsız test verisi değildir, **geliştirme verisi** olarak işaretlenir.

## 7. Sızıntı riski

- **Kimlik sızıntısı.** Saldırı etiketi yalnız kurban `172.31.69.28` üzerinde, normal trafik ise büyük ölçüde başka bir host'ta (`.10`). Adres ya da host özelliği kullanan bir model etiketi adresten öğrenir.
- **Zaman sızıntısı.** Etiket saat aralığıdır. Günün saatiyle ilişkili herhangi bir özellik etiketi taşır.
- **Oturum sızıntısı.** Her saldırı tek bir oturumdur: tek LOIC-UDP ve tek HOIC çalıştırması. Aynı oturumun pencereleri hem eğitim hem test bölümüne düşerse sonuç şişer. Önceki LOIC/HOIC ayrımları oturum düzeyinde ayrıydı, ama aynı Benign pencereleri iki tarafta da kullanıldı.
- **Hacim ayrışması.** Benign ile saldırı arasındaki uçurum, gerçek ağdaki zor negatifleri (flash crowd, yedekleme) temsil etmez.

## 8. Diğer veri kümeleri

| Veri | Yerelde | Birim | Etiket kökeni | Not |
|---|---|---|---|---|
| CICIDS2017 dos/ddos/portscan kesitleri | `replay-inputs` | paket, 15 sn | yayıncı takvimi | yalnız kurban görünümü, başlık düzeyi |
| CICIDS2017 Cuma uzatılmış | `ddos_friday_extended.json` | 5 sn pencere | takvim | en çok 4 görünür kaynak |
| CSE-CIC-IDS2018 2 Mart Botnet (`paket_b`) | 4 üye, bütün | akış | takvim ve kurban adresi | Bu turda ayrıca değerlendirilmedi |
| CTU-13 Sc6, Sc12 (`paket_a`) | binetflow ve pcap.bz2 | akış | binetflow etiketleri, bilinen enfekte host adresinden | Host tabanlı etiket |
| UNSW-NB15 | katalogda | Zeek conn | yayıncının ground-truth dosyası | Canlı sensör bu şemayı üretmiyor |
