# AğNöbet 2.0 · DETECT-01A teslim raporu

**Çevrimdışı doğrulama tamamlandı, başarı oranı üretilmedi.** Mevcut etiketli veri ön kayıtlı metrik kapısını geçmiyor. V1 motoru değiştirilmeden yanına araştırma/gölge DoS-DDoS incelemesi eklendi ve aynı girdilerde karşılaştırıldı. Gölge, PAR-009A'nın dört sorununu sentetik girdilerde gideriyor. Gerçek kayıtta saldırı varlığı kararı V1 ile aynı, fark sınıf ve kanıt dürüstlüğünde.

| Durum | Değer | Gerekçe |
|---|---|---|
| TECHNICAL_STATUS | PARTIAL | Kod, test ve statik kontroller geçti. API ve E2E çalıştırılmadı |
| OFFLINE_DETECTION_STATUS | REGRESSION_ONLY | Sentetik davranış sabit. Kayıtlı veri oran için yetersiz |
| LIVE_ATTACK_VALIDATION_STATUS | NOT_VERIFIED | Fiziksel veya izole lab saldırı koşusu yapılmadı |
| ML_ACTIVATION_STATUS | BLOCKED | `research_only`, `live_feature_schema_mismatch` |
| PRODUCTION_STATUS | NOT_APPROVED | Yalnız kullanıcı verir |

## Git

| Alan | Değer |
|---|---|
| Dal | `integration/v2` |
| Başlangıç | `6dc5242ba29a7a648bf3add96eb273a918de3447`, temiz |
| Kod commit'i | `015653e9cea9dc7385c7b7d3ee4b89f3b4d3d8ae` |
| Belge commit'i | `git log -1 --format=%H -- docs/v2/DETECT_01A_REPORT.md` |

Main, `v2/foundation` ve `v2/detection-research` dallarına dokunulmadı. Push ve merge yok. Depoda Git kimliği tanımlı olmadığından önceki oturumlar gibi komut başına ajan kimliği kullanıldı (`Claude Code <claude@localhost.invalid>`). Global yapılandırma değişmedi.

## Yapılanlar

| Dosya | Değişiklik |
|---|---|
| `research/detection/flood_shadow.py` | Tek hedef, V1 ile hizalı pencere. Yoğunluk, görünürlük, kanıt yeterliliği, sensör sağlığı, görünür/bağımsız kaynak, ham/benzersiz/yanıtlanan SYN, port düzeyi UDP yön kanıtı, aday ve doğrulanmış alarm ayrı alanlar. Eşikler `Thresholds.from_v1` ile V1'den kopyalanır |
| `research/detection/flood_benchmark.py` | 13 sentetik senaryo, isteğe bağlı pinli CICIDS2017 kesitleri, etiketsiz Cuma özeti. Ön kayıtlı metrik kapısı, çekimserlik sayımı, çevrimdışı CPU süresi |
| `research/detection/tests/test_detect01a.py` | 10 test: eşik kopyası, donmuş sonuçlar, kavram ayrımı, metrik kapısı, sıfır payda, hatalı girdi, sağlık ≠ yön, kalite çekimserliği, adres sızıntısı, kayıtlı kesitler |
| `docs/evidence/detect-01a/flood-benchmark.json` | Zamanlamasız, adressiz deterministik çıktı |
| Belgeler | Bu rapor, [kapsam matrisi](DETECTION_COVERAGE_MATRIX.md), [DoS/DDoS](DOS_DDOS_VALIDATION_REPORT.md), [benchmark](DETECTION_BENCHMARK_RESULTS.md), [ML hazırlığı](ML_RESEARCH_READINESS.md), [DETECT-01B devri](DETECT_01B_HANDOFF.md) |

Değişmeyen: `live_ids.py`, `live_alerts.py`, kalite kuralları, eşikler, alarm izinleri, parmak izi ve tekilleştirme, API sözleşmeleri, arayüz, model dosyaları.

## Mevcut motorun ölçülebilir sonuçları

Birim: bir hedef ve 10 sn pencere. Oran yok, tally var.

| Girdi | V1 TP / FN / FP / TN | Sınıf | Not |
|---|---|---|---|
| 13 sentetik senaryo (kurgu etiket) | 6 / 3 / 0 / 3 | 4 doğru, 1 yanlış, 1 sınıfsız | Belirsiz senaryoda kesin aday |
| 4 CICIDS2017 penceresi (kesit etiketi) | 2 / 2 / 0 / 0 | 2 yanlış (DDoS → DoS) | Negatif birim yok |
| PAR-005 çekirdek benchmark | `passed` | — | 837 sentetik olay, 7 davranış sinyali, negatif uçta 0 isabet, lab 24 olay |

## Araştırma alternatifinin karşılaştırması

