# AğNöbet 2.0 — PAR-008 teslim raporu

Windows arka ucunda oturuma bağlı kalite izleme, kapanış ve V3 kesinti işleme devrede. Yerel HTTP, alarm ve paket kontrollerinde **518 test geçti, 1 test atlandı**. Sürücü davranışı ve tam ürün dağıtımı doğrulanmadı.

| Durum | Sonuç | Kapsam |
|---|---|---|
| TECHNICAL_STATUS | PARTIAL | Eski statik borç ve tam paket kabulü açık |
| RUNTIME_INTEGRATION_STATUS | PASS | Windows yerel arka uç, sentetik süreç, kayıtlı replay, gerçek loopback HTTP ve izole Python arşivi |
| REAL_NETWORK_STATUS | NOT_VERIFIED | Fiziksel oturum yok |
| ML_ACTIVATION_STATUS | BLOCKED | Eğitim, aktivasyon veya operasyonel çıkarım yok |
| PRODUCTION_STATUS | NOT_APPROVED | Hedef sistem kabulü bekleniyor |

## Sürüm ve dosyalar

- Dal `v2/detection-research`. Başlangıçta çalışma ağacı temizdi. Başlangıç SHA `c20fb42cb260470ccf968681202cf540c6479532`.
- Test edilen kaynak ve fixture SHA `1b9d6decb84beac3215fde9e221cac7b5e8b3475`. Sonraki commit yalnız beş belgeyi ekler. Belgeyi içeren nihai teslim SHA'sı `git log -1 --diff-filter=A --format=%H -- docs/v2/detection-research/PAR_008_REPORT.md` komutuyla bulunur.
- `deploy/professional-live/` içinde `capture.py`, `capture_quality.py`, `server.py`, `capture_service.py`, `model_runtime.py`, `live_measurement.py`, `build.py` değişti. `runtime_contracts.py` eklendi.
- `research/detection/tests/test_par008.py` ve `research/detection/tests/fixtures/par008.json` eklendi.
- Bu rapor ve [çalışma zamanı](RUNTIME_INTEGRATION_REPORT.md), [Windows paketi](WINDOWS_PACKAGE_VALIDATION.md), [fiziksel kabul](PHYSICAL_NETWORK_READINESS.md), [Foundation devri](PAR_008_INTEGRATION_HANDOFF.md) belgeleri eklendi.

## İşlev ve sınırlamalar

- Kalite izleyici, yakalama oturumu kurulduğunda ve sona erdiğinde, ayrıca mevcut koruma döngüsünde pasif olarak örnek alır. Bozuk, kaybolan, bayat ve sıfırlanan sayaçlar ayırt edilir. Ölçülemeyen sürücü ve arayüz kaybı null kalır. Ölçülebilirlik fiziksel doğrulama sağlamaz.
- Koruma döngüsünde beklenmeyen hata artık yakalamayı durdurur. Kısmi başlangıç, işçi hatası ve kapanışta süreç, boru, zamanlayıcı ve sunucu kaynaklarının bırakılması güçlendirildi. V3 ölçümünde belirsiz kesinti güvenilir süreyi geçersiz kılar. Elde edilmiş sayılar korunur. Geçmiş V1/V2 kayıtlarına yazılmadı.
- HTTP ve SSE V1 korunuyor. Kalite, V3 ve deneysel ML uyarlayıcıları iç erişim içindir. Ortak API, frontend, veritabanı, ML kapıları, alarm yetkileri ve eşikler değiştirilmedi. Push ve merge yapılmadı.
- Aynı kanıt tekilleştirildi, farklı penceredeki tekrar aynı olayı güncelledi. Kalite gerilemesinde motor çekimser kaldı. NAT, tekrarlar ve eksik yön başlıca belirsizlikler. Kayıtlı DDoS kesitinde iki tek kaynak sinyali bir offline alarmda toplandı. Dağıtık sinyal görülmedi. Sentetik UDP örneğinde eksik istek yönü kalite kontrolünden geçebildi. Bu nedenle fiziksel saldırı başarısı veya yanlış pozitif oranı bildirilmiyor.

## Çalıştırılan kontroller

Windows 11 AMD64, Python 3.12.16. `pytest --collect-only` ile aynı seçimlerde 519 benzersiz test kimliği görüldü. Aşağıdaki sayımlar tekrar çalıştırmaları içermez.

| Seçim | Geçti | Atlandı |
|---|---:|---:|
| Önceki uygulama birimleri | 236 | 0 |
| Önceki IDS, dağıtık yük, davranış ve doğrulama | 58 | 0 |
| Yetki, ağ kimliği ve ölçüm alt kümesi | 17 | 0 |
| Önceki araştırma | 24 | 0 |
| PAR-007 çalışma zamanı, kalite, benchmark ve model kaydı | 35 | 0 |
| Ek ölçüm regresyonları | 10 | 0 |
| Paket politikası, modül listesi, kaynak bütünlüğü ve HTTP IDS | 84 | 1 |
| DDoS gölge pencereleri | 5 | 0 |
| Ek yetki ve sahte süreç yaşam döngüsü | 22 | 0 |
| Yeni PAR-008 | 27 | 0 |
| **Toplam** | **518** | **1** |

Önceki 380 test için [PAR-007 seçimleri](PAR_007_REPORT.md) kullanıldı. `AGNOBET_TEST_MODEL_ROOT` yalnız mevcut pinli yerel dosyaları okumak için ayarlandı. Model dizini taşınmadı. Ek testlerin PowerShell komutları aşağıdadır.

