# DETECT-01A · Tespit benchmark sonuçları

**Precision, recall, F1 ve PR-AUC raporlanmadı.** Ön kayıtlı metrik kapısı hiçbir veri kümesinde geçmedi. Aşağıdaki sayılar tally'dir, oran değildir. Paket, akış ve olay bazlı sonuçlar karıştırılmadı. Bu çalışmada yalnız **hedef-pencere** birimi kullanıldı.

## Komutlar

```powershell
$env:AGNOBET_SKIP_INTEGRATION='1'
.venv/Scripts/python -m research.detection.flood_benchmark                 # yalnız sentetik
.venv/Scripts/python -m research.detection.flood_benchmark --recorded      # + Git dışı özel kesitler
.venv/Scripts/python -m research.detection.flood_benchmark --recorded --time
.venv/Scripts/python -m pytest -q research/detection/tests/test_detect01a.py
```

Zamanlamasız çıktı deterministiktir. Kayıtlı kopya `docs/evidence/detect-01a/flood-benchmark.json`, LF satır sonlarıyla Git içeriği SHA-256 `ebe30d4fcdb399ac3aa662582a442358eceda7d70323055b41cdb799e997d1c2` (`git show HEAD:<yol> | sha256sum`). Son kodla yeniden üretildi ve bayt bayt aynı. Adres veya port değeri içermez (`test_report_carries_no_addresses`). Kesitler yoksa kayıtlı bölüm `unavailable` döner. Başka dosya yerine konmaz. Pinli özet uyuşmazsa çalışma hata verir.

## Ön kayıtlı metrik kapısı

`flood_benchmark.METRIC_GATE` herhangi bir koşudan önce yazıldı. Oranlar yalnız hepsi sağlanırsa hesaplanır:

| Koşul | Değer |
|---|---|
| Etiket kaynağı | Dedektörü yazandan bağımsız (`independent`) |
| Pozitif birim | ≥ 30 |
| Negatif birim | ≥ 30 |
| Bağımsız kayıt | ≥ 2 farklı SHA-256 |

Bu kapı yalnız "sayı yazılabilir mi" sorusunu cevaplar. Kabul kriteri değildir. Kabul ölçütleri [benchmark protokolünde](detection-research/BENCHMARK_PROTOCOL.md) ve DDoS ön kaydındadır (≥300 etkin pencere, ≥7,4 saat benign).

Sayım kuralları: `candidate` pozitif tahmindir. Pozitif etiketli birimde çekimserlik FN'ye, negatifte TN'ye yazılır ve ayrıca `abstainedPositive`/`abstainedNegative` olarak görünür. `ambiguous` etiketli birimler TP/FP/TN/FN'ye girmez, yalnız çekimser veya kesin karar olarak sayılır. Sınıf doğruluğu yalnız TP birimlerde ölçülür. `flood_unattributed` sınıf belirsizliği sayılır, yanlış sayılmaz. PR-AUC için sürekli skor yok.

## Sonuçlar

### A · Sentetik uygunluk (13 hedef-pencere, etiket kurgudan)

| Mekanizma | TP | FN | FP | TN | Çekimser pozitif | Belirsizde kesin | Doğru sınıf | Yanlış sınıf | Sınıfsız | Çekimserlik | Metrik kapısı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V1 | 6 | 3 | 0 | 3 | 1 | 1 | 4 | 1 | 1 | 1/13 | NOT_MET |
| Gölge | 8 | 1 | 0 | 3 | 1 | 0 | 7 | 0 | 1 | 2/13 | NOT_MET |

Engeller: `label_source_constructed`, pozitif 9 < 30, negatif 3 < 30. Senaryo listesi ve gerekçesi [DoS/DDoS raporunda](DOS_DDOS_VALIDATION_REPORT.md).

### B · Kayıtlı CICIDS2017 kesitleri (4 hedef-pencere, 2 kayıt, kesit düzeyi etiket)

