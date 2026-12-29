# PAR-007 · Tespit motoru ve çalışma zamanı hazırlığı

| Durum | Karar |
|---|---|
| TECHNICAL_STATUS | PARTIAL |
| REAL_NETWORK_STATUS | NOT_VERIFIED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

**Dal** `v2/detection-research`. Başlangıç `9b8f2c8fe58ffafd5c114055b9dfa472a92e8280`. Kaynak ve test teslimi `faacf5a7bf5b7b7bcf067c7366aaba7d4e613810`. Dört belgeyi ekleyen son commit’in tam SHA’sı aşağıdaki komutla alınır. Belge kendi Git nesne kimliğini içine yazamaz.

```powershell
git log -1 --diff-filter=A --format=%H -- docs/v2/detection-research/PAR_007_REPORT.md
```

Çevrimdışı kabul seçiminde **380 test geçti**. Yeni bileşenlerin statik kontrolleri temiz. Değişen eski Windows dosyalarında tam kapsamlı statik denetim açıkları sürüyor. Yeni kalite sağlayıcısı henüz paket ve ortak API’ye bağlanmadı. Fiziksel doğrulama, operasyonel model kabulü ve üretim onayı verilmedi.

## Kaynak ve davranış değişiklikleri

Aşağıdaki ilk altı satırda kök dizin `deploy/professional-live/`.

| Dosya | Uygulama ve kanıt |
|---|---|
| `live_ids.py`, `live_alerts.py` | `detector_state` matrisin iç görünümünü verir. UDP/ICMP aday metni, gölge bayrağı ve gerçek karar eşlendi. Kalite bilgisi eksikse çekimserlik uygulanır. Sekiz izin, sıfır fiziksel doğrulama. Eşik ve kaynak listesi değişmedi. |
| `model_lab.py`, `soc_engine.py`, `server.py` | Liste, ayrıntı ve sağlık tutarlı biçimde deneysel kayıtları sayar. Hatalı paketler sayılmaz. Detayda gerçek eşik kontrolleri mevcut. Ana API ve ana kayıt sistemi salt okunur referans olarak kullanıldı. |
| `capture.py`, `live_measurement.py`, `live_validation.py` | Kapanan pencere kalitesi, karar sonucu, ilk-son paket süresi, epizot, eksik veri ve bağımsız inceleme ayrıldı. V3 dosyası, V2 ayrıntı uyumluluğu ve V1/V2 salt okunur tüketimi. Aynı kimlikle üzerine yazma reddedilir. |
| `capture_quality.py` | Oturum bazlı saf sayaç sağlayıcısı, geçerlilik, fark, reset, sağlık ve önerilen captureLoss görünümü. Fiziksel sistemi açan bağımlılık yok. |
| `test_live_measurement.py`, `test_threat_detection_phase5b.py` | Yeni kayıt ve eski ayrıntı uyumu, maskeleme, iki gerçek motor kararı ve UDP izin kontrolü. |
| `test_ml_registry_page.py`, `test_soc_engine_and_api.py` | Deneysel durum ve başarısız birleşik kapı beklentisi. Model dosyaları için isteğe bağlı salt okunur test kökü. HTTP entegrasyon testi güncellendi, çalıştırılmadı. |
| `research/detection/benchmark.py` | Sürümlü JSON, ortam, kaynak, girdi ve kod özeti, süre, kontrol sonuçları, açık atlama ve hata çıkışı. Başarı için referans sonuçları ve isteğe bağlı koşuda çift teslim ile ters sıralama doğrulanır. |
| `research/detection/tests/test_runtime.py`, `research/detection/tests/test_quality_benchmark.py` | 19 çalışma zamanı ve 12 kalite/benchmark testi. |
| `docs/v2/detection-research/` | Bu rapor, [tespit durumu](DETECTION_STATE_CONTRACT.md), [yakalama kalitesi](CAPTURE_QUALITY_CONTRACT.md) ve [entegrasyon devri](PAR_007_INTEGRATION_HANDOFF.md). |

## Bulgular