| Konu | V1 | Gölge |
|---|---|---|
| Eksik istekli UDP yanıtları | Dağıtık aday | Çekimser, `udp_direction_unverified` |
| Başka porttaki temas | Adayı bastırır | Port düzeyi eşleme, aday |
| Tek görünür adres arkasında çok gönderen | DoS sınıfı | Aday, `flood_unattributed` |
| SYN tekrarları | Ham sayı, koşul adı `new_tcp_connections` | Ham, benzersiz, yanıtlanan ayrı. Karar aynı, kanıt düzeyi düşük |
| Eksik pencerede sessizlik | Aday yok | Çekimser, `partial_window` |
| ICMP flood, kayıt başında | 30 sn ısınma nedeniyle çekimser | Aday |
| Sağlıklı sensör, tek yön | Kalite `ok` | Hâlâ çekimser |
| Gerçek DDoS kesiti | 2 pencerede aday | Aynı 2 pencerede aday, 832/832 SYN yanıtlanmış |
| Gerçek DoS kesiti | Aday yok | Aday yok, kesik pencere çekimser |

Sentetik tally: gölge 8 / 1 / 0 / 3, 7 doğru sınıf, 0 yanlış, 1 sınıfsız. Bu senaryolar PAR-009A sorunlarını yeniden üretmek için seçildi. Gölgenin genel üstünlüğü gösterilmedi. Meşru negatif yalnız 3. Yanlış alarm yükü ölçülmedi.

## Başarılı ve başarısız senaryolar

**Başarılı (beklenen davranış testle sabit):** tek kaynak SYN, tekrar SYN, 32 kaynak SYN ve UDP, istenmiş UDP indirme, toplu TCP aktarım, yanıtlanmış flash crowd, ısınmış ICMP, kalite bozulmasında çekimserlik, adres sızıntısı yok.

**Başarısız veya çözümsüz:**
- CICIDS2017 DoS kesiti hiçbir yöntemle aday üretmiyor. Düşük hızlı uygulama DoS'u desteklenmiyor.
- CICIDS2017 DDoS kurban görünümünde en çok 4 kaynak var. Dağıtık sınıf bu veride sınanamaz. V1 sınıfı yanlış, gölge sınıf vermiyor.
- Kesik kayıttaki DoS iki yöntemde de pozitif sonuç vermiyor. Gölge bunu en azından çekimser olarak bildiriyor.
- Gerçek meşru trafikte yanlış alarm ölçümü yok.

## Tespit kapsam matrisi

Ayrıntı [kapsam matrisinde](DETECTION_COVERAGE_MATRIX.md). Özet:

| Durum | Sınıflar |
|---|---|
| `RECORDED_PARTIAL` | Port taraması |
| `REGRESSION_ONLY` | DoS SYN/UDP/ICMP, DDoS, kimlik doğrulama suistimali, DNS tünelleme, DGA, C2 beaconing, veri sızdırma, yanal hareket, olağandışı davranış |
| `NOT_SUPPORTED` | Düşük hızlı uygulama DoS'u, botnet üyeliği, ARP sahteciliği, şüpheli MITM |
| Fiziksel | Hepsi `NOT_VERIFIED` |

## Açık operasyonel politika kararları

Hiçbiri uygulanmadı. Her biri ayrı kullanıcı onayı ve ayrı regresyon gerektirir.

1. **UDP istek eşlemesi.** `DistributedFlood.contacted` adres çiftinden port düzeyi dörtlüye geçsin mi? Bastırmayı kaldırır. Bellek ve port yeniden kullanımı riski var.
2. **Yön belirsizliğinde çekimserlik.** Yalnız UDP katkısıyla geçen aday canlıda alarm yerine çekimser mi olsun? Gerçek tek yönlü saldırılar da bastırılabilir. Yön kapsamının canlıda nasıl belirleneceği açık.
3. **SYN sayım yöntemi.** Koşul ham SYN ile mi, benzersiz dörtlü ile mi? Sözleşme anahtarı `new_tcp_connections` yeniden adlandırılsın mı? Parmak izi ve tekilleştirme uyumluluğu etkilenir.
4. **Sınıf adı.** Tek görünür kaynak adayı arayüzde "DoS" yerine "kaynak doğrulanmamış flood" mu gösterilsin? API sözleşmesine dokunur.
5. **Eksik pencere.** Kayıt veya oturum sonunda sessizlik "kanıt yetersiz" olarak mı gösterilsin?
6. **ICMP ısınması.** ICMP için 30 sn konuşma ısınması kaldırılsın mı?
7. **Düşük hızlı DoS.** Hizmet sağlığı veya uygulama telemetrisi kapsamı açılsın mı, yoksa sınıf kapsam dışı mı kalsın?

## Testler

