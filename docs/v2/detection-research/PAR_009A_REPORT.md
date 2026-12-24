# AğNöbet 2.0 · PAR-009A teslim raporu

**Çevrimdışı inceleme tamamlandı.** Yön bilgisi kaybolduğunda UDP yanıtları V1'de hâlâ dağıtık aday üretebiliyor. Açıklamalar düzeltildi, tekrar edilebilir negatif kontroller ve ayrı bir çekimserlik deneyi eklendi. Karar kuralları kullanıcı onayına kadar korundu.

| Durum | Sonuç |
|---|---|
| TECHNICAL_STATUS | PARTIAL |
| Çevrimdışı regresyon | PASS |
| Foundation | Sözleşme ve ortak doğrulama bekliyor |
| REAL_NETWORK_STATUS | NOT_VERIFIED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

## Git ve teslim

Dal `v2/detection-research`. Başlangıç temiz ve beklenen `80baa609f4b94e7de61952602ce14c593451d534`. Yerel `CLAUDE.md` okundu. Bu dalda `AGENTS.md` olmadığı için Foundation'ın commit edilmiş kuralları, proje durumu, devir ve sözleşme belgeleri Git üzerinden incelendi. PAR-007 ve PAR-008 raporları ve hazırlık belgeleri esas alındı.

| Commit | Dosya ve değişiklik |
|---|---|
| `e8689e5870810be235e07bdf7c0782f45234345c` | `deploy/professional-live/live_ids.py` içinde TR/EN SYN ve UDP açıklamaları ile matriste veri ihtiyacı ve risk bilgisi düzeltildi. `research/detection/flood_review.py` ve `research/detection/tests/test_par009a.py` eklendi. |
| `35600fb81bce935943f841298e358c5e27d5646f` | `deploy/professional-live/test_live_measurement.py` içinde saatten bağımsız gizlilik regresyonu. Son test edilen kaynak. |
| Belgeler | `docs/v2/detection-research/PAR_009A_REPORT.md`, [DETECTION_RELIABILITY_REPORT.md](DETECTION_RELIABILITY_REPORT.md), [INTEGRATION_READINESS.md](INTEGRATION_READINESS.md) |

Belge dahil son SHA için `git log -1 --diff-filter=A --format=%H -- docs/v2/detection-research/PAR_009A_REPORT.md` kullanılabilir. Main, Foundation, frontend, ortak sözleşme, veritabanı, model ve geçmiş kanıt dosyalarına yazılmadı. Merge veya push yapılmadı.

## Teknik bulgular

- UDP'de 3.200 yanıtın önceki istekleri mevcutken aday yoktu. Aynı gelen paketler tek başına değerlendirildiğinde aday oluştu. İlgisiz ters port trafiği ise V1'de sayımı bastırabildi. Sağlık, pencere kontrolleri ve UDP kanıtı farklı düzeylerdir. Çevrimdışı deneyde belirsiz yönü yetersiz kaliteye eşlemek mevcut motoru çekimser bıraktı.
- DoS kesitinde tek çiftin tepe değeri 162 paket ve 17 ACK'siz SYN. DDoS kesitinde aynı hedef için en çok iki sayılan kaynak ve 834 sayılan paket görüldü. İki tek kaynak sinyali üretildi. Her iki pencerede dağıtık kuralın dört ölçütü de sağlanmadı.
- Aynı SYN'in tekrarları bağımsız bağlantı kanıtı oluşturmuyor. Eski koşul anahtarı korundu. PAR-008 tabanında hesaplanan iki sentetik örneğin kanıt parmak izi ve tekilleştirme anahtarı yeni sürümde eşleşti.
- Yönetici `canStart=true` görebiliyor ve aynı anda fiziksel kapı kapalı kalabiliyor. Bu bilgi rol düzeyindedir. V1 HTTP ve SSE'de aynı yetki, kaynak ve oturum değerleri doğrulandı. Çıkışta SSE akışı sona erdi.

## Test sonucu

