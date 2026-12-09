# AğNöbet v1.0 — Phase 4M-R çalışma zamanı kabulü

**V1 PHASE 4M-R BLOCKED — RESOURCE SAFETY GATE** · 3 Aralık 2026

**`LAB_START_ALLOWED = FALSE`**. Yedi Windows host örneğinin tamamı 6 GiB kullanılabilir RAM eşiğinin altında kaldı. Mevcut controller da kendi üç örneğiyle aynı kararı verdi ve kod `2` ile çıktı. Lab başlatılmadı. [Makine kanıtı](../../deploy/security-lab/runtime-acceptance-20261203.json) · [Mevcut işletim kılavuzu](V1_SECURITY_LAB_OPERATIONS_RUNBOOK.md)

## Güncel kapasite ölçümleri

Windows toplam fiziksel RAM 16.369.221.632 bayt (**15,25 GiB**). Docker Desktop Engine 29.9.3, Compose 5.7.1 ve `desktop-linux` bağlamı doğrulandı. Zamanlar İstanbul saatidir.

| Örnek | Saat | Windows kullanılabilir RAM | CPU |
| --- | --- | --- | --- |
| 1 | 16:46:18 | 4,868 GiB | %28 |
| 2 | 16:46:21 | 4,906 GiB | %32 |
| 3 | 16:46:24 | 4,873 GiB | %8 |
| 4 | 16:46:27 | 4,891 GiB | %10 |
| 5 | 16:46:31 | 4,901 GiB | %15 |
| 6 | 16:46:34 | 4,914 GiB | %10 |
| 7 | 16:46:37 | 4,941 GiB | %4 |

En düşük **4,868 GiB**, en yüksek ve son **4,941 GiB**. Phase 4M son ölçümleri **4,24–4,28 GiB** idi. Docker/WSL’de 16 mantıksal CPU, 7,38 GiB toplam ve 6,54 GiB kullanılabilir RAM vardı. Windows diski 185,12 GiB, Docker diski 917,18 GiB boştu. WSL payı bağımsız ölçümdür. Çalışan container’lar `agnobet-postgres-1`, `agnobet-redis-1` ve `afet360-eq-runtime-postgis` idi. [Önceki Phase 4M ölçümü](../../deploy/security-lab/acceptance-20261201.json) · [Güncel örneklerin ham kaydı](../../deploy/security-lab/runtime-acceptance-20261203.json)

## Yapılandırma ve kalan çalışma zamanı kabulü

Mevcut yapılandırma ve runbook incelendi. Compose render, kaynak hash’leri, proje sahipliği, 11 statik fail-closed testi ve beş yerel digest referansı geçti. `agnobet-security-lab` için mevcut container, ağ, volume veya secret dizini bulunmadı. Render iki ayrı `internal` ağ (`data`, `traffic`), `isolated` IPv4 gateway modu ve IPv6/host port yayını kapalı yapı gösterdi. Canlı veri/secret mount’u, host network, privileged ve socket mount kapsam dışı. App, PostgreSQL, Redis ve offline motor imajları için pull/build yapılmadı. [Önceki uygulama raporu](V1_PHASE_4M_SECURITY_LAB_IMPLEMENTATION.md) · [Compose](../../deploy/security-lab/compose.yml) · [Policy testleri](../../deploy/security-lab/test_policy.py)

| Servis | RAM | vCPU | PID |
| --- | --- | --- | --- |
| `postgres` | 512 MiB | 0,75 | 64 |
| `migrate` (tek sefer) | 384 MiB | 0,50 | 64 |
| `redis` | 256 MiB | 0,50 | 64 |
| `target` | 96 MiB | 0,25 | 24 |
| `client` | 64 MiB | 0,25 | 16 |

Yapılandırma her servis için 16 MiB `/tmp`, normal çalışma için 928 MiB / 1,75 vCPU ve dört çalışan container öngörür. İlk migration sırasında öngörülen tepe 896 MiB / 1,25 vCPU. Runtime limitleri ve tüketim ölçülmedi. Ağ üyeliği, IPv4/IPv6 rota sınırları, lab PostgreSQL `0012`/40 tablo/41 FK/indeksler ve rol reddi, Redis ACL/namespace, credential erişim sınırı, Target ve pasif Client, durdurma/yeniden başlatma ve veri kalıcılığı kaynak kapısı nedeniyle bekliyor. Controller ve altyapı kaynak kodu değişmedi. [Kabul matrisi](V1_SECURITY_LAB_RUNTIME_ACCEPTANCE_MATRIX.md)