Tümü Windows 11, CPython 3.12.16, depo sanal ortamı, yönetici olmayan süreç.

| Seçim | Sonuç |
|---|---|
| Windows backend (`deploy/professional-live`, LIVE-02 seçimi, ağ trafiği gönderen DNS lab testi hariç) | 745 geçti, 21 atlandı, 1 seçilmedi |
| Araştırma ve fixture araçları (PAR-008, PAR-009A, INTEG-01, LIVE-02 çalışma zamanı, kalite benchmark, DETECT-01A) | 117 geçti |
| PAR-005 ana motor regresyonu (`apps/detector`, `apps/ml`, `apps/ingest`, `apps/correlator`, `apps/intel`) | 236 geçti |
| PAR-005 benchmark ve `--scenarios` | `passed` |
| DETECT-01A benchmark `--recorded --time` | Çalıştı, sonuçlar yukarıda |
| Ruff, format, strict Mypy (`research/detection`) | Yeni dosyalar temiz. Mypy 12 dosyada sorun yok. Ruff'un 7 bulgusu ve bir format farkı değişmeyen `test_integ01.py` dosyasında, önceden var |
| `git diff --cached --check` | Geçti |
| graphify update | Çalıştı. `graphify-out` Git'te izlenmiyor |

LIVE-02'de backend 747 geçti, 19 atlandı. Bu koşuda iki test daha atlandı: sembolik bağ oluşturma (Developer Mode veya yönetici gerekir) ve `SeRestorePrivilege`. İkisi de yükseltilmemiş süreç gerekçesiyle atlandığını bildiriyor. Kalan atlamalar gerçek motor koruması (`real_engines_not_requested`) ve eksik pinli PortScan kesiti. Bu koşudaki iki atlama gerekçesi kayıtlıdır. LIVE-02 atlama listesi kayıtlı olmadığından birebir karşılaştırılamadı.

Paralel ilk denemede iki pytest süreci ortak geçici dizini paylaştı ve oturum sonu temizliği `PermissionError` verdi. Bütün testler nokta ile geçmişti. İki set ayrı `--basetemp` ile yeniden çalıştırıldı. Yukarıdaki sayılar ikinci koşudandır.

**Çalıştırılmayanlar.** Frontend değişmedi: TypeScript, ESLint, Vitest ve production build çalıştırılmadı. Docker daemon çalışıyordu, ancak ana API pytest ve web E2E çalıştırılmadı. API ve web değişmedi, izole Redis prosedürü ayrı ortam kurulumu gerektiriyor ([API kurtarma raporu](API_TEST_RECOVERY_REPORT.md)). Gerçek Suricata/Zeek, fiziksel yakalama, Npcap, lab trafiği ve paket gönderen testler çalıştırılmadı.

## Güvenlik sınırları

Fiziksel yakalama, aktif tarama, saldırı trafiği, ağ üzerinden replay, model eğitimi veya aktivasyonu, otomatik engelleme, Windows/Npcap ayarı ve alarm politikası değişikliği yapılmadı. Önceki ağ izinleri kullanılmadı. Kayıtlı kesitler yalnız dosyadan okundu. Yeni veri indirilmedi.

## Sonraki izole laboratuvar kabul planı

Ayrı kullanıcı izni olmadan başlamaz. Önce [DETECT-01B](DETECT_01B_HANDOFF.md) yerel kayıtlarla kural kapısını dener. Lab için ön kayıt:

1. **Kapsam.** Yalnız izole sanal ağ veya loopback lab. Fiziksel arayüz yok. Rota tablosu ile izolasyon her koşudan önce doğrulanır. Süre, hız ve paket bütçesi yazılı.
2. **Senaryolar.** Tek kaynak SYN, tekrar SYN, UDP (istekli ve isteksiz), ICMP, en az 20 gerçek ayrı kaynaklı dağıtık akış, NAT arkasında dağıtık akış, düşük hızlı HTTP DoS. Negatifler: toplu aktarım, istekli UDP, flash crowd, uzun benign arka plan.
3. **Birim ve sayı.** Hedef-pencere ve epizot ayrı. Her pozitif sınıf ve her negatif için ≥30 bağımsız epizot, ≥2 ayrı oturum. Etiket, trafik üreticisinin bağımsız kayıt defterinden gelir. Dedektör çıktısından etiket türetilmez.
4. **Ölçüm.** TP, FP, TN, FN, çekimserlik, sınıf doğruluğu, ilk sinyal gecikmesi (pencere kapanışına göre, canlı), işlenmeyen paket ve sayaç sıfırlaması. Oranlar %95 aralıkla.
5. **Karar.** V1 ve gölge aynı kayıtta. Politika değişikliği önerisi ancak sonuçlardan sonra ve kullanıcı onayıyla. Lab sonucu fiziksel ağ kabulü değildir.
