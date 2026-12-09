# AğNöbet v1.0 Phase 4S — Açılış sonrası kaynak kabulü

**V1 DOCKER RESOURCE ADMISSION BLOCKED**

4 Aralık 2026, TRT. Tek normal Docker Desktop açılışı sonrasında yerel Linux daemon doğrulandı. Tek motorun Windows RAM eşiği ölçüm penceresinde karşılandı. Tam 4M için 6 GiB eşiği hiçbir açılış sonrası örnekte karşılanmadı. Tek motor pilotunun guest kimliği, guest RAM/disk rezervi, hard kota, imaj ve sahiplik kapıları açık. Varsayılan `bridge` ID farkı ve AFET360 ağ referansı ayrıca incelenmeli. [Açılış, restart policy ve tam envanter](V1_DOCKER_CONTROLLED_STARTUP_OBSERVATION.md)

## Windows host ölçümleri

Toplam fiziksel RAM **15,245 GiB** (16.369.221.632 bayt), 16 mantıksal CPU. C: toplam **475,854 GiB**. Açılıştan hemen önce kullanılabilir RAM **7,383 GiB**. WSL çalışma seti satırları Windows `vmmemWSL` sürecine aittir. Tüm kapasite değerleri GiB.

| Saat (TRT) | Kullanılabilir RAM | Commit kullanımı | Commit limiti | Commit payı | CPU | C: boş | VmmemWSL çalışma seti |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| 19:09:15.551 | 7,383 | 11,208 | 21,539 | 10,331 | %12 | 177,023 | — |
| 19:11:08.897 | 4,777 | 14,234 | 21,539 | 7,305 | %0 | 176,984 | 1,908 |
| 19:11:10.131 | 4,731 | 14,257 | 21,539 | 7,282 | %3 | 176,984 | 1,908 |
| 19:11:11.092 | 4,741 | 14,247 | 21,539 | 7,292 | %0 | 176,984 | 1,908 |
| 19:11:12.046 | 4,749 | 14,243 | 21,539 | 7,296 | %8 | 176,984 | 1,908 |
| 19:11:12.739 | 4,754 | 14,243 | 21,539 | 7,296 | %0 | 176,984 | 1,908 |
| 19:12:06.101 | 5,659 | 13,355 | 21,539 | 8,185 | %5 | 176,993 | 1,076 |

Açılış izlemesindeki düşük örnek 19:09:26.153 TRT’de **4,590 GiB** kullanılabilir RAM ve **7,140 GiB** commit payıydı. Beş envanter örneği **4,731–4,777 GiB**, son kaynak örneği **5,659 GiB** kullanılabilir RAM gösterdi. Son örnekte `vmmemWSL` çalışma seti **1,076 GiB**. Açılışta yeni `StartedAt` veya çalışan container görülmedi, container bazlı stats boş döndü. Dolayısıyla bu ölçümler AFET360 ve canlı AğNöbet servislerinin çalıştığı bir yük profilini kapsamıyor.

## Linux VM ve dosya sistemi

| Ölçüm | Sonuç |
| --- | --- |
| Backend | Docker Desktop Engine 29.9.3, `desktop-linux`, doğrulanmış yerel named pipe, daemon ID `73b04161-5e7b-49d2-985f-d6407bf87824`, WSL2 `6.18.58.1-microsoft-standard-WSL2`. |
| VM toplam RAM | Docker Engine `MemTotal` **7,383 GiB** (7927103488 bayt), 16 daemon CPU. Guest `/proc/meminfo` üzerinden bağımsız doğrulama **UNVERIFIED**. |
| VM kullanılabilir RAM ve rezerv | `MemAvailable`, rezervasyon sonrası serbest RAM ve imzalı guest kimliği **UNVERIFIED**. Yetkili daemon–guest bağıyla ölçüm alınamadı. |
| Cgroup | Daemon `v2`, driver `cgroupfs`; bellek, swap, PID ve CPU CFS quota desteğini bildiriyor. Guest `cgroup.controllers` listesi, etkin `memory`, `cpu`, `pids`, I/O yeteneği ve pilot cgroup limit readback’i **UNVERIFIED**. |
| Dosya sistemi | Docker data root `/var/lib/docker`, storage `overlayfs`. Guest filesystem toplamı/boş alanı, scratch rezervi, hard byte/inode kota uygulaması **UNVERIFIED**. C: ölçümü yukarıda. |

Dağıtım durumu yalnız listeleme ile okundu. Guest sayaçları için dağıtım uyandırılmadı, container oluşturulmadı ve `docker exec` kullanılmadı.

## Tek motor pilotu

