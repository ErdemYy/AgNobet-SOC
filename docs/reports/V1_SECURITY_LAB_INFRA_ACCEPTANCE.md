# AğNöbet v1.0 — Phase 4M altyapı kabulü

**V1 PHASE 4M INFRASTRUCTURE PREPARED — EXECUTION BLOCKED** · 1 Aralık 2026. `PASS`, tabloda belirtilen doğrulanmış kapsamı gösterir. Çalışma zamanı gereken satırlarda sonuç **BLOCKED**. Son preflight host RAM eşiğini karşılamadı. [Makine kanıtı][evidence]

## LAB-INFRA-01–12

| Test | Önkoşul ve yöntem | Sonuç | Kanıt ve kaynak |
| --- | --- | --- | --- |
| 01 Compose izolasyonu | `desktop-linux`, `validate-config`, `status` ve ad/etiket envanteri. | **PASS** statik. `agnobet-security-lab` eşleşen mevcut kaynak sayısı 0. | [Controller][ctl] · [Makine kanıtı][evidence]. CLI ve daemon envanteri. |
| 02 Network izolasyonu | İki `internal` bridge, `isolated` gateway, port yayını kapalı. `verify-isolation` ve runtime üyelik/default route gerekli. | **BLOCKED** runtime. Render politikası geçti, ağ yaratılmadı. | [Compose][compose] · [Makine kanıtı][evidence]. Yeni ağ veya paket yok. |
| 03 PostgreSQL ayrımı | Ayrı volume ve lab rolleri, migrate işi ve runtime read-only kimlik sorgusu. | **BLOCKED**. Yapılandırma kabul edildi, lab veritabanı/rolleri ve `0012` oluşturulmadı. | [Bootstrap][pg] · [Migrate][migration]. DB container tüketimi ölçülmedi. |
| 04 Redis ayrımı | Ayrı volume, default kapalı, `lab_health` için PING ve kapsam dışı read reddi. | **BLOCKED**. Lab ACL ve volume çalışma zamanında sınanmadı. Redis imaj kimliği yerelde doğrulandı. | [Redis][redis] · [Controller][ctl]. Redis lab container çalışmadı. |
| 05 Credential izolasyonu | Açık Compose girdisi, onaylı bind yolları ve URL denetimi. Gerçek NTFS izinleri ve container görünürlüğü için başlatma gerekir. | **BLOCKED** uçtan uca. Statik bind ve URL reddi testi geçti. Yeni secret üretilmedi. | [ACL][acl] · [Policy testi][policy]. Yalnız dosya/JSON denetimi. |
| 06 Kaynak sınırları | Compose’da CPU, bellek ve PID sınırları. `verify-resource-limits` çalışma zamanı gerektirir. | **BLOCKED**. Statik sınırlar geçti. Son host RAM örnekleri 4,24/4,27/4,28 GiB. 6 GiB eşiği nedeniyle cap’lerin efektif uygulanması ölçülmedi. | [Makine ölçümü][evidence] · [Compose][compose]. Container tüketimi yok. |
| 07 Lab Target | Çalışan `target` ve lab client’tan tek `/health` isteği, yalnız lab ağı. | **BLOCKED**. Fixture kodu ve sağlık komutu mevcut. Hiçbir hedefe istek gönderilmedi. | [Target][target]. Servis ve trafik yok. |
| 08 Lab Client | Pasif başlangıç süreci ve çalışma zamanı ağ/komut denetimi. | **BLOCKED** runtime. Statik entrypoint yalnız bekleme yapıyor. | [Compose][compose]. Client çalışmadı. |
| 09 Offline pipeline | Mevcut offline sözleşme, RC2 config digest’leri, yerel engine imajları ve ürün validator’ü. | **PASS** statik/PCAP formatı. Altı config hash’i eşleşti. Parser PCAP 3.136 bayt, 36 paket, SHA-256 eşleşti. Suricata/Zeek proses testi ve tam replay kapsam dışı. | [Makine kanıtı][evidence] · [Engine][engine]. Yerel hash ve 3 KiB PCAP okuması. |
| 10 Fail-closed | Gerçek render üzerinde kontrollü JSON mutasyonları, yanlış context ve sahiplik için temsili girdiler, gerçek preflight. | **PASS**. 11 test geçti. Yanlış context/override, canlı volume, farklı secret, bağlantı URL’si, public bind, dış ağ, kaynak aşımı, bilinmeyen imaj, proje çakışması ve yabancı stop hedefi reddedildi. Gerçek RAM kapısı `FALSE`. | [Policy testi][policy] · [Makine kanıtı][evidence]. Container veya ağ yaratılmadı. |
| 11 Güvenli durdurma | `stop`, etiket/run sahipliği ve izinli servis ID listesi. | **BLOCKED** çalışan duruşu. Gerçek boş envanterde `stopped: 0`, `volumes_preserved: true`. Temsili yabancı kimlik reddi geçti. | [Makine kanıtı][evidence] · [Controller][ctl]. Docker’a stop çağrısı gönderilmedi. |
| 12 Canlı sistem korunması | Önce/sonra Docker envanteri, salt okunur PG SELECT, Redis sürümü, Git ve dosya SHA-256. | **PASS** örneklenen ve karşılaştırılan alanlar. Git index boş, HEAD aynı. 21 container, 21 ağ, 41 volume parmak izi eşleşti. | [Makine kanıtı][evidence]. Salt okunur metadata, küçük SQL sorgusu ve dosya hash’leri. |

## Önce/sonra değişmezlik

- Canlı PostgreSQL 17.6 ve `0011`. Container ID, image, start time, restart count, mount ve ağ bilgileri eşleşti. Salt okunur sorguda iki örnekte de `network_observations`, `detection_signals`, `incidents` sayıları `0 / 0 / 0`.
- Canlı Redis 8.4.8 ve container kimlik ölçümleri eşleşti. Redis komutu yalnız binary sürümünü okudu. Canlı Redis ACL/stream üzerinde komut veya değişiklik yürütülmedi.
- RC2 ZIP SHA-256 iki ölçümde `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. Arşivdeki sekiz model dosyası diskteki sekiz dosyayla ve önceki örnekle eşleşti. 4K ve 4K-T şifreli yedek hash’leri eşleşti. 4K, 4K-T ve Redis rollback volume kimlikleri korunuyor.
- Git HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`. İzlenen ağaç ve index temiz. Phase 4M dosyaları eklenmemiş çalışma ağacı teslimidir. Sır dosyaları oluşturulmadı, Docker envanteri parola veya container environment değeri dışa aktarmadı. [Makine kanıtı][evidence]

[evidence]: ../../deploy/security-lab/acceptance-20261201.json
[compose]: ../../deploy/security-lab/compose.yml
[ctl]: ../../deploy/security-lab/controller.py
[policy]: ../../deploy/security-lab/test_policy.py
[pg]: ../../deploy/security-lab/postgres-roles.sh
[migration]: ../../deploy/security-lab/migrate.sh
[redis]: ../../deploy/security-lab/redis.conf
[acl]: ../../deploy/security-lab/secure-directory.ps1
[target]: ../../deploy/security-lab/target.py
[engine]: ../../apps/ingest/src/agnobet_ingest/engines.py
