# Phase 4T — QA kaynakları, izolasyon ve koruma

**`QA_RESOURCE_ADMISSION = PASS`** · Tek düşük bütçeli Redis/PostgreSQL QA koşusu. Başlangıç envanteri 19:22:41.598 TRT, son envanter 19:33:06.913 TRT. Ham kanıt `%LOCALAPPDATA%\AgNobet\v1-real-service-qa\agnobet-v1-g4qa-e23af67e-41c2-4e2e-a837-8f635cb2b2e4`. Kullanıcıya özel Windows ACL ile oluşturuldu. QA parolaları ve geçici ACL dosyası temizlikte kaldırıldı.

## Daemon, bridge ve AFET360

`desktop-linux`, `npipe:////./pipe/dockerDesktopLinuxEngine`, daemon `73b04161-5e7b-49d2-985f-d6407bf87824`, `/var/lib/docker`, Engine 29.9.3, Linux WSL2 `6.18.58.1-microsoft-standard-WSL2`, cgroup v2. Başlangıçta 25 container, 24 ağ, 48 volume ve 0 çalışan container vardı. Docker/WSL yeniden başlatılmadı.

Phase 4S’te görülen varsayılan `bridge` ID’si `19827c56e1f65b47e2d711d02cbd59cf7de364467e515d982adf8cde14d82cd1`. Phase 4T başlamadan önce okunan ID `6ba0e22468cd1fa6d33d475fec436c404d66a576e37e97ee799342445188fc82`, oluşturma zamanı 19:17:14.902 TRT. Farkın kaynağı teyit edilmedi. Durmuş `afet360-eq-runtime-postgis` içindeki `61fedb4f03d121fef4a7a302ca89d45c7828030f71e25fbfcf3b97ea6f958d00` ağ referansı hâlâ katalog dışında. Varsayılan bridge boştu ve Phase 4T boyunca envanteri değişmedi. **`INVENTORY_DELTA_UNRESOLVED`** sürüyor.

QA ağının farklı tam ID ile oluşturulduğu, yalnız üç beklenen endpoint içerdiği, IPv6 kapalı olduğu, `Internal=true` ve IPv4 gateway mode `isolated` olduğu doğrulandı. Üç container’ın da cgroup readback’i ve route tablosu okundu. Varsayılan route, port publish veya default bridge üyeliği yok. İstemci yalnız geçici `127.0.0.1` dinleyicisinden, sahipliği ve tam ağ kimliği her bağlantıda doğrulanan yardımcı container’ın stdio taşıyıcısıyla sabit QA PostgreSQL/Redis portlarına gitti. Docker portu, diğer projelerin DNS keşfi ve dış ağ bağlantısı kullanılmadı. `bridge-assessment.json`, `isolation.json` ve `QA-CGROUP` bu kararı destekliyor.

## Kaynak bütçesi ve ölçümler

PostgreSQL ve Redis sınırları incelenen repo profilindeki 512/256 MiB ve 0,75/0,50 CPU değerlerini kullandı. Test taşıyıcısı 96 MiB, 0,25 CPU, 24 PID. Toplam **864 MiB hard limit**, **1,50 CPU**, **152 PID**, swap **0**. RAM bütçesine bounded tmpfs dahil. PostgreSQL veri, socket ve temp toplamı 272 MiB, Redis veri 96 MiB ve AOF kopyası için container içi 64 MiB shm. Container log bütçesi 2 MiB × 2 dosya × 3 container. Docker volume oluşturulmadı. Başlangıçta host ve guest RAM ≥3,25 GiB, commit payı ≥2 GiB, örnek CPU ≤%75 ve iki dosya sisteminde ≥3 GiB boşluk arandı. Koşu sırasında 2 GiB host/guest RAM ve 1 GiB commit rezervi uygulandı.

| Ölçüm | Başlangıç | Test penceresi |
| --- | --- | --- |
| Windows kullanılabilir RAM | 5,60–5,61 GiB | 4,82–5,42 GiB |
| Windows commit payı | 8,04–8,07 GiB | 6,87–7,72 GiB |
| Windows CPU | %0–6 | %0–16 |
| Windows C: boş | 176,63 GiB | 176,29–176,33 GiB |
| WSL MemTotal / MemAvailable | 7,38 / 6,65–6,66 GiB | 7,38 / 6,44–6,57 GiB |
| WSL Docker disk | 1006,85 GiB toplam, 917,19 GiB boş | 917,19–917,19 GiB boş |

Çalışan `docker-desktop` dağıtımından salt okunur `/proc/meminfo`, `df` ve cgroup controller verisi alındı. `cpu`, `memory`, `pids`, `io` gözlendi. Ölçümler bu QA kabulüne aittir. Motor pilotu, gerçek scratch kota kabulü ve tam 4M laboratuvarı kapıları ayrı ve kapalıdır.

