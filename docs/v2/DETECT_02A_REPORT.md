# DETECT-02A Raporu · Kontrollü Doğrulama Altyapısı

21 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `f122069`

## Özet

| Konu | Durum |
|---|---|
| Yeni çalışan bileşenler | Sürümlü flood sınıflandırma alanı (V1, eklemeli). Doğrulama laboratuvarı çekirdeği. Uygulama telemetrisi sözleşmesi ve korelasyonu. Çevrimdışı kayıt adaptörü. |
| Operasyonel eşikler ve alarm politikası | Değişmedi |
| API ve geçmiş alarmlar | Eski istemciler bozulmadı, `attackType` korundu, saklanan alarmlar yeniden yazılmadı |
| Metrik kapısı | Bütün mevcut verilerde `NOT_MET`. Oran üretilmedi. |
| İzole laboratuvar koşusu, model eğitimi ve aktivasyonu, canlı saldırı doğrulaması, üretim onayı | **Yapılmadı ve verilmedi** |

## 1. Sürümlü flood sınıflandırması (V1)

`deploy/professional-live/live_ids.py`, `flood_classification()`:

- `single_source_flood`, `distributed_flood` ve `udp_icmp_flood` sinyallerine isteğe bağlı `classification` nesnesi eklenir. Şema `agnobet-flood-classification-v1`.
- Nesnede dört bilgi ayrı tutulur:

| Alan | İçerik |
|---|---|
| Aday | `candidate: volumetric_flood` |
| Kanıt kalitesi | `evidenceQuality`, `evidenceFlags` |
| Görünür kaynak | `visibleSources` (gerçek ölçüm). `independentSources` her zaman `null`. |
| Doğrulanmış sınıf | `verifiedClass: null`, `sourceAttribution: unverified`, `displayClass: flood_unattributed` |

- `attackType` aynen kalır ve `legacyAttackType` olarak da yer alır. Anahtar sessizce yeniden adlandırılmadı.
- Alan kanıt parmak izine **girmez**. Aynı kaydın `windowSha256` değeri değişmez (testle doğrulandı).
- `live_alerts.py` alanı yeni alarmlara, birleştirilen pencerelere ve gölge satırlarına yalnız varsa taşır.
- Önceden saklanmış alarmlar bu alanı taşımaz. Yeniden yazılmadan yüklenir ve listelenir.
- SOC olay dönüştürücüsü alarmdan yalnız seçili alanları aldığı için değişmedi.
- Web:
  - `parseClassification` alanı isteğe bağlı okur. Bozuk ya da bilinmeyen sürüm alarmı düşürmez, yalnız alan yok sayılır.
  - Alarm kartı dört durumu ayrı satırlarda gösterir.
  - Bir sınıf ancak hem `verifiedClass` dolu hem `sourceAttribution: verified` ise doğrulanmış sayılır. Bugün motor bunu hiç üretmez.

## 2. Doğrulama laboratuvarı

Ayrıntı `CONTROLLED_LAB_ARCHITECTURE.md`'de. Kod `research/validation/lab.py` ve `offline_fixtures.py`. Bileşenler:

- senaryo kaydı (sürümlü),
- bağımsız referans etiketi,
- belirlenimci oturum kimliği,
- beklenen ve gözlenen sonuç,
- görünürlük beyanı,
- üç türlü gecikme sözleşmesi,
- negatif kontroller,
- hash zincirli defter,
- kapılı ve tekrarlanabilir rapor.

Mevcut kayıtlarla uçtan uca çalıştı. Sentetikte 26 oturum, 2018'de 378 oturum. Kapı `NOT_MET`. Kanıt `docs/evidence/detect-02a/validation-lab-report.json` (Git LF SHA-256 `2d02872a…5c9258`); iki koşu aynı dosyayı üretti.

## 3. Uygulama telemetrisi

Ayrıntı `APPLICATION_TELEMETRY_CONTRACT.md`'de.