## Golden PCAP ve canlı sistem koruması

Golden PCAP salt okunur biçim denetiminde **13.951.135 bayt ve 19.259 paket** verdi. Önce ve sonra SHA-256 `c143271d65557502c896e52d9fb604efb24536084a4b9f76d37f5456045d02aa`. Suricata, Zeek, replay, capture veya lab sağlık trafiği çalıştırılmadı. Tarihsel 711/619/1.330/16/3 sayıları bu fazda ölçülmedi. [Restorasyon raporu](V1_PHASE_4MQ_GOLDEN_PCAP_RESTORATION.md)

| Korunan kaynak | Önce ve sonra |
| --- | --- |
| Canlı PostgreSQL | 17.6 / Alembic `0011`, salt okunur gözlem/tespit/vaka örneği `0 / 0 / 0`. Container, mount, başlangıç ve restart parmak izi eşleşti. |
| Canlı Redis | 8.4.8 ve R9C container/mount/başlangıç kimliği eşleşti. Canlı Redis portuna bağlanılmadı. |
| Git ve RC2 | `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5`, boş index. RC2 ZIP SHA-256 `3ae5ff93f9a407e233cb46ff2aa7abf9646484363e8ad3620ba5d8cb17ea6277`. |
| Modeller ve yedekler | Sekiz dosya hash’i ve RC2 arşiv eşliği, Phase 4K/4K-T şifreli yedek hash’leri ve rollback volume kimlikleri eşleşti. |
| Docker envanteri | 25 container, 24 ağ, 48 volume. Bu fazın başlangıç ve son parmak izleri eşleşti. |

Phase 4K-T, 4G ve 5C **BLOCKED**. Resmî yerel v1.0 ve production **NO-GO**. Phase 4N ve 4O başlatılmadı. [Güncellenmiş Phase 4N hazırlığı](V1_PHASE_4N_UPDATED_READINESS.md)

## 16:50 TRT takip ölçümü

Kullanıcı onayıyla Spotify Launcher, Spotify Game Bar WebView, WhatsApp arka planı ve iki Windows Widget yardımcı süreci kapatıldı. Brave ana penceresi açık kaldı. Yedi yeni host örneği yaklaşık 6,28–6,39 GiB kullanılabilir RAM gösterdi. Ölçüm sırasında Docker Desktop ve `docker-desktop` WSL dağıtımı durmuştu. `desktop-linux` named pipe’ı erişilemediği için Docker/WSL kapasitesi ve güncel canlı kaynak envanteri doğrulanamadı. Canlı PostgreSQL ve Redis yapılandırmalarındaki `unless-stopped` nedeniyle Docker Desktop açılışı bu servisleri de otomatik başlatabilir. Takip denemesinde Docker Desktop, canlı servisler ve lab başlatılmadı. `LAB_START_ALLOWED = FALSE`. [Canlı Compose](../../docker-compose.yml) · [Redis Compose](../../docker-compose.redis-secure.yml)

## 16:51–16:52 TRT Docker Desktop açılışı

Kullanıcının açık onayıyla Docker Desktop açıldı. `agnobet-postgres-1` ve `agnobet-redis-1` otomatik başlayıp sağlıklı duruma geçti. Mevcut container kimlikleri ve volume adlarıyla çalışıyorlar. Salt okunur kontrolde PostgreSQL 17.6 / Alembic `0011` ve Redis 8.4.8 doğrulandı. Brave ana penceresi açık kaldı.

Açılıştan sonraki yedi host örneği 3,37–3,57 GiB kullanılabilir RAM gösterdi. Controller’ın bağımsız üç örneği de 6 GiB altında kaldı ve preflight çıktı kodu `2` oldu. `LAB_START_ALLOWED = FALSE`. `agnobet-security-lab` envanteri boştu. Lab başlatılmadı. Docker Desktop ve iki canlı servis çalışır durumda bırakıldı.
