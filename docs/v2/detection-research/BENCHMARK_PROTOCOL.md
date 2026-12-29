# PAR-005 · Tekrarlanabilir çevrimdışı değerlendirme

## Çalıştırma

Depo kökünde Windows PowerShell, CPython 3.12.16 ve `uv.lock` kullanıldı. İlk satır bağımlılıkları yerel önbellekten kurar. Önbellek eksikse çevrimdışı kurulum tamamlanmaz. Ölçüm betiği ağ, motor, model yükleme veya veritabanı kullanmaz.

```powershell
uv sync --locked --all-packages --python 3.12 --offline
.venv/Scripts/python -m research.detection.benchmark
.venv/Scripts/python -m pytest -q research/detection/tests
.venv/Scripts/ruff check research/detection
.venv/Scripts/ruff format --check research/detection
.venv/Scripts/python -m mypy research/detection --follow-imports=silent
```

Varsayılan JSON zamanlama içermez. `--time` 100 tekrarı ekler. İsteğe bağlı aşağıdaki komut ayrıca yerel 837 olaylık sentetik koşuyu gerektirir.

```powershell
.venv/Scripts/python -m research.detection.benchmark --scenarios --time
```

| Girdi | Kimlik ve sınır |
|---|---|
| `apps/ingest/tests/data/golden/` | Suricata 8.0.8, Zeek 9.0.1. Sentetik PCAP SHA-256 `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c`. |
| `docs/evidence/zeek-phase3c/run-manifest.json` ve `zeek-9.0.2-logs/` | Aynı PCAP'a ait farklı koşu. Yalnız sürüm karşılaştırmasına katılır. İkinci bağımsız örnek sayılmaz. |
| `docs/evidence/live-ids-next-acceptance/wifi-30min-ledger.anonymised.json` | V1, tek mixed oturum, 1.799,68 sn, 305.069 paket. Benign varsayımı. Ham trafik ve bağımsız etiket yok. |
| `data/e2e-test/runs/ed147e2d03dc43b58c31e93847e42f47/` | İsteğe bağlı Git dışı manifest, `suricata/eve.json` ve `zeek/*.log`. Sentetik senaryo PCAP SHA-256 `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5`. Bu komut PCAP'ı okumaz. |
| `apps/detector/config/detectors.toml` | Sürüm 2026.11.1, SHA-256 `202f77f0cc653b964ba6fe8bd114f477d0c7b6a5cb79afb636461a14cc20d023`. |

`research/detection/benchmark.py` dosya adı → SHA-256 haritasının sıralı JSON özetini denetler. İzlenen girdiler `7635db9d3c943aa256882c45bcfdeb1c2f0751c9f01e9eddac806f8a1a4eeb8c`, yerel senaryo `05320489f23fea4919104649455234309b57808da97cb9ebf189aa80d3213cd4`. Bunlar bu denetimin sabit referanslarıdır. Değişen girdiyi sessizce kabul etme. Yeni kaydı ayrı sürüm olarak incele. Yerel koşu yoksa testlerinden yalnız o koşuya bağlı olan atlanır, açıkça istenen `--scenarios` hata verir.

## Bu çalışma ağacında ölçülen sonuçlar