| Kapı | Phase 4S değerlendirmesi |
| --- | --- |
| Windows başlangıç ≥4 GiB, devam ≥3 GiB | **Ölçüm PASS.** Gözlenen örnekler eşiklerin üzerinde. Motor yükü altında devam eşiği **UNVERIFIED**. |
| Windows commit payı ≥1 GiB, CPU ≤%75 ve ≥4 mantıksal CPU | **Ölçüm PASS.** 16 mantıksal CPU. Örneklenen commit payı ve CPU sınırlar içinde. |
| VM toplam ≥3 GiB, rezervasyon sonrası kullanılabilir ≥2 GiB | Engine toplam göstergesi **PASS**. Bağımsız guest kimliği, kullanılabilir RAM ve rezerv **UNVERIFIED**. |
| Host ve guest scratch boşluğu ≥2 GiB, gerçek hard byte/inode kota reddi | Host C: **PASS**. Guest scratch ve gerçek kota **UNVERIFIED**. |
| Motor image digest ve config ID | Yerelde ürün etiketleri `agnobet-suricata:8.0.8-runtime` ve `agnobet-zeek:9.0.1-runtime` bulunamadı. Aşağıdaki aday etiketler mevcut. Pilot için onaylı digest/config ID ve binary eşliği **UNVERIFIED**. |
| Container ownership, lease/orphan güvenliği ve efektif cgroup limitleri | **UNVERIFIED.** Pilot container oluşturulmadı. 512 MiB, 1 vCPU, 64 PID, 120 saniye ve swap kapalı bütçesi uygulanmadı. |
| Envanter ve yürütme yetkisi | **BLOCKED.** `INVENTORY_DELTA_UNRESOLVED`, AFET360 ağ referansı ve ayrı yürütme onayı açık. |

Yerel `linux/amd64` aday metadata’sında Suricata `agnobet-suricata:8.0.8-v1qa` config ID `sha256:23ce8a329e7789affedb7127d23ec677a54f573686af8beace20a57872c1b7d8`, aynı SHA ile `agnobet-suricata` RepoDigest mevcut. Zeek `agnobet-zeek:9.0.1-r7-ubuntu-minimal` config ID `sha256:fbffe5246dfdd863f8a7e8803b39a0911288a9f5bef22ea9c517adc802760737`, aynı SHA ile `agnobet-zeek` RepoDigest mevcut. PostgreSQL ve Redis’in özel canlı servis image kimlikleri açılış raporunda. [Pilot kabul bütçesi](V1_PHASE_4MA32_REAL_PILOT_DECISION.md)

**`RUNTIME_PILOT_ALLOWED = FALSE`**  
**`REAL_QUOTA_ACCEPTED = FALSE`**

## Tam 4M laboratuvarı

**`LAB_START_ALLOWED = FALSE`**. Gözlenen host kullanılabilir RAM **6 GiB altında**. Phase 4M-R controller çalıştırılmadı. Controller’ın kendi üç host örneği, CPU sınırı ve çekirdek sayıları, Linux/daemon CPU ve VM toplam ≥3 GiB, guest kullanılabilir ≥3 GiB ve host/guest disk ≥2 GiB ölçümleri bağımsız kabul olarak bekliyor. Windows/context ve Engine önkoşulları gözlendi. İncelenmiş HEAD ve kaynak hash’leri, ACL ve sahiplik token’ı, Compose yapılandırması ile image pin’leri, mevcut kaynak sahipliği ve çakışma denetimi, izole ağlar ve volume’ler, servis sandbox/cgroup sınırları, migration ve veri ayrımı kontrolleri Phase 4S’te yürütülmedi. [Controller](../../deploy/security-lab/controller.py) · [Phase 4M-R kabul kaydı](V1_PHASE_4MR_RUNTIME_ACCEPTANCE.md)

## Ayrı onayla en küçük gerçek servis testi

Önce varsayılan ağ farkı, AFET360 bağlantı referansı ve QA kaynak rezervi netleştirilmeli. Ardından ayrı yetkiyle yalnız benzersiz proje ve sahiplik etiketli, sentetik verili, yeni izole Redis 8.4.8/R9C ile PostgreSQL 17.6 QA kaynaklarını hazırlayıp Phase 4R’nin iki kimlik vakasını çalıştırmak en küçük kabul adımıdır. İki stream’de aynı ham mesaj ID’sinin ayrımını ve aynı event UUID’sinin farklı payload ile çatışmasını kontrol et. Yetki, bu QA kaynaklarının oluşturulması ve çalıştırılması, sadece QA verisine yazılması, kontrollü DLQ reddi ve kayıp ACK yanıtı, PEL/DLQ/DB/audit mutabakatı ve yalnız bu QA kaynaklarının sahiplik kontrollü kapatılması için ayrı verilmelidir. Canlı Redis/PostgreSQL, motorlar, Golden PCAP, 4N ve E2E yürütülmedi. [Phase 4R kabul kapsamı](V1_PHASE_4R_REDIS_IDENTITY_INTEGRITY.md) · [Gerçek servis yürütme planı](V1_REAL_SERVICE_ACCEPTANCE_EXECUTION_PLAN.md)
