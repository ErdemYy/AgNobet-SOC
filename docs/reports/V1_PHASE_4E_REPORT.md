# AğNöbet v1.0 — Faz 4E yayın dondurma hazırlığı

29 Kasım 2026 · Yerel v1.0 hedefi 28 Aralık 2026

**V1 PHASE 4E READY FOR APPROVAL**

RC2, yerel inceleme ve sentetik demo için **GO**. Resmî yerel v1.0 **NO-GO**. Git checkpoint ve iki bakım işlemi ayrı kullanıcı onayı bekliyor. **Phase 5C BLOCKED. Production NO-GO.**

## Son RC2 üzerinde doğrulama

| Alan | Kimlik |
| --- | --- |
| İncelenen arşiv | `Agnobet-1.0.0-rc.2-rc-review.zip` |
| Tam ZIP SHA-256 | `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277` |
| Manifest payload SHA-256 | `bc9bfd25e1eec96d6bf26e6ffcac93d2d829ebd5b321b2e83b89835041f6fbb4` |
| Sürüm | Web `1.0.0-rc.2` · Python `1.0.0rc2` · Alembic hedefi `0012` |

ZIP’in tamamı ve manifestteki 951 dosyanın SHA-256 değerleri doğrulandı. Arşiv boş, erişimi sınırlı bir çalışma alanına çıkarıldı. Python ve pnpm bağımlılıkları kilit dosyalarından kuruldu. Aşağıdaki sonuçların tamamı bu SHA-256 ile eşleşen ZIP’ten çıkarılan yeni kopyalardan alındı. Faz 4D’de önceki ZIP üzerinde kalan Python ve Playwright kapsamı kapandı.

| Koşu | Sonuç |
| --- | --- |
| Tam Python | **753 PASS**, 3 skip, 0 hata. Windows symlink izni ve iki opt-in dış istihbarat testi atlandı. |
| Tam Playwright | **187 PASS**, 13 spec, 0 skip, 0 hata. Edge vaka/analist grubu 13, diğer senaryolar 174. |
| Vitest | **568 PASS**, 33 dosya, 0 skip, 0 hata. |
| TypeScript, ESLint, Next.js production build | **PASS**. |
| Güvenlik smoke | **PASS**. Oturumsuz istek, RBAC, CSRF, oturum iptali, CSP ve sentetik mTLS kontrolleri. Paketli R9C Compose, loopback, ayrı credential/data volume, salt okunur credential/config ve named rol sınırları doğrulandı. |
| Temiz dizin ve tekrar başlatma | **7 Edge smoke PASS**. Aynı Windows hostunda 390 ve 1.440 px analist zinciri, API/BFF readiness 503 → 200 ve analist oturumunun ikinci başlangıçta devamı. |
| PCAP altın referans ve crash/replay | **PASS**. 19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka. 1.331 yineleme, sıfır yeni gözlem, tespit ve vaka üyeliği. Her iki grupta pending ve lag sıfır. İki dead-letter sayısı sıfır. |

JUnit, build, arşiv ve bakım kanıtları `%LOCALAPPDATA%/AgNobet/v1-phase4e-20261129` içindedir. Arşiv yeniden paketlenmedi. Aynı hostta sıfırdan açılan dizin provası bağımsız Windows makinesi kanıtını açık bırakır.

## Git checkpoint

HEAD `c9b30d70e0fad51e467b359b6cd8d3ae2d1314f7` ve Git index’i boş. Dokuz gruptaki 115 yolun tamamı, 90 izlenen değişiklik ve 25 izlenmeyen dosya, Faz 4D hash’leriyle eşleşti. Ortak dosyalar son kabul edilmiş içerikleriyle listelendi. Büyük dosya kontrolünde 115 yolun tamamı metin. Sekiz model artefaktı doğrulandı. Kaynak ve ZIP sır taramasında bulgu çıkmadı. Üç Faz 4E raporu onay belgesi olarak 115 yolluk checkpoint dışında. [Tam checkpoint planı](V1_FINAL_CHECKPOINT_APPROVAL_PLAN.md)

## Redis ve PostgreSQL bakım hazırlığı

**Redis 8.4.8 · İzole prova PASS.** 8.2.11 kaynak, ayrı 8.4.8 data volume’ü, R9C rolleri ve read-only credential mount doğrulandı. İzole named API ve worker bağlantıları envantere alınıp tahliye edildi. AOF rewrite, RDB checkpoint, manifest ve parçaların SHA-256 değerleri doğrulandı. AOF açılışında ve yeniden başlatmada stream/cursor/PEL korundu. Kontrollü canary teslimi ve ACK geçti. Ayrı 8.2.11 hedefi geçiş öncesi snapshot’tan açıldı. Yeni yazı bulunan durumda veri uzlaştırması zorunlu. Eksik payload, karşılıksız ACK veya açıklanamayan consumer/PEL farkında otomatik replay durur.

