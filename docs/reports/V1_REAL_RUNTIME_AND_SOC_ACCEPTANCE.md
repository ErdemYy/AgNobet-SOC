# Gerçek çalışma zamanı ve SOC kabulü

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` + yerel persister düzeltmesi · QA `a8e9f5e5bc4940b5bd71f1a36a4c405d`.

## PostgreSQL ve API

Resmî Windows PostgreSQL 17.12 arşivi yayımlanan SHA-256 ile doğrulandı. QA cluster'ı ayrı dizinde ve yalnız `127.0.0.1:56262` üzerinde çalıştı. Restore için aynı QA cluster'ında ikinci veritabanı açıldı. 17.6 ürün imajı ve ayrı süreçte restore için yeni kanıt açık. [EDB PostgreSQL arşivleri](https://www.enterprisedb.com/download-postgresql-binaries)

| Kontrol | Sonuç |
| --- | --- |
| `0011` yedek ve restore | PASS · 40 tablo, 41 FK, 114 indeks. Belgelenen eşdeğer CHECK yazımları kanonikleştirildikten sonra şema SHA-256 eşleşti. Sentetik mevcut kayıt da eşleşti. |
| `0012` upgrade | PASS · 40 tablo, 41 FK, 115 indeks. `ix_detection_signals_event_ids` GIN, valid ve ready. Doğrulanmamış FK sıfır. |
| Transaction hatası, downgrade ve restart | PASS · Aynı transaction'da indeks silme ve izleyen komut hatası rollback oldu. Downgrade `0011` şemasını geri getirdi. Yeniden upgrade ve restart sonrası kaynak ve restore kayıtları korundu. |
| PostgreSQL regresyonu | PASS · 10 kalıcılık testi. İdempotent insert, rollback, kısıtlar ve append-only audit. |
| Correlator | PASS · 4 gerçek DB testi. Exact sinyal üyeliği, tekrar işleme, scope ayrımı ve commit öncesi kesinti. |
| Tespit API'si | Kısmi PASS · Gerçek PostgreSQL ve ASGI üzerinden yetkili tespit/kanıt filtresi 200, anonim 401, scope dışı ve bilinmeyen tespit 404, geçersiz kanıt ID'si 422. Tespit ID `2ee3810e-e9e2-5054-9508-ec992dad1557`, kanıt ID `a34bff45-7dc7-49d0-8c3b-bdc6a3b2d3ac`. |
| Oturum ve CSRF | Kısmi PASS · DB oturumu 200, güvenilmeyen Origin 403, logout 204, aynı oturum yeniden sunulduğunda 401. Oturum uygulamanın DB oturum işleviyle oluşturuldu. Redis giriş ve throttling kabulü açık. |

Kanıtlar `native-pg-r3-result.json`, `pg-api-smoke.txt`, `native-pg-tests.xml`, `native-correlator-tests.xml` ve `native-pg-r3-capacity.jsonl`. QA süreçleri durduruldu. Sentetik dump ve restore verisi QA alanında kaldı.

## Docker, motor ve SOC zinciri

| Alan | Durum | Taze kanıt veya engel |
| --- | --- | --- |
| Docker ve WSL | BLOCKED | Linux named pipe kapalı ve WSL2 durmuştu. Docker Desktop açılışı mevcut restart politikalarını tetikleyebiliyor. Açılış onayı bekleniyor. 11 controller testi aynı Docker erişim hatasıyla kurulumda durdu. |
| Motor pilotu | BLOCKED | Host RAM sayısal eşiği karşılandı. İmzalı guest kimliği, efektif VM bütçesi, gerçek byte/inode quota, cgroup ve lease/sahiplik kanıtı yok. Taze imaj digest/config doğrulaması bekliyor. |
| Suricata, Zeek ve Golden | NOT RUN | Sentetik motor fixture'ı, paralel ve ardışık motor koşuları bekliyor. Golden SHA eşleşti. 19.259 / 711 / 619 / 1.330 / 16 / 3 sayıları geçmiş kabul. |
| Tam 4M-R, Phase 4N | BLOCKED / NOT RUN | Bağımsız controller preflight ve izolasyon bekliyor. Mod A/B ve LAB-01–04 offline kartları çalıştırılmadı. |
| Redis 8.4.8 / R9C | BLOCKED | Gerçek Lua ACL/PEL/DLQ, AOF/RDB restore, gerçek Redis + PostgreSQL arıza sınırı ve restart/replay çalışmadı. |
| SOC, BFF, Dashboard ve Yörünge | UNVERIFIED | Gerçek DB API parçaları ve 143 jsdom testi ayrı sonuçlar. Aynı aday kimliğinde motor, Redis, PostgreSQL, API/BFF ve tarayıcı zinciri açık. |
| Başlatıcı ve cihaz | BLOCKED | İki PowerShell betiği sıfır parse hatası. Python 3.12.16, uv 0.13.9, Node 26.13.1 ve pnpm 12.6.0 ölçüldü. İlk/ikinci launch, readiness ve bağımsız Windows hedefi açık. |
| Erişilebilirlik ve dayanıklılık | UNVERIFIED | Fiziksel GPU, mobil, ekran okuyucu, WebGL kayıp/fallback, gerçek tarayıcı ve yük davranışı bekliyor. |

Windows PostgreSQL provasında 7.810–8.008 MiB kullanılabilir RAM, %5–23 CPU, yaklaşık 155 MiB örneklenen QA working set tepesi ve 177,9 GiB C: disk rezervi ölçüldü. Docker container, ağ ve volume oluşturulmadı. Canlı PostgreSQL/Redis sürümü ve diğer proje envanteri bu koşuda gözlenemedi. Korunan 12 dosya eşleşti. **11 P0, 5 P1, 3 P2 açık.** G2–G4 ve G6 BLOCKED, G5 ve G7 UNVERIFIED. [Sürüm kapıları](V1_FINAL_RELEASE_GO_NO_GO.md)
