# AğNöbet v1.0 — Kaynak duyarlı yürütme planı

3 Aralık 2026, TRT · Planlama tamamlandı. Çalışma paketleri öneridir. Bu fazda test, geliştirme, servis, motor, lab ve trafik yürütülmedi.

## Kaynak varsayımları

| Sınıf | Planlama sınırı ve kanıt |
| --- | --- |
| LOW | Küçük dosya kümesinde statik okuma, mevcut ekran/artifact inceleme. Tek prosesli saf Python/mock ancak kaynak uygunluğu ve fixture bağı kanıtlandıktan sonra. 4M-B geçmişte yaklaşık 80 MiB tepe working set ve 65 MiB commit, 4M-A3.2-P regresyonu yaklaşık 90 MiB tepe working set gördü. A3.2-P kontrollü QA başlangıcı **2,5 GiB**, devam rezervi **1,5 GiB** idi. 4P tek örneği **2,09 GiB** olduğundan o profilin bu örnekte tekrar koşumu açılmaz. |
| MEDIUM | İzole API/DB/Redis veya tek browser profili; birleşik gerçek tüketim yeniden ölçülür. Canlı 4K-T bakım yürütücüsünün kendi kapısı **kararlı 2 GiB** ve ayrı disk/tahliye/restore. |
| HIGH | Tek motor pilotu başlangıç host RAM **4 GiB**, devam **3 GiB**, commit payı ≥1 GiB. VM görünür RAM ≥3 GiB ve rezervasyon sonrası ≥2 GiB, host/VM disk ≥2 GiB ve taze bağımsız kanıt. Tam lab başlangıç **6 GiB**, önceki 4M-R’de yedi yeni örneğin ve controller preflight’ının tamamı geçmeli. Paralel motor ve geniş final suite için kapasite ayrı ölçülür. |
| UNKNOWN | Bağımsız Windows hedefi, tüm final kombinasyonu, fiziksel mobil GPU ve production soak için kapasite bu hosttan türetilemez. Hedef preflight ile doğrulanır. |

4M altyapısının geçmiş Compose tahmini normalde **928 MiB / 1,75 vCPU**, migration aşamasında **896 MiB**. Bu bütçe 6 GiB host rezervini ve tam SOC ürün profili maliyetini kapsamaz. Tek motor önerisi **512 MiB, 1 vCPU, 64 PID, 120 s**, 32 MiB scratch ve 16 MiB output. Motor başına öneridir. Gerçek limit ve hard kota kanıtı açık. [4M-R](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md) · [A3.2 hazırlığı](V1_PHASE_4MA32_RUNTIME_PILOT_READINESS.md) · [4M-B kaynak kanıtı](V1_LOW_MEMORY_RESOURCE_EVIDENCE.md)

## En fazla üç kısa vadeli çalışma paketi

| Sıra | Paket | Aktif efor / kaynak | Kabul koşulu ve bağımsız fayda |
| --- | --- | --- | --- |
| 1 | **Aday kimliği ve final kanıt satırları** | P0 · LOW · 3–5 saat. Git ve manifest incelemesi; servis yok. | RC2’ye bağlı kanıt, sonraki çalışma ağacı ve önerilen final aday ayrı manifest satırlarında. Yol, commit/overlay, lockfile, imaj digest/config ID, fixture SHA, ortam ve test türü eşlenir. Her yerel P0 satırında kapanış kanıtı ve sahibi, eksiklerde açık karar bulunur. Bir sonraki regresyonun hangi adaya ait olacağını belirler. |
| 2 | **Kalıcılık, yetki ve SOC için hedefli test seçimi** | P0/P1 · LOW · 4–7 saat. Statik test/fixture denetimi ve mevcut ekran kanıtı. | Parser→detection→correlation→Incident→Orbital ID sözleşmesi, ACK/PEL/DLQ ve RBAC için test düğümü/fixture tablosu. Saf ve servisli gruplar ayrılır. Her grupta beklenen olumlu/olumsuz sonuç ve redakte kanıt yolu bulunur. Gelecekte yalnız saf grup, o günün kaynak kanıtı, ağ/alt süreç izolasyonu ve yetki uygunsa tercih edilir. Bu paket çalıştırma olmadan bitirilebilir. |
| 3 | **Bağımsız Windows ve PostgreSQL rollback hazırlığı** | P0 · LOW · 4–6 saat. Runbook, manifest ve kılavuz incelemesi; servis yok. | Bağımsız Windows checklist, ZIP/hash ve ilk/ikinci başlangıç kanıt yolları doğrulanır. 4K-T’nin canlı VERIFY, güncel yedek, ayrı restore, writer/lock, abort ve yeni yazı uzlaştırması maddeleri kod/kanıt ile eşlenir. Hedef makine, bakım penceresi ve onay bekleyen satırlar kayıtlı olur. İki bloke yürütme kolunu güncel ve denetlenebilir kılar. |

Paketler birbiriyle veri paylaşır ve tek başlarına tamamlanabilir. Yeni ürün özelliği, tam suite, derleme, kurulum ve geniş tarama kısa vadeli iş sırasının dışında. Uygunluk ileride kanıtlanırsa hedefli saf testte tek grup, açık fixture allowlist’i, bağımlılık değişikliği olmadan ölçülen peak RAM ve dosya/alt süreç/ağ sınırı kaydedilir. [Bağımsız kurulum](../runbooks/V1_INDEPENDENT_INSTALL_QA.md) · [Bakım](V1_POSTGRES_LIVE_MAINTENANCE_RUNBOOK.md) · [Recovery](../runbooks/V1_LOCAL_RECOVERY.md)