R9C ilk iptalinde gerçek eski parola reddedilmişti. Bu fazda izole 8.4.8’de `default off`, boş verifier listesi ve rastgele default denemesinin reddi doğrulandı. Tarihsel değer tekrar kullanılmadı. Canlı Redis TCP görünürlüğü host socket örneği ile sınırlıydı. Canlı client/consumer envanteri bakım penceresinde yeniden alınacak. [R9C iptal kanıtı](PHASE_5C_R9C_REPORT.md#8-eski-parola-reddi)

**PostgreSQL 0012 · İzole prova PASS.** 17.6 üzerinde okuyucu ve yazıcı oturumları ayrıştırılıp tahliye edildi. Şifreli `0011` logical backup ayrı restore hedefinde eşleşti. Kontrollü indeks çakışması revizyonu ve satırları korudu. `0012` sonrasında 40 tablo imzası, FK durumları, GIN ve yetkili API doğrulandı. Küçük PCAP örneği doğal `Seq Scan` seçti. Uygunluk kontrolünde GIN `Bitmap Index Scan` görüldü. Yeniden başlatma sonrasında Incident API ve Orbital API doğrulandı. Orbital 1.330 gözlem döndürdü.

Canlı geliştirme servislerinin başlangıç ve son container, imaj, mount ve başlama zamanı kayıtları eşleşti. Redis 8.2.11 R9C ve PostgreSQL 17.6 / `0011` durumunda. Salt okunur PostgreSQL örnekleminde gözlem oturumu hariç 0 istemci backend’i, 0 yazma transaction kimliği ve 0 açık transaction görüldü. Bu ölçüm bakım anındaki tahliye kontrolünün yerine geçmez. [Bakım önkoşulları, durma ve rollback](V1_LOCAL_MAINTENANCE_APPROVAL_PLAN.md)

## Yayın kapıları ve öncelik

| Öncelik | Kapı | Durum |
| --- | --- | --- |
| — | Son ZIP tam regresyon ve altın PCAP | **TEKNİK PASS** |
| P0 | Git checkpoint ve kaynak dondurma | **KULLANICI ONAYI BEKLİYOR** · 115 yol hazır |
| P0 | Gerçek yerel Redis 8.4.8 | **KULLANICI ONAYI BEKLİYOR** · İzole prova PASS. Güncel yazıcı/consumer envanteri ve gerçek yedek/restore bakım anında doğrulanacak. |
| P0 | Gerçek yerel PostgreSQL 0012 | **KULLANICI ONAYI BEKLİYOR** · İzole prova PASS. Güncel `0011` yedeği ve tahliye bakım anında doğrulanacak. |
| P0 | Bağımsız Windows 11 kurulumu | **ORTAM BEKLİYOR** · Aynı SHA-256 ile ikinci makine veya VM’de kurulum, R9C, oturum ve restart kanıtı. |
| P1 | Fiziksel mobil GPU | **DONANIM BEKLİYOR** · Orbital 3B, fallback ve kaynak davranışı. |
| P1 | Manuel ekran okuyucu | **ORTAM BEKLİYOR** · Gerçek yardımcı teknolojiyle analist zinciri ve diyaloglar. |
| P1 | Gerçek güç kesintisi | **DONANIM/ORTAM BEKLİYOR** · Proses duruşu geçti. `appendfsync everysec` ile son yazı kaybı riski açık. |
| P2 | Windows symlink ve opt-in dış istihbarat skip’leri | **ORTAM BEKLİYOR** · Atlanan senaryoların kapsamı yukarıda kayıtlı. |
| — | Phase 5C hedef üretim kapanış matrisi | **KAPSAM DIŞI PRODUCTION GEREKSİNİMİ · BLOCKED** · Hedef PKI/KMS, güvenli runtime, immutable audit, off-host backup, PITR/HA ve kapasite kapıları. |

Son ZIP doğrulamasında açık hata kalmadı. Önerilen sıra, önce 115 yolluk checkpoint için ayrı onay almak ve aynı hash ile bağımsız Windows kabulünü başlatmak. Redis ve PostgreSQL bakım pencereleri kendi onayları ve kendi geri dönüş kanıtlarıyla ilerletilmeli. [Açık RC2 kapıları](V1_RC2_OPEN_ISSUES.md) · [Phase 5C kapanış matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)

**V1 PHASE 4E READY FOR APPROVAL**