- Suricata 13/13 ve Zeek 11/13 normalleştirildi. Zeek files ve packet_filter atlandı. 24 olayda bir imza girdisi, sıfır davranış sinyali. İki Zeek sürümünün akışları tam zaman, taşıma ve yönlü beşliyle bire bir eşlendi. Belirsiz ve eksik eşleme reddedilir. Altı akış × 14 float32 özelliğin 84'ü tanımlı ve eşit. Birlikte tanımsız değerler başarıya yazılmaz. Bu sonuç eğitim-üretim eşliği değildir.
- İsteğe bağlı senaryoda 475 EVE ve 362 Zeek olayı, yedi beklenen kural, üç negatif kaynakta sıfır isabet. Çift teslimde 837 tekrar, ters sırada aynı kaynak/kural ve sinyal kimlik özeti. Ayrı olay/sinyal sayıları [denetimde](DETECTION_ENGINE_AUDIT.md). Etiket evreni tam tanımlı olmadığından bu sayıdan genel precision veya PR-AUC çıkarılmadı.
- `--scenarios --time` ölçümünde bir ısınma sonrası 100 × 837 olay. Grup başına p50 **79,6164 ms**, p95 **92,6572 ms**, toplam süreç CPU süresi **7.703,125 ms**. Ek bir grupta tracemalloc tepe **607.175 bayt**. Başlangıçta normalleştirilmiş olaylar bellekteydi. Süre motor oluşturma, process, finish, take ve çıktı özetini kapsar. Dosya okuma, normalleştirme, Redis/PostgreSQL, yakalama, gerçek zamanlı bekleme ve arayüz dahil değildir. Tracemalloc süreç RSS'ini ve bütün yerel kütüphane belleğini ölçmez. Zaman karşılaştırması için makine yükünü ve sürümleri sabitle, birden fazla süreçte tekrarla.
- `research/detection/peer_baseline.py` yalnız sentetik saatlik kümelerde denendi. Yeni hedef patlaması, bilinen hedeflerin dönüşü, olağan yüksek hacim, eksik/geçersiz geçmiş, kapsam değişimi ve paylaşılan adres testleri geçti. Ölçülmüş gerçek pozitif oranı yok.

### Yanlış alarm adaylarının paydası

| Seri | Değerlendirilen | İşaretli pencere | Ardışık satır grubu | Kayıtlı pencere saati başına | Gözlem saati başına |
|---|---:|---:|---:|---:|---:|
| ddos_relative_window | 348 | 4 | 2 | 8,2759 | 8,0014 |
| beacon_periodicity | 31 | 2 | 2 | 3,8710 | 4,0007 |
| portscan_behavior, single_source_flood | ayrı ayrı 181 | 0 | 0 | 0 | 0 |
| auth_abuse_rate, dns_anomaly, outbound_volume | ayrı ayrı 31 | 0 | 0 | 0 | 0 |

`live_validation.benign_summary` pencere sayısı × süre kullanır. `live_measurement.BenignLedger.report` saat alanını oturum süresine çevirirken yayımlanan oran ve aralık pencere tabanlı kalabilir. 348 × 5 = 1.740 sn, 31 × 60 = 1.860 sn. Oturum 1.799,68 sn. DDoS için 12 ısınma penceresi dışarıda. Kısmi zaman dilimleri ve boşluklar ayrımı etkiler. V1'de zaman ofseti yok. Ardışık satır gruplarını kesin epizot sayısı olarak kullanma. DDoS'ta tarihsel etkin örnek sayısı 61. `ValidationStore.aggregate` toplam saatleri bütün raporlardan topluyor. Bazı dedektörlerin bulunmadığı eski raporlar yeni dedektörün paydasını şişirebilir. Eski defterde UDP/ICMP ve distributed_flood ölçülmedi.

## Sonraki deneylerin ön kaydı