| Mekanizma | TP | FN | FP | TN | Çekimser pozitif | Doğru sınıf | Yanlış sınıf | Sınıfsız | Metrik kapısı |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---|
| V1 | 2 | 2 | 0 | 0 | 0 | 0 | 2 | 0 | NOT_MET |
| Gölge | 2 | 2 | 0 | 0 | 1 | 0 | 0 | 2 | NOT_MET |

Engeller: kesit düzeyi etiket bağımsız pencere etiketi değil, pozitif 4 < 30, negatif 0 < 30. Negatif kontrol yok. İki yöntem de aynı iki DDoS penceresini aday sayıyor. DoS kesitinin iki penceresi ikisinde de kaçıyor. Fark yalnız sınıf ve kanıt yeterliliği bildiriminde.

### C · Etiketsiz Cuma DDoS özeti (69 pencere × 5 sn)

Yalnız tanımlayıcı: görünür kaynak en fazla 4, 20 ve üstü kaynaklı pencere 0, pencere başına en fazla 4.407 paket. Pencere etiketi yok. Hiçbir oran hesaplanmadı.

## Çevrimdışı karar gecikmesi

Bu ölçüm **canlı tespit gecikmesi değildir**. Bellekteki sentetik paketlerin işlenme süresidir. Paket yakalama, sürücü kuyruğu, pencere kapanışını bekleme, alarm motoru, HTTP/SSE ve arayüz dahil değildir. 20 tekrar, bir ısınma. Windows 11 10.0.26300, CPython 3.12.16, AMD Family 25 Model 68. Makine yükü sabitlenmedi.

| Senaryo | V1 hattı p50 ms | V1 en çok | Gölge p50 ms | Gölge en çok |
|---|---:|---:|---:|---:|
| ddos_behind_nat | 254,0 | 288,3 | 46,7 | 95,6 |
| ddos_syn_32 | 413,1 | 563,0 | 57,9 | 107,3 |
| ddos_udp_unsolicited | 383,9 | 507,9 | 56,8 | 98,7 |
| dos_syn_distinct | 204,9 | 378,4 | 58,5 | 70,0 |
| dos_syn_repeated | 179,9 | 317,6 | 34,4 | 61,4 |
| dos_truncated_record | 55,3 | 72,0 | 9,9 | 10,4 |
| flash_crowd_answered | 985,2 | 1.095,5 | 199,1 | 216,3 |
| icmp_single_source | 444,6 | 676,4 | 144,9 | 152,9 |
| icmp_single_source_warm | 451,2 | 607,5 | 146,2 | 159,3 |
| tcp_bulk_transfer | 369,4 | 385,6 | 79,2 | 88,6 |
| udp_download_requested | 202,0 | 226,6 | 41,9 | 47,2 |
| udp_replies_missing_requests | 222,6 | 275,5 | 41,9 | 45,3 |
| udp_unrelated_reverse_port | 214,7 | 230,8 | 42,1 | 47,3 |

**Karşılaştırılamaz.** V1 sütunu PCAP ayrıştırma ve bütün Windows dedektörlerini (tarama, DNS, beacon, yükleme, kimlik, üç flood) içerir. Gölge yalnız flood kanıtını, hazır kayıtlar üzerinde tek hedef için hesaplar. Gölgenin daha hızlı olduğu sonucu çıkarılamaz.

## Mevcut motor için ölçülebilir olanlar

- Sentetik senaryolarda V1 kararları tekrar üretilebilir ve testte donduruldu.
- Kayıtlı DDoS kesitinde V1 iki pencerede `single_source_flood` adayı üretiyor. DoS kesitinde aday yok.
- [PAR-005 benchmark](detection-research/BENCHMARK_PROTOCOL.md) ana motor için 837 olaylık sentetik koşuda yedi beklenen kural ve üç negatif kaynakta sıfır isabet bildiriyordu. Bu oturumda yeniden çalıştırma sonucu [DETECT-01A raporunda](DETECT_01A_REPORT.md).
- 30 dakikalık Wi-Fi defterindeki DDoS gölge adayı payda sorunları PAR-005'te açıklandı. Etiket olmadığından FP sayılamaz.

Yukarıdakilerin hiçbiri genelleştirilebilir başarı oranı değildir.