- **AlertEngine.** UDP ve ICMP için bellekte oluşturulan aynı girdi sinyal, açıklama, matris ve motor düzeylerinde sınandı. İzinli çevrimdışı aday alarm oluşturdu, canlı sayım sıfır kaldı. Tekrar, yetersiz kalite, yanlış kaynak ve sahte kapı iddiaları sınandı. İzole laboratuvarın eski UDP sonucu fiziksel doğrulama veya ICMP başarısı sayılmadı.
- **Model Lab.** İki modelde izin listesi, dosya özetleri ve manifest denetimi geçti. Aşağıdaki değerler pinlenmiş raporlara ait. Çıkarım ve eğitim yapılmadı. Windows kontrol sonuçları ana `registry.evaluate_gates` ile aynı çıktı.
- **Ölçüm.** [Geçmiş anonim fiziksel kayıt](../../evidence/live-ids-next-acceptance/wifi-30min-ledger.anonymised.json) değiştirilmeden okundu. Dört DDoS adayı 348 × 5 sn nominal süreyle 8,2759 pencere/saat, 1.799,68 sn gözlemle 8,0014 pencere/saat verir. Toplu oran ve %95 aralığı aynı gözlem paydasını kullanır. Bağımsız yanlış alarm etiketi yok. Bu kayıt laboratuvar örneğine çevrilmedi. Eski oturumlar UDP/ICMP veya dağıtık yük gözlem süresine eklenmedi.
- **Sensör.** `capture.py` sürücü sayaçlarını sağlamıyor. Kuyruk, normalizasyon, ayrıştırma, tekrar ve işlem süresi ayrıca ölçülmeli. Farklı kapsamdaki sayılardan paket kaybı yüzdesi üretilmedi. Yeni ölçüm gözetim amaçlıdır, yakalama başlatmaz.

| Sabit rapor | PR-AUC | Recall | FPR | Windows eşliği | Birleşik kabul |
|---|---:|---:|---:|---|---|
| flow-bro-2026.11.1 | 0,77381 | 0,73878 | 0,002383 | başarısız | engelli |
| flow-csv-2026.11.1 | 0,93341 | 0,87495 | 0,005758 | başarısız | engelli |

## Test dökümü

| Ayrık seçim | Geçti |
|---|---:|
| Önceki ana uygulama birimleri | 236 |
| Önceki Windows IDS, dağıtık yük, Faz 5A/5B ve doğrulama | 58 |
| Önceki ağ yetkisi ve ölçüm | 17 |
| Önceki araştırma | 24 |
| Yeni araştırma regresyonları | 31 |
| Windows model kayıt testleri | 4 |
| Önceki seçimin dışında kalan HTTP dışı ölçüm testleri | 10 |
| **Toplam** | **380** |

[Önceki protokoldeki](BENCHMARK_PROTOCOL.md) 335 testin komutları aynı seçimlerle yeniden çalıştırıldı. Araştırma bölümünde önceki 24 testi saymak için `research/detection/tests/test_research.py` seçildi. Ek koşular aşağıdadır. `AGNOBET_TEST_MODEL_ROOT` bu makinede aynı deponun diğer çalışma ağacında bulunan `data/ml/models` dizinine ayarlandı. Yalnız sabit artefaktlar okundu. Veri, model ve geçmiş kanıt dosyaları değişmedi.

```powershell
$env:AGNOBET_SKIP_INTEGRATION='1'
$env:PYTHONPATH=(Resolve-Path deploy/professional-live).Path
# Gerekirse AGNOBET_TEST_MODEL_ROOT değişkenine mevcut yerel model dizinini ver.
.venv/Scripts/python -m pytest -q -rs --tb=short research/detection/tests/test_runtime.py research/detection/tests/test_quality_benchmark.py deploy/professional-live/test_ml_registry_page.py
.venv/Scripts/python -m pytest -q -rs --tb=short deploy/professional-live/test_live_measurement.py -k "not http and not ledger and not ddos_episodes and not validation_store_aggregates"
.venv/Scripts/ruff check research/detection deploy/professional-live/capture_quality.py
.venv/Scripts/ruff format --check research/detection deploy/professional-live/capture_quality.py
.venv/Scripts/python -m mypy research/detection deploy/professional-live/capture_quality.py --follow-imports=silent
```

