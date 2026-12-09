# Phase 4R Redis kimliği regresyon kanıtı

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` + Phase 4R değişiklikleri · Ham kanıt `%LOCALAPPDATA%/AgNobet/v1-phase4r/85911198795c4765ba91c0aaaacfc2d5`.

## Testler ve kaynak

| Koşu | Sonuç | Kullanılabilir RAM / commit payı başlangıç | Python tepe çalışma seti / private commit |
| --- | --- | --- | --- |
| Düzeltme öncesi iki hedefli test | 2 FAIL, 0 SKIP · Kayıp failure satırı ve kabul edilen farklı içerik | 8.041 MiB / yaklaşık 10,54 GiB | İlk ölçer Windows process handle imzası nedeniyle sayaç okuyamadı. |
| İlk düzeltme sonrası hedefli koşu | 17 PASS, 0 SKIP | `targeted-preflight.json` | 80,64 / 65,11 MiB |
| Son kaynak · 11 kimlik/içerik + 9 önceki DLQ/ACK + 2 saf korelasyon | **22 PASS, 0 FAIL, 0 SKIP** | 8.052 MiB / yaklaşık 10,53 GiB | **81,32 / 65,95 MiB** |
| Statik | Ruff, biçim kontrolü ve 3 üretim modülünde mypy PASS | Aynı yerel ortam | Süreç tepesi ölçülmedi. |

Her pytest koşusu tek Python sürecinde, harici plugin otomatik yükleme ve entegrasyon fixture'ları kapalı yürütüldü. Guard alt süreç ve ağ girişimlerini reddediyordu. Kayıtta yalnız Windows asyncio'nun kendi wakeup loopback bind/connect çifti var. Engellenen çağrı sıfır, servis bağlantısı sıfır. Gerçek PostgreSQL ve Redis testleri NOT RUN. Korunan PCAP'ın içeriği için yalnız SHA-256 okuması yapıldı. Testler repodaki küçük normalize fixture loglarını kullandı. Ham çıktılar `baseline.txt`, `baseline.xml`, `targeted-resources.json`, `final-test.txt`, `final-test.xml`, `final-test-resources.json`, Ruff ve mypy loglarıdır.

| Kapsam | Hedefli kanıt |
| --- | --- |
| CROSS-01–04 | Exact tekrar, farklı stream ayrımı, farklı namespace ayrımı, grup değişse de aynı kaynak, ham legacy ID ve ayraçlı bileşim ayrımı. |
| CROSS-05–06 | Yanlış stream yanıtı local PEL'i temizlemiyor. Aynı ham ID'nin iki stream'inde iki failure/DLQ kaydı ve ayrı doğru PEL etkisi var. |
| EVENT-01–03 | Aynı canonical payload yeniden teslimde tek satır. Farklı payload conflict ve önceki veri aynı. İlk teslim yanlış PCAP hash ile kalıcı observation üretemiyor. |
| EVENT-04 ve 07 | Audit yazısı hatasında transaction geri alınıyor ve ACK yok. DLQ yazısı hatasında audit/failure durable ve PEL korunuyor. Retry sonrasında tek audit ve tek DLQ. |
| EVENT-05–06 | Anahtar sırası, teslim zamanı, JSONB sayısal gösterim ve boolean ayrımı. Şema değişimi, PCAP değişimi ve kaynak anahtarı domain'i farklı. |
| EVENT-08 | Aynı kalıcı satırdan offline replay aynı event ID ve portu geri veriyor. İki saf korelasyon testi duplicate'in katkısını ve hedef kararını doğruladı. Gerçek incident/evidence üyeliğinin replay mutabakatı UNVERIFIED. |
| Eski DLQ/ACK | 9 hedefli test PASS. Append ret, yanıt kaybı, eski teslim, yeniden başlatma, transaction begin/insert/commit arızaları, yanlış stream ve envelope run uyuşmazlığı. |

## Koruma ve kalan kabul

Açılışta Windows kullanılabilir RAM 7.704 MiB, commit headroom yaklaşık 10,42 GiB ve CPU %10 idi. Başlangıç ve kapanışta Docker Desktop süreçleri ve Linux named pipe görünmedi. Docker/WSL çağrısı, gerçek servis bağlantısı, ACL değişikliği, migration, Git index işlemi, paketleme veya yayın yok.

HEAD, boş Git index ve 1.068 başlangıç dosyası karşılaştırıldı. Yalnız üç üretim modülü ve iki mevcut test dosyası kapsamda değişti. Bir yeni hedefli test dosyası ve iki rapor eklendi. Önceki çalışma korunarak mevcut `streams.py` ve stream entegrasyon testi üzerine uygulandı. RC2, Golden PCAP, sekiz model ve iki şifreli yedekte başlangıç/bitiş 12/12 SHA-256 eşleşmesi. Tarihsel rollback metadata'sı korundu. Daemon kapalı olduğu için volume'lerin güncel kimliği ölçülmedi.

Yerel kabul, mevcut SQL şemasına sığan kimliği ve bellek içi hata davranışını kapsıyor. Gerçek PostgreSQL unique/transaction yarışları, Redis ACL/Lua, ACK belirsizliği, AOF restore ve canlı olmayan iki grup SOC zinciri ayrı kabul gerektirir. İlk gerçek testin sınırı yeni izole Redis/PG ile iki stream, iki farklı içerik ve iki hata enjeksiyonu. [Kimlik sözleşmesi ve çalışma planı](V1_PHASE_4R_REDIS_IDENTITY_INTEGRITY.md)
