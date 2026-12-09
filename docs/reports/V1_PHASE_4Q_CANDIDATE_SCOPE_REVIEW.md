# Phase 4Q — Final aday kaynak kapsamı incelemesi

3 Aralık 2026, TRT · **V1 PHASE 4Q COMPLETED WITH SOURCE OR COVERAGE GAPS**

108 dosyanın kapsam önerisi hazır. **G1 UNVERIFIED, resmî yerel v1.0 ve production NO-GO.** Onaylı final kaynak seçkisi ve PostgreSQL–Redis hata sınırındaki hedefli kabul kanıtı açık. Bu faz yalnız statik inceleme, dosya/manifest doğrulaması ve raporlama içerir.

## Kaynak ve kapsam

- A · Tarihsel RC2 ZIP `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. A’nın `c9b30d70e…` + tarihsel overlay ve 951 payload’ı kendi kapalı kanıt köküdür. Yerel kaynak inceleme ve sentetik demo GO kapsamı korunur.
- B · `main / 899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index. 4F checkpoint’i ve eski kabul kapsamı. Bu fazın başında 4P Master kapanış dosya özetleriyle fark yok.
- C · B + **önerilecek** onaylı seçki. İncelenen 108 dosyanın tamamı C’ye girmeyecek. 92 tarihsel dosya ve 16 adet 4P Master raporu incelendi. Dosya bazında SHA, rol, bağımlılık, kanıt, çalışma gereksinimi, risk ve öneri kayıtlı. Verilen 13 başlangıç raporu bulundu.

[Kimlik ve köken](V1_RELEASE_CANDIDATE_PROVENANCE_MATRIX.md) · [108 satır](V1_92_FILE_OVERLAY_DECISION_MATRIX.md) · [Makine okunur aday taslağı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4q-1dcc250b805940c6ae6042f9316fb843/final-candidate-scope-proposal.json)

## Mevcut paketleyici davranışı

`scripts/v1_local_release.py::bundle_paths` Git index’te izlenen bütün yolları ve HEAD’e göre değişmiş/izlenmeyen yolları alır. Değişen yollara RC dönemi üç checkpoint dokümanındaki yol ifadeleri ve sabit dört RC2 checkpoint yolu izin verir. Bu fazda aynı yol seçimi salt okunur olarak yeniden hesaplandı. Açılıştaki **108 değişmiş/izlenmeyen yoldan hiçbiri** mevcut allowlist’e girmiyor. Bu çalışma ağacında `working_tree_contains_unreviewed_paths` beklenir. Paketleyici çağrılmadı.

Filtre yalnız yeni dosyalar için bir önkoşul. Daha önceden izlenen testler/raporlar kendiliğinden ayıklanmaz. Allowlist’i geçmek, seçili dosyalar dışındaki izlenen yolları dışlamaz. Üç RC2 inceleme raporu payload’dan çıkarılır. Korunan tipler ve yollar reddedilir (`pcap/pcapng/rdb/aof/dump/key/pem/pfx/zip`, `data/`, `.git/`, Web test sonuçları ve örnek harici `.env*`). Sekiz pinli model özel ve SHA doğrulamalı adımda geri eklenir. `REQUIRED` üzerinde dosya yolu şartı, güvenli path kontrolü, repo dışı özel ZIP oluşturma, API/Web sürüm uyumu ve Docker imaj envanteri var. Bunlar mevcut kodun davranışı. Final için onaylı yol/byte manifestine göre ayrı temiz aday akışı gerekir. Dosyaları sırf bu eski yol kontrolünü aşmak için index’e almak veya tarihsel RC2 allowlist’ini genişletmek onay yerine geçmez. [Paketleyici](../../scripts/v1_local_release.py)

## Karar

A-min önerisinde değişmiş `cli.py` ve `sequential.py` birlikte incelenecek ve kilitli tutulacak. Diğer altı ürün modülü HOLD. Seçim B alternatifinde checkpoint’in CLI baytlarıyla doğal olarak ayrılır. Kabul veya seçim olmadan hiçbir modül paketlenmedi. DB/Redis cross-store boşluğu ayrı P0. [Ardışık seçenekler](V1_SEQUENTIAL_FEATURE_RELEASE_OPTIONS.md) · [Hata test planı](V1_POSTGRES_REDIS_FAILURE_BOUNDARY_TEST_PLAN.md) · [Onay kararı](V1_FINAL_CANDIDATE_SCOPE_APPROVAL.md)

## Koruma

19:23:51–19:29:26 TRT penceresinde Git branch/HEAD ve boş index eşleşti. Önceden var olan 1.053 çalışma ağacı dosyasının SHA-256 özetinde fark yok. RC2 ZIP, Golden PCAP, sekiz model ve iki şifreli yedek eşleşti. Golden yalnız SHA-256 için okundu. Repo içinde yalnız beş yeni rapor oluşturuldu. Docker, PostgreSQL veya Redis runtime sorgusu yapılmadı. [Önce/sonra karşılaştırması](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4q-1dcc250b805940c6ae6042f9316fb843/comparison.json)