## Bloke yürütmeler ve ilk adım

| İş | Kesin blokaj | Gerekli kanıt ve risk | Kullanıcı ortamı veya yetkisi | Blokaj açılınca ilk iş |
| --- | --- | --- | --- | --- |
| Gerçek tek motor pilotu | **P0.** 4 GiB host başlangıç kapısı; gerçek guest bağ, quota, pin, sahiplik ve lease/transport kabulü eksik. | Taze session kaynakları, tek aktif motor, doğru digest ve cgroup, cleanup/release. Paylaşılan daemon’da kaynak ve veri riski. | Yeterli yerel host veya yetkili izole alternatif, ayrı pilot ve offline girdi onayı. | İzinli hedefi ve bağımsız kaynakları doğrula. Eksik diğer P0’lar için kapalı kal. |
| Tam güvenlik labı | **P0.** 6 GiB, geçmiş controller kaynak reddi. | Yedi geçerli örnek, preflight, ağ/role sınırı, health, stop/restart, veri ve cleanup. Yanlış bağlanma/başka proje riski. | Kaynağı uygun host, lab ve yalnız izinli namespace/volume onayı. | Yedi pasif ölçüm ve controller sahiplik/preflight kaydı. |
| Hard quota enforcement | **P0.** Hedef ext4/XFS mount, ayrı domain, hard byte ve inode kanıtı yok. | Capability ve yapılandırma okuması, byte ve inode için ayrı gerçek kernel reddi, serbest kaynaklar. Disk dolumu/bellek baskısı. | Paylaşımlı host store dışında özel mount ve ayrı sınır testi onayı. | Önce uygun mevcut guest filesystem ve mount kimliği için salt okunur kanıt. |
| Guest attestation | **P0.** Windows ve daemon gözlenmiş, güvenilir collector ve HMAC’li boot/namespace eşliği yok. | Tek kullanımlık challenge, taze imzalı source ve gerçek VM mount/cgroup/PID binding. Yanlış platforma admission riski. | Ayrı güvenilir collector kurulumu veya mevcut onaylı collector, yerel kimlik ve anahtar yönetimi yetkisi. | Collector kökeni ve hizmet sınırını doğrula; taze yalnız metadata snapshot kaydet. |
| Canlı PostgreSQL `0012` | **P0.** 4K-T kararlı 2 GiB aşamasında kaldı. Auth VERIFY tarihsel PASS; yeniden geçerlilik gerekli. | İki geçerli kaynak örneği ve yürütücü kapıları, yedek/restore, tahliye, canlı GIN/FK/diff/restart/API. Veri kaybı ve kilitlenme. | Ayrı güncel bakım ve rollback yetkisi; restore için izole hedef. | Tahliyeden önce kaynak kapısı ve salt okunur kimlik/lock baseline; devam için onaylı yeni yedek zinciri. |
| Bağımsız Windows 11 | **P0.** Ayrı hedef ortam ve operatör onayı yok. | Aynı RC2 hash’iyle temiz kurulum, ayrı Docker/data, ilk/ikinci başlatma, 12 alan, PCAP/SOC ve recovery. Hosttan miras alınan bağımlılık riski. | Yetkili Windows 11 PC veya VM, ayrı Docker ve test erişimi. | Hedef izolasyonu/preflight ve orijinal ZIP SHA kontrolü. |
| Phase 4N offline senaryolar | **P1.** 4M-R kabulü ve ayrı çalıştırma onayı bekleniyor. **NOT STARTED.** | Sağlıklı ürün profili, Mod A/B ayrımı, onaylı offline fixture, pozitif/negatif kanıt ve rollback. Scope/fixture karışması riski. | Yalıtılmış lab ve 4N kapsamı için ayrı onay. | Runtime matrisi ve kullanılacak hazır sentetik fixture manifestini incele. |
| Tam SOC uçtan uca kabul | **P0.** Son aday kimliği, gerçek motor ve izole persistence/güvenlik ile bağımsız hedef birleşik kanıtı yok. | Adaya bağlı PCAP→motor→stream→kalıcılık→detection/correlation→Incident/evidence→Yörünge. RBAC, release ve replay. Kaybolan/yanlış bağlanan kanıt, yetki sızıntısı. | İzole dolu veri ortamı, browser ve test rolleri, kabul için ayrı yetki. | Final aday manifesti, beklenen sayaçlar, normal/negatif kontroller ve redaksiyon planını önceden doğrula. |

Ayrı açık onay kapsamında değerlendirilmesi gereken diğer eylemler arasında canlı Redis veya PostgreSQL ayarı/rol/credential değişikliği, Git checkpoint ve yayın, final paketleme, varsa fiziksel güç kaybı provası ve tüm harici üretim erişimi bulunur. Eski onaylar 4P’de çalıştırılmadı. Phase 4N ve akademik sunum başlatılmadı.

[Kalan işler](V1_REMAINING_WORK_REGISTER.md) · [Kritik yol](V1_RELEASE_CRITICAL_PATH.md)