- Şema `agnobet-app-telemetry-v1`. Fail-closed doğrulama, adres ve içerik yasağı.
- Ağ penceresiyle korelasyon ve beş kanıt düzeyi.
- En güçlü çıktı `corroborated` adaydır. Sınıf doğrulanmaz.
- Yalnız sentetik fixture'larla doğrulandı.

## 4. Kaynaklar

Ayrıntı `RESOURCE_BUDGET_REPORT.md`'de.

- Disk %95 dolu, 27,3 GB boş.
- Veri setleri 9,1 GB, eski paketler yaklaşık 19 GB, eski faz/QA dizinleri yaklaşık 21 GB, Docker VHDX 40,3 GB.
- Hiçbir şey silinmedi. Yer açma adayları onaya bırakıldı.
- Güvenlik laboratuvarı ön koşulu olan ≥ 6 GiB boş RAM bugün sağlanmıyor (4,4 GB).

## 5. Bağımsız doğrulama ve yapay zekâ

- Bağımsız veri gereksinimleri ve kesinleşen model eğitim sözleşmesi `INDEPENDENT_VALIDATION_PROTOCOL.md`'de.
- Dört yaklaşım (kural, denetimli, anomali, kanıt birleştirme) aynı defterde ayrı mekanizma olarak karşılaştırılacak.
- Eğitim başlatılmadı.

## 6. Testler

| Paket | Sonuç |
|---|---|
| Windows arka uç (`deploy/professional-live`, DNS testi hariç) | 749 geçti, 21 atlandı, 1 hariç tutuldu. Önceki 745 ve 4 yeni sınıflandırma testi. Atlananlar yükseltilmiş yetki gerektiriyor. |
| Araştırma ve fixture araçları (`research/detection/tests`, `research/validation/tests`, `scripts/test_v2_fixture_tools.py`) | 138 geçti. Önceki 129 ve 9 yeni test. |
| Web: TypeScript, ESLint, Vitest, production build | Hepsi geçti. Vitest 56 dosya, 788 test. |
| Ruff ve Mypy (`research/detection`, `research/validation`) | Temiz |
| Gizlilik | Telemetri adres ve içerik reddi (10 ihlal durumu), raporlarda adres yokluğu, V1 maskeleme testleri (Windows paketi) |
| Yetkilendirme | Windows paketindeki API ve rol testleri geçti. Web'de analist rolü testleri geçti. |
| PAR-005 uygulama paketleri (`apps/detector`, `ml`, `ingest`, `correlator`, `intel`, `packages/schema`) | 561 geçti, 3 atlandı, **1 başarısız, 94 hata.** Hatalar `DATABASE_URL`/`REDIS_URL` eksikliğinden; başarısızlık gerçek motor korumasından (`RealEngineBlocked`). İkisi de Docker gerektiriyor; bu kodlar değişmedi. |
| **Çalıştırılmadı** | Docker gerektiren ana API pytest, web E2E, gerçek motor testleri, izole laboratuvar koşusu |

## 7. Güvenlik sınırları

Şunların hiçbiri yapılmadı:

- fiziksel yakalama, saldırı trafiği, aktif tarama, ağ replay'i,
- Npcap, Firewall ya da Windows ayarı değişikliği,
- model aktivasyonu, otomatik müdahale,
- dosya silme, yeni indirme,
- push ya da merge.

Yalnız başlattığım bir `du` ölçüm süreci, yavaş kaldığı için durduruldu.

## 8. İzole laboratuvar için gereken kullanıcı onayları

`DETECT_02B_ACCEPTANCE_CARD.md`:

- O1: loopback lab'da senaryo trafiği
- O2: ≤ 10 GB kayıt
- O3: sayısal kabul alt sınırları
- O4: RAM için uygulama kapatma (kullanıcı yapar)
- O5: Docker güvenlik lab'ı (isteğe bağlı)
- O6: gerçek proxy telemetrisi (isteğe bağlı)

Koşudan önce çevrimdışı yapılabilecek üç geliştirme kartın §5 bölümünde.