| Seçim | Geçti | Atlandı |
|---|---:|---:|
| PAR-007 dahil önceki seçki | 380 | 0 |
| Paket, bütünlük ve IDS HTTP | 84 | 1 |
| DDoS gölge ve ek yetkilendirme | 27 | 0 |
| PAR-008 | 27 | 0 |
| PAR-009A | 16 | 0 |
| **Toplam** | **534** | **1** |

Aynı testlerin tekrarları toplama eklenmedi. [PAR-008 komutları](PAR_008_REPORT.md) ile önceki seçimler yeniden çalıştırıldı. Pinli modellerin doğrulanmasında mevcut yerel dosyalar salt okunur kullanıldı. Eksik `showcase/portscan.pcap` nedeniyle `test_package_policy.py::test_real_cic_excerpts_are_refused_even_renamed` atlandı. Ayrı yerel dizindeki kayıtlar hash doğrulamalı replay için kullanılabildi.

Önceki seçkinin bir tekrarında gizlilik testi `443` eşleşmesiyle hata verdi. Aynı kontrol sabit bitiş zamanı `.443000Z` ile başarısız, `.100000Z` ile başarılı oldu. Düzeltmede bitiş zamanı tam UTC değeriyle doğrulanıyor. Kalan kayıtta hem port değeri hem alan adı ve diğer tanımlayıcılar denetleniyor. Ölçüm kodu değişmedi.

### Tekrarlama

```powershell
$env:AGNOBET_SKIP_INTEGRATION='1'
.venv/Scripts/python -m pytest -q -rs --tb=short research/detection/tests/test_par009a.py
.venv/Scripts/python -m research.detection.benchmark
.venv/Scripts/python -m research.detection.benchmark --scenarios
```

Son komut Git dışındaki sabit sentetik çalışmayı gerektirir. Yerelde 837 olay, yedi davranış sinyali, 837 tekrarın tekilleştirilmesi, negatif kontrolde sıfır isabet doğrulandı. Çekirdek laboratuvar replay'i 24 olay kabul etti. İki Zeek fixture sürümünde 84 ortak tanımlı değer eşleşti. Tarihsel fiziksel veri önceki kökeninde kaldı. Canlı gecikme ölçülmedi.

### Temiz kopya ve statik borç

Windows, Python 3.12.16, frontend hariç geçici sparse checkout ve `uv sync --offline --locked --all-packages --python 3.12`. Test alt sürecinde yerel model yolu kaldırıldı ve LOCALAPPDATA boş dizine yönlendirildi. Araştırma testlerinde 91 geçti, 7 atlandı. Üç PAR-008 ve iki PAR-009A özel kayıt testi, yerel senaryo ve pinli model testi girdileri yoktu. Gizlilik testi ayrıca geçti. Çekirdek benchmark geçti, özel senaryo atlandığını bildirdi. Çalışma ağacı temiz kaldı.

- Araştırma dizini, `capture_quality.py` ve `runtime_contracts.py` toplam on dosyada Ruff, format ve strict Mypy (`--follow-imports=silent`) geçti.
- İki mevcut Windows dosyasının başlangıç ve son karşılaştırmasında Ruff 525 → 500, Mypy 344 → 344. Her iki dosyanın tam format kontrolü hâlâ başarısız. Mevcut tiplendirilmemiş `ledger.report` çağrısının uyarısı 606. satırdan 609'a taşındı. Toplu biçimlendirme yapılmadı. `git diff --check` geçti.

## Açık işler

Fiziksel yakalama, Npcap/dumpcap oturumu, saldırı trafiği, gerçek Suricata/Zeek, Docker/WSL, servis entegrasyonu, tam ürün kurulumu, frontend E2E ve önceki seçki dışındaki Windows testleri çalıştırılmadı. Eğitim ve aktivasyon yapılmadı. Kullanıcı onayı olmadan yön belirsizliğinde alarm yetkisi, tekrar sayım yöntemi veya eşikler değiştirilmeyecek. Sürümlü sunum, RBAC ve ilk pasif gözlem için [entegrasyon notları ve kabul kartı](INTEGRATION_READINESS.md) hazır.
