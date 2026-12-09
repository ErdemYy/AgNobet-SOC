# AğNöbet v1.0 — Phase 4M-Q Golden PCAP geri getirme

**GOLDEN PCAP RESTORED — HASH VERIFIED**

1 Aralık 2026, 20:22:02 TRT. Mevcut AğNöbet fixture üreticisi çevrimdışı çalıştı. Bağımsız SHA-256 hesabı, ürünün biçim doğrulayıcısı ve nihai dosya hash’i beklenen Golden kimliğiyle eşleşti. [Golden PCAP](C:/Users/Erdem/AppData/Local/AgNobet/golden-pcap-restoration/4mq-e6ce96bf2d6a46a192ff5f38fe2e00cd/golden-correlation.pcap) · [Kanıt manifesti](C:/Users/Erdem/AppData/Local/AgNobet/golden-pcap-restoration/4mq-e6ce96bf2d6a46a192ff5f38fe2e00cd/manifest.json)

| Alan | Doğrulanan değer |
| --- | --- |
| Dosya | `C:/Users/Erdem/AppData/Local/AgNobet/golden-pcap-restoration/4mq-e6ce96bf2d6a46a192ff5f38fe2e00cd/golden-correlation.pcap` |
| SHA-256 | `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa` |
| Dosya boyutu | 13.951.135 bayt |
| Biçim ve paket sayısı | PCAP · **19.259 paket** |
| Git HEAD | `899eb486c876b1bef73df699e1fc4a7079c294c5` |
| Fixture yazıcısı Git blob | `a1cd9e64e0ed3a4823bfcfc89b6e836c8f3dc9ce` |
| Fixture yazıcısı SHA-256 | `845dd53092fd33e397a98707dab1fa8aacfbffb9b18413057312d54c7b2f570d` |

## Ön kontrol ve üretim

Repo kökü, HEAD ve boş index doğrulandı. Kabul betiği, fixture yazıcısı, correlator CLI, detector fixture yardımcıları, PCAP serileştiricisi ve doğrulayıcı HEAD’deki blob’larla eşleşti. Dosya SHA-256 değerleri manifestte kayıtlıdır. Mevcut proje venv’i ile Python 3.12.16, `agnobet-correlator` 0.1.0, `agnobet-ingest` 0.1.0 ve diğer kullanılan paket sürümleri doğrulandı. Yeni paket kurulmadı. Ön kontrolde 3.222.614.016 bayt kullanılabilir RAM ve QA diskinde 233.271.709.696 bayt boş alan vardı. Bu ölçüm yalnız çevrimdışı işlem için değerlendirildi. [Kaynak denetimi](V1_GOLDEN_PCAP_PROVENANCE_AUDIT.md) · [Kabul betiği](../../scripts/v1_local_acceptance.py)

Kayıtlı `agnobet-correlate` giriş noktası mevcut venv altında `scenario --out <QA dizini>/correlation.pending.pcap` argümanlarıyla çağrıldı. İşlem düzeyinde socket, alt süreç ve dotenv erişimi engellendi. Ayar doğrulaması için bağlantı içermeyen yerel yer tutucu değerler kullanıldı. Benzersiz QA dizini mevcut Windows kullanıcısı ve SYSTEM ile sınırlı NTFS ACL ile oluşturuldu. Üst yol, koşum dizini ve dosya için reparse point kontrolleri uygulandı. Beklenen hash ve 19.259 paket birlikte doğrulandıktan sonra geçici dosya aynı dizinde `golden-correlation.pcap` olarak yeniden adlandırıldı. Nihai dosya hash’i bağımsız olarak tekrar kontrol edildi. [CLI](../../apps/correlator/src/agnobet_correlator/cli.py) · [Biçim doğrulayıcısı](../../apps/ingest/src/agnobet_ingest/pcap.py) · [Kanıt manifesti](C:/Users/Erdem/AppData/Local/AgNobet/golden-pcap-restoration/4mq-e6ce96bf2d6a46a192ff5f38fe2e00cd/manifest.json)

## Önce ve sonra koruma kontrolleri

| Denetim | Sonuç |
| --- | --- |
| Canlı PostgreSQL | Sürüm 17.6 ve Alembic `0011` eşleşti. Salt okunur örneklerde gözlem/tespit/vaka `0 / 0 / 0`. Container başlangıç ve restart bilgileri eşleşti. |
| Canlı Redis | Binary sürümü 8.4.8 ve container kimlik kayıtları eşleşti. |
| Git | HEAD aynı, index boş, izlenen dosyalarda değişiklik yok. PCAP ve manifest repo dışındadır. |
| RC2 ZIP | Önce ve sonra SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. |
| Sekiz model | Diskteki sekiz SHA-256 önce ve sonra eşleşti. RC2 arşiv üyeleri de diskle eşleşti. |
| Phase 4K ve 4K-T | İki şifreli yedeğin SHA-256 değerleri ve rollback volume kimlikleri eşleşti. |
| Phase 4M ve diğer Docker projeleri | 21 container, 21 network ve 41 volume parmak izi eşleşti. Phase 4M projesi için kaynak yokluğu korundu. |

Tarihsel RC2 sonucu **711 Suricata kaydı, 619 Zeek kaydı, 1.330 gözlem, 16 tespit ve 3 vaka** olarak kalır. Bu koşumun yeni ölçümleri dosya boyutu, SHA-256, biçim ve paket sayısıdır. Suricata/Zeek, replay, paket yakalama, Phase 4M runtime kabulü ve Phase 4N çalıştırılmadı. [RC2 test matrisi](V1_RC2_TEST_MATRIX.md)
