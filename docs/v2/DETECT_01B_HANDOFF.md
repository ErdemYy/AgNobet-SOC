# DETECT-01B · Devir

DETECT-01A çevrimdışı karşılaştırma altyapısını kurdu ama oran üretecek bağımsız veri bulamadı. DETECT-01B'nin ilk işi, yeni veri indirmeden yerelde zaten bulunan CSE-CIC-IDS2018 DDoS kayıtlarıyla metrik kapısını denemektir.

## Başlangıç

- Dal `integration/v2`. DETECT-01A kod commit'i `015653e9cea9dc7385c7b7d3ee4b89f3b4d3d8ae`. Belgeler sonraki commit'te.
- Önce oku: [DETECT-01A raporu](DETECT_01A_REPORT.md), [DoS/DDoS](DOS_DDOS_VALIDATION_REPORT.md), [benchmark](DETECTION_BENCHMARK_RESULTS.md), [ML hazırlığı](ML_RESEARCH_READINESS.md).
- Doğrula: `.venv/Scripts/python -m pytest -q research/detection/tests/test_detect01a.py` ve `python -m research.detection.flood_benchmark --recorded`. Çıktı `docs/evidence/detect-01a/flood-benchmark.json` ile aynı olmalı.

## Öncelikli görev · Yerel 2018 kayıtlarında kural kapısı

| Dosya (Git dışı, `%LOCALAPPDATA%\AgNobet\professional-soc-live\abc-botnet-ddos-20261207`) | SHA-256 |
|---|---|
| `paket_c_2018_ddos/UCAP172.31.69.28_part_1.deflate` | `962eabb24b6be0cffda441d5d01446dfa382b97fe09032ac0ad4d021372c079e` |
| `paket_c_2018_ddos/UCAP172.31.69.28_part_2.deflate` | `d72bab3246ccd8c32b9dd935592da39fe574b98faf013d0a09e7256a6c32ad8d` |
| `paket_c_2018_ddos/capEC2AMAZ-O4EL3NG-172.31.69.10.pcap` | `a9809e5f843e189a29b914aec535beaec6b3c18061db9b376d23f5ac24169b60` |
| `paket_c_2018_ddos/capEC2AMAZ-O4EL3NG-172.31.69.10.deflate` | `e8b02778b70baa44e694a779e310462dd9a26eb06a210478fe840b0d4a8799de` |
| `paket_c_windows.json` (5 sn pencere bağlamları) | `46b5918aad58c2a5b611a63462a4d4216b5255dcef744426296ae4aa42c19334` |

Pencere bağlamları: `p1` LOIC-UDP 409, benign 569, gömme 21. `p2` HOIC 692, benign 999, gömme 32. `ben10` benign 4.776. Görünür kaynak saldırıda en çok 13–14.

Adımlar:

1. `.deflate` biçimini ve bu dosyaları üreten aracı bul. Bu depoda `.deflate` okuyan kod yok. Kaynağı ve açma yöntemini doğrulamadan devam etme. Açılan PCAP'ın özetini kaydet.
2. Bağlam etiketlerinin yayıncı zaman aralığından mı türetildiğini doğrula. Öyleyse etiket kaynağı `schedule_context` olarak yazılır ve pencere düzeyi bağımsız etiket sayılmaz. Bu durumda kapı `label_source` nedeniyle yine geçmez. Bunu dürüstçe raporla. Kapıyı gevşetme.
3. Bu veriler D1–D4 deneylerinde daha önce incelendi. Sonuç "daha önce görülmüş veri" olarak işaretlenir. Eşik seçmek için kullanılamaz.
4. V1 ve gölgeyi 10 sn pencerede, hedef başına çalıştır. 5 sn bağlam etiketlerini 10 sn'ye eşleme kuralını koşudan önce yaz (ör. iki alt pencere aynı bağlamdaysa etiketli, aksi halde gömme). Gömme pencereler değerlendirilmez.
5. UDP kayıtları için yön kapsamı bildirimi ve kurban tarafı filtrenin iki yönü içerip içermediği kayıt kökeninden belirlenmeli. Belirlenemezse `unknown`.
6. Paket hızı: V1 bu makinede sentetik girdide saniyede yaklaşık on bin paket işledi. 2 GiB'lık kayıt saatler sürebilir. Arka planda, paket bütçesi ve ilerleme kaydıyla çalıştır.

Beklenen bulgu: 20 kaynak koşulu bu veride de sağlanmayabilir. O zaman dağıtık sınıf yine sınanamaz. Bu sonuç kabul edilebilir ve raporlanmalıdır.

## Diğer açık işler

- Gölgeyi çok hedefli pencereye genişlet. Bugün tek hedef inceliyor.
- Meşru trafik için uzun süreli, etiketli negatif kayıt yok. Gölgenin yanlış alarm yükü bilinmiyor.
- `ddos_relative_window` gölge kuralı ile `flood_shadow` aynı rapor tablosunda karşılaştırılmadı.
- [Açık politika kararları](DETECT_01A_REPORT.md#açık-operasyonel-politika-kararları) kullanıcı onayı bekliyor. Onaysız V1'e taşıma yok.
- `research/detection/tests/test_integ01.py` önceden var olan Ruff ve format borcu taşıyor.

## Yasak kalanlar

Fiziksel yakalama, aktif tarama, saldırı trafiği, ağ üzerinden replay, model eğitimi veya aktivasyonu, otomatik engelleme, Windows ve Npcap ayarları, alarm politikası değişikliği ve yeni veri indirmesi ayrı açık onay gerektirir. Önceki ağ izinleri geçerli değil. İzole lab için [DETECT-01A raporundaki ön kayıt](DETECT_01A_REPORT.md#sonraki-izole-laboratuvar-kabul-planı) taslaktır, izin değildir.
