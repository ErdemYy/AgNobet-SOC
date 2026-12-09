# AğNöbet v1.0 — Phase 4M-R altyapı kabul matrisi

3 Aralık 2026 · **`LAB_START_ALLOWED = FALSE`**. `PASS` yalnız bu koşumda yürütülen belirtilmiş kontrolü kapsar. Çalışan lab gerektiren testler **BLOCKED**. Motor ve replay kontrolleri **NOT RUN**. [Makine kanıtı](../../deploy/security-lab/runtime-acceptance-20261203.json) · [Phase 4M başlangıç matrisi](V1_SECURITY_LAB_INFRA_ACCEPTANCE.md)

| Test | Karar | Çalıştırılan kontrol ve kalan kabul |
| --- | --- | --- |
| LAB-INFRA-01 · Compose izolasyonu | **PASS** | Gerçek Compose render ve `desktop-linux` envanteri. Proje adı ve mount allowlist eşleşti, lab adıyla çakışan kaynak görülmedi. |
| LAB-INFRA-02 · Network izolasyonu | **BLOCKED** | Render’da iki `internal`/IPv4 `isolated` ağ, IPv6 kapalı ve yayınlanmış port yok. Runtime üyelik, route, IPv6 ve ağ kapsamı denetlenmedi. |
| LAB-INFRA-03 · PostgreSQL ayrımı | **BLOCKED** | Lab volume, DB ve rol tasarımı statik doğrulandı. Lab 17.6, `0012`, 40 tablo, 41 FK, beklenen indeksler, runtime DDL reddi ve readiness ölçülmedi. |
| LAB-INFRA-04 · Redis ayrımı | **BLOCKED** | Pinli 8.4.8 imajı yerelde bulundu. Lab default erişim reddi, health/API/worker PING, kapsam dışı komut ve stream/DLQ namespace testleri denenmedi. |
| LAB-INFRA-05 · Credential izolasyonu | **BLOCKED** | Statik mount ve URL reddi geçti. Secret dizini, NTFS ACL ve container credential görünürlüğü için runtime kanıt yok. |
| LAB-INFRA-06 · Kaynak limitleri | **BLOCKED** | Bellek, CPU, PID ve tmpfs bütçesi render’da eşleşti. Cgroup/HostConfig efektif sınırları ve tüketim gözlenmedi. |
| LAB-INFRA-07 · Lab Target | **BLOCKED** | `/health` endpoint’ine istek gönderilmedi. Lab içinden tek kontrollü istek, yanıt gövdesi ve timeout kanıtı bekliyor. |
| LAB-INFRA-08 · Lab Client | **BLOCKED** | Pasif entrypoint statik olarak doğrulandı. Çalışan süreç, capability ve beklenmeyen trafik yokluğu denetlenmedi. |
| LAB-INFRA-09 · Offline pipeline | **PASS** statik/biçim, **NOT RUN** motorlar | Beş yerel imaj digest’inin ikisi offline motor referansı. Ürün validator’ü Golden dosyanın biçim, SHA-256 ve 19.259 paketini doğruladı. Suricata/Zeek, pipeline ve replay çalışmadı. |
| LAB-INFRA-10 · Fail-closed | **PASS** | 11 test ve gerçek preflight. Yanlış bağlam/override, canlı volume/secret/URL, public bind, dış ağ, kaynak aşımı, imaj ve sahiplik sapmaları reddedildi. RAM kapısı gerçek ölçümle başlatmayı engelledi. |
| LAB-INFRA-11 · Güvenli durdurma | **BLOCKED** | Statik yabancı hedef reddi testi geçti. Lab container stop/restart, volume korunması ve veri kalıcılığı çalışma zamanında sınanmadı. |
| LAB-INFRA-12 · Canlı sistem koruması | **PASS** | 25 container, 24 ağ ve 48 volume parmak izi eşleşti. PostgreSQL, Redis, Git, RC2 ZIP, sekiz model, 4K/4K-T yedekleri, rollback ve Golden dosya değişmedi. |