```powershell
$env:AGNOBET_SKIP_INTEGRATION='1'
$env:PYTHONPATH=(Resolve-Path deploy/professional-live).Path + ';' + (Resolve-Path deploy/professor-demo).Path
.venv/Scripts/python -m pytest -q -rs --tb=short deploy/professional-live/test_build_runtime_modules.py deploy/professional-live/test_package_policy.py deploy/professional-live/test_source_integrity.py deploy/professional-live/test_live_ids.py::test_http_ids_routes_rbac_csrf_replay_and_dedup -k "not junction and not symlink"
.venv/Scripts/python -m pytest -q -rs --tb=short deploy/professional-live/test_ddos_relative_window.py
.venv/Scripts/python -m pytest -q -rs --tb=short deploy/professional-live/test_live_network.py -k "server_close_stops or another_adapter or one_authorization_starts or running_physical_capture_fails_closed or revoking_the_authorization or running_physical_capture_stops or physical_consent_needs or job_failure_is_fail_closed or verify_callback or packet_rate_above or benign_lab_traffic or telemetry_is_real or lab_start_needs or physical_dumpcap_arguments or redact_dns_content or authorization_api_is_admin"
.venv/Scripts/python -m pytest -q -rs --tb=short research/detection/tests/test_par008.py
.venv/Scripts/python -m research.detection.benchmark --scenarios
```

### Temiz checkout ve benchmark

Yerel geçici klon, ayrı Git nesneleri, frontend hariç sparse checkout ve kaynak commit'inde detached HEAD kullanıldı. `uv sync --offline --locked --all-packages --python 3.12` ile boş ortam oluşturuldu. Test alt sürecinde özel model yolu kaldırıldı ve LOCALAPPDATA boş dizine yönlendirildi. `python -m pytest -q -rs research/detection/tests` sonucu **77 geçti, 5 atlandı**. Üç özel CICIDS2017 kaydı, yerel sentetik senaryo ve pinli modeller yoktu. Bu sayılar 518'e eklenmedi. Denetim bitiminde `git status --porcelain` çıktı vermedi.

`python -m research.detection.benchmark` temiz kopyada geçti. Çekirdek 24 laboratuvar olayını kabul eder. İki Zeek fixture sürümünde altı akışın ortak tanımlı 84/84 özellik değeri eşleşti. Anonim tarihsel Wi-Fi kaydının kökeni `historical_physical`, etiketi `assumed_benign` kaldı. Yerelde ayrıca `--scenarios` ile 837 kabul, yedi davranış sinyali, 837 yeniden teslim tekilleştirmesi ve sıfır negatif kontrol isabeti doğrulandı. Senaryo SHA-256 `05320489f23fea4919104649455234309b57808da97cb9ebf189aa80d3213cd4`. Canlı gecikme ölçülmedi.

### Statik kalite

`research/detection`, `capture_quality.py` ve `runtime_contracts.py` kapsamında sekiz Python dosyasında Ruff, Ruff format ve Mypy (`--follow-imports=silent`) geçti. Başlangıca göre eklenen/değiştirilen çalışma zamanı satırlarında Ruff veya Mypy tanısı bulunmadı. `git diff --check` geçti.

| Mevcut dosya grubu | Ruff baş → son | Mypy baş → son |
|---|---:|---:|
| PAR-007 ile aynı 12 dosya | 1.736 → 1.731 | 1.394 → 1.368 |
| Bu fazda değiştirilen yedi mevcut dosya, ayrı temiz kopya karşılaştırması | 443 → 437 | 789 → 761 |

Gruplar kesişir. Toplanamaz. Önceki 12 dosyanın tümü format kontrolünde başarısız. Tip eksikleri, dinamik sunucu nitelikleri, uzun satırlar ve eski test uyarıları sürüyor. Toplu biçimlendirme uygulanmadı.

### Atlanan ve seçilmeyen kapsam

- Yerel koşuda `test_package_policy.py::test_real_cic_excerpts_are_refused_even_renamed` beklediği `showcase/portscan.pcap` olmadığından atlandı. Başka dizindeki özel kesitler salt okunur replay için doğrulandı.
- Junction ve symlink testleri, sentetik girdiyi doğrudan canlı kökenle işleyen eski prova ve güvenli seçim dışındaki Windows testleri çalıştırılmadı. Docker/WSL durumu sorgulanmadı. Docker'a bağlı servis entegrasyonları, PostgreSQL/Redis ve gerçek Suricata/Zeek çalıştırmaları yapılmadı.
- Python arşivinde 40 modül açılıp izole yorumlayıcıda yüklendi. Tam ürün ZIP'i, frontend derlemesi, kurulum, gerçek Npcap/dumpcap, ayrıcalıklı işlemler, fiziksel ağ ve saldırı doğrulamaları kapsam dışı kaldı.

## Sonraki kararlar

Foundation ile sürümlü sunum, yetkilendirme, maskeleme ve saklama alanları üzerinde anlaşın. Tam paket doğrulamasını onaylı girdilerle tekrarlayın. İlk fiziksel kabul yalnız kullanıcı tarafından ayrıca izin verilmiş olağan trafiğin pasif gözlemi olmalı. Yön görünürlüğü, kaynaklar arası kota ve yeniden iletimler için ayrı etiketli laboratuvar kanıtı gereklidir. Model aktivasyonu kapalı kalır.