1. **Birim ve kapsam.** Akış, pencere, olay, epizot ve analiste gösterilen alarm için ayrı tablolar. Pozitif olayların başlangıç/bitiş, sensör, aktör, hedef ve sınıf eşlemesini önceden sabitle. Her alarm en çok bir olaya eşlensin. Ek alarmları ayrıca say. Etiketsiz veriyi TN olarak kullanma.
2. **Sızıntı.** Aynı PCAP, tekrar, bağlantının iki motor kaydı, örtüşen pencereler ve aynı kampanya aynı bölümde kalır. Eğitim, erken durdurma, kalibrasyon ve nihai test ayrılır. Zamanda ileri test ile ağ ve aile dışı test ayrı raporlanır. IP, dosya adı, tarih, senaryo kimliği ve etiket özellik olamaz. Dönüşümleri yalnız eğitimde öğren. Benign veriden ağ kimliği tahmini yüksekse aktarım iddiasını durdur.
3. **Özellik eşliği.** Yön, sayaç katmanı, süre birimi, eksik ve sıfır değer, kategori kodu, akış sonu, kırpma ve sürüm eşleşsin. İki yönde eşleşmeyen ve belirsiz örnek sayısı ile sınıfa göre uyumu bildir. Eşlik testi sonrası çalışma zamanı kapısı ayrıca gerekir.
4. **Başarım.** TP, FP, FN, TN, precision = TP/(TP+FP), recall = TP/(TP+FN), F1 = 2TP/(2TP+FP+FN), sınıf destekleri ve makro F1. Sıfır payda tanımsız. PR-AUC için `apps/ml/src/agnobet_ml/train.py` ile aynı average precision tanımı. Yalnız sürekli skor ve iki sınıf varsa raporla. Eşiği kalibrasyonda dondur. Brier, ECE, güvenilirlik dilimleri, çekimserlik nedenleri ve değerlendirilen payı göster. Çekimser pozitifleri uçtan uca kaçırma hesabında görünür tut.
5. **Alarm yükü.** FP/saat = bağımsız etiketlenmiş ve tekilleştirilmiş yanlış alarm / ilgili dedektörün gözlenebilir benign saati. Pencere FPR'si FP/(FP+TN). Ham aday, bastırma ve alarmı ayır. Oturum/ağ bloklarıyla %95 bootstrap aralıkları, uygun bağımsızlık varsayımında Poisson oran aralığı. Bir oturumdan ağlar arası belirsizlik çıkarma. Bağımlılık düzeltmesini ve etkin örnek sayısını ver. Kaçırmalarla birlikte gerçek gecikme, CPU, RSS ve kuyruk ölçümü [saha planında](REAL_NETWORK_VALIDATION_PLAN.md).
6. **Karar.** `deploy/professional-live/live_validation.py` PortScan için dört koşulda en az dört oturum, sekiz benign saat, on pozitif koşu, iki pencere içinde karar ve beş sessiz negatif kontrol ister. DDoS için `docs/evidence/threat-detection-phase5a/ddos-phase5b-preregistration.json` en az dört oturum ve 7,4 saat, ≥300 etkin pencere, üst %95 FPR ≤%1, üst %95 yanlış alarm ≤0,5/saat ve üç belirtilen kampanyada C0'a göre en çok iki puan recall kaybı ister. Kayıtlı karşılaştırma tek başına kabul sağlamaz. Kanıt zinciri, bağımsız inceleme ve kullanıcı kararı korunur.

## Çevrimdışı regresyon komutları

```powershell
$env:AGNOBET_SKIP_INTEGRATION='1'
.venv/Scripts/python -m pytest -q --tb=short -m "not live and not integration and not engines and not real_engine" apps/detector/tests/test_detectors.py apps/detector/tests/test_engine.py apps/ml/tests/test_pipeline.py apps/ingest/tests/test_ingest_normalize.py apps/correlator/tests/test_core.py apps/intel/tests/test_unit.py
$env:PYTHONPATH=(Resolve-Path deploy/professional-live).Path
.venv/Scripts/python -m pytest -q -rs --tb=short -m "not live and not integration and not engines and not real_engine" -k "not http_ids_routes and not rehearsal" deploy/professional-live/test_live_ids.py deploy/professional-live/test_distributed_flood.py deploy/professional-live/test_threat_detection_phase5a.py deploy/professional-live/test_threat_detection_phase5b.py deploy/professional-live/test_live_validation.py
.venv/Scripts/python -m pytest -q --tb=short deploy/professional-live/test_live_network.py deploy/professional-live/test_live_measurement.py -k "physical_live_is_blocked or network_identity or physical_decision or network_authorization_requires or running_physical_check or authorization_end_reason or ledger or ddos_episodes or validation_store_aggregates"
```

Windows testleri ayrıca Git dışı `data/runs/596049a42fd34173b3c3377437254190/`, senaryo koşusu, `data/e2e-test/fixtures/agnobet-detection-scenarios.pcap` ve `deploy/professional-live/test_live_ids.py` içindeki yerel CICIDS2017 replay girdilerini kullanabilir. Eksik koşu manifesti bazı mevcut testlerde doğrudan hataya yol açar. Gerçek motor koruması `conftest.py` etkin kalır.