| QA kaynak | Hard limit | Gözlenen Docker RAM tepesi | Gözlenen PID tepesi | Disk/veri kanıtı |
| --- | --- | ---: | ---: | --- |
| PostgreSQL | 512 MiB, 0,75 CPU, 64 PID | 104,50 MiB | 9 | DB 10.038.419 bayt; okunabilir log 10.141 bayt. |
| Redis | 256 MiB, 0,50 CPU, 64 PID | 20,14 MiB | 8 | Redis iç tepe 1.853.088 bayt; AOF 46.924 bayt ve write status `ok`; restore kopyası 56 KiB blok kullanımı; okunabilir log 5.556 bayt. |
| Test taşıyıcısı | 96 MiB, 0,25 CPU, 24 PID | 92,38 MiB | 19 | Okunabilir log 0 bayt. |

Docker değerleri örneklenmiş tepelerdir. Taşıyıcının ilk OCI exec hatası ayrı worker denemesinde görüldü. Sonraki taze deneme geçti ve koşu boyunca gözlenen test sonuçları korundu.

## İmaj, tam kimlik ve temizlik

PostgreSQL 17.6 config ID ve RepoDigest SHA-256 `ef257d85f76e48da1c64832459b59fcaba1a4dac97bf5d7450c77753542eee94`, Redis 8.4.8 `35b3979c49e47dd206645bf8416fad4f93dd7527f925a6426a2594cf16bf6e63`, Python 3.13-slim taşıyıcısı `168d3a5d10f2152f8e8d77b6843ac82c22a846cfefeef7afdf9aa630404e82a7`. Üçü de yerel `linux/amd64` pin’leri. Pull yapılmadı.

| Nesne | Tam ID | Oluşturma (TRT) | Final |
| --- | --- | --- | --- |
| network | `1349e2f34912d52508d422c988897fd9feb71861afc80aabcf66edb8f6d41999` | 19:22:46.531 | Kaldırıldı |
| postgres | `2103fde89c196a7762097d2c6e265d6da463c54fb86b5b659e16d0604673f561` | 19:22:46.746 | Kaldırıldı |
| redis | `f042e2c1490cc857604f546a682f8d2a3d94842f32f8018f0418957c4833b58e` | 19:22:47.024 | Kaldırıldı |
| helper | `f3ccafa88d438ab50aa7874e687ee548b4f6d4a4e6d81d89d07147c4b505cdff` | 19:22:47.292 | Kaldırıldı |

Her kaynak `app=agnobet`, `purpose=v1-g4-isolated-qa`, koşuya özgü `qa-run-id` ve `created-by=codex-approved-qa` etiketi taşıdı. Ham manifest `qa-manifest.json`. Uygulama bağlantıları ve yardımcı alt süreçler kapatıldı. Taşıyıcı, PostgreSQL ve Redis tam ID/etiket kontrolünden sonra durdurulup silindi. Boş internal ağ kendi tam ID/etiket kontrolüyle kaldırıldı. Veriler container’a ait bounded tmpfs'teydi. Ayrı QA volume, orphan ve karantina nesnesi yok. `cleanup.json` 25/24/48 başlangıç ve bitiş satırlarında fark olmadığını doğruladı. AFET360, AğNöbet canlı servisleri, tüm ağ ve volume sahiplik metadata’sı ile iki rollback volume’ünün kimlikleri eşleşti. Volume’ler `agnobet-phase4k-20261201_rollback` (`2026-12-01T14:56:27Z`) ve `agnobet-phase4kt-20261201_rollback` (`2026-12-01T15:46:58Z`), driver `local`.

## Repo ve korunan artefaktlar

Branch `main`, HEAD `899eb486c876b1bef73df699e1fc4a7079c294c5`, index SHA-256 `e0a4a858caf3517377574ecc147b163cb7ec86a49ce9306d622ba8c6249dc17e`, stage boş. Üç Phase 4T raporu hariç 1.073 çalışma ağacı girdisi ile 133 önceki Git durum satırının özetleri aynı. RC2 ZIP, Golden PCAP, sekiz model ve iki şifreli 4K/4K-T yedeği **12/12** başlangıç, bitiş ve tarihsel SHA-256 eşleşmesi verdi. Ham dosyalar `protection-before.json` ve `protection-after.json`. Bu koşunun repo değişikliği üç Türkçe rapordur. [Kabul ve sonraki küçük adım](V1_PHASE_4T_REAL_REDIS_POSTGRES_ACCEPTANCE.md)