**Statik sonuçlar.** Yukarıdaki altı dosyada tüm kontroller geçti. Aynı araçlarla karşılaştırılan 12 mevcut Windows dosyasında başlangıç → son Ruff 1.746 → 1.736 ihlal, biçim denetimi 12 → 12 dosya, strict Mypy 1.434 → 1.394 hata verdi. Bunlar temiz kabul edilmedi. Eski modüllerde uzun satırlar, test assertion kuralları, Türkçe karakter uyarıları, eksik tipler ve dinamik sunucu nitelikleri var. Kapsam dışı toplu biçimlendirme yapılmadı. `git diff --check` geçti.

## Tekrarlanabilirlik

Windows 11 AMD64, CPython 3.12.16, NumPy 2.5.4, pandas 3.1.1, Pydantic 2.14.3. Yerel, temiz, frontend hariç sparse checkout’ta `data/` yoktu. `uv sync --offline --locked --all-packages --python 3.12` ile ayrı ortam kuruldu.

```powershell
.venv/Scripts/python -m research.detection.benchmark
.venv/Scripts/python -m research.detection.benchmark --scenarios --time
```

1. Çekirdek komut temiz checkout’ta çıkış 0 verdi. 24 olay, bir imza girdisi, sıfır davranış sinyali ve 6 × 14 tanımlı eşit Zeek özelliği. İsteğe bağlı özel kayıt yokluğu JSON’da açıklandı. `--scenarios` zorunlu tutulunca eksik manifest için çıkış 1 ve `status=failed` alındı. Araştırma testleri bu ayrı checkout’ta **53 geçti, 2 atlandı**. Atlananlar yerel 837 olay ve model dosyalarına bağlıdır. Toplama ikinci kez eklenmedi.
2. Ana çalışma ağacındaki Git dışı `data/e2e-test/runs/ed147e2d03dc43b58c31e93847e42f47/` sentetik kaydıyla 837 kabul, yedi beklenen kural, üç negatif kaynakta sıfır isabet, çift teslimde 837 tekrar, ters sırada aynı özet. Kaynak kimliği ve etiketler özet denetimiyle korundu. Genel precision veya recall çıkarılmadı.
3. Bu koşudaki 100 sıcak bellek içi grup için p50 **58,0729 ms**, p95 **81,2718 ms**, CPU toplam **6.218,75 ms**, ayrı grupta Python tahsis tepesi **607.175 bayt**. Komut raporu süresi 6.955,263 ms. Disk, normalizasyon, yakalama, ağ, veri tabanı ve ekran süreleri grup ölçümüne girmez. Canlı uçtan uca gecikme null. Önceki ölçümle hızlanma iddiası yok.
4. Geçici QA checkout’ı `.venv/par007-qa-faacf5a/` altında Git dışında kaldı. Otomatik güvenlik incelemesi özyinelemeli temizliği engelledi. Dosya boyutlarının toplamı 616.757.861 bayt. Bu değer bağlantıların paylaştığı fiziksel disk alanından farklı olabilir.

## Açık kabuller

Fiziksel trafik, saldırı üretimi, Npcap oturumu, Windows ayrıcalıklı işlem ve güvenlik ayarı çalıştırılmadı. Gerçek motorlar, Docker/WSL, dış servisler, PostgreSQL/Redis, HTTP sunucusu, frontend, Windows paket ve uçtan uca entegrasyon testleri kapsam dışı kaldı. Sahte süreç ve bellek kayıtları fiziksel kabul sağlamaz.

[Devir belgesinde](PAR_007_INTEGRATION_HANDOFF.md) dal ayrışması, API sürümleme, V2-01B sınırları, sensör ve L2 gereksinimleri, veri bütçesi ve sonraki deneyler bulunuyor. Canlı karar ve model yetkileri korunuyor. Push veya merge yapılmadı.
