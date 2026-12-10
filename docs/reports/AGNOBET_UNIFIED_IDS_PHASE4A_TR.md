# AğNöbet — Faz 4A: Suricata + Zeek Birleşik SOC Entegrasyonu

Tarih: 10 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` · Commit/push/ZIP: **yapılmadı**

## Özet

Gerçek Suricata 8.0.8 (yerel Windows) ve gerçek Zeek 9.0.2 (WSL2 sandbox), tek bir motor sözleşmesi (`agnobet-ids-engines-v1`) altında Windows SOC uygulamasına bağlandı. Her iki motor da **yalnızca çevrimdışı PCAP** üzerinde çalışır.

Bu görevde gerçek motorlar bir kez, lab fikstürü üzerinde birlikte çalıştırıldı:
- **Ön koşul:** 7,26 GiB boş RAM, Docker Desktop kapalı.
- **Sonuç:** 24 telemetri kaydı (Suricata 13, Zeek 11), 6 ortak akış, 1 sinyal ve 1 olay üretildi.
- **Kopya kontrolü:** Aynı PCAP'in ikinci gönderimi kopya olarak reddedildi.
- **Kapanış:** Koşudan sonra dağıtım `wsl --terminate` ile durduruldu.

Kanıt: `docs/evidence/unified-phase4a/real_unified_run.{py,json}`.

Fiziksel Wi-Fi yakalaması, ağ taraması, flood, Docker başlatma, sistem genelinde WSL değişikliği ve diske PCAP yazan bir yakalama **yapılmadı**. **Canlı yakalama ayrı ve açık onay gerektirir.**

---

## 1. Suricata adaptörü

Adaptör `ids_engines.suricata_health()` ve `native_suricata.analyze` (değişmedi) üzerine kuruludur. Pin değerleri değişmedi; `SENSORS_ROOT` yalnızca paketlenmiş uygulamada da bulunabilmeleri için eklendi.

| Denetim | Davranış |
|---|---|
| Çalıştırılabilir dosya | `suricata.exe` SHA-256 `5afc463e…6672`. Eşleşmezse durum `blocked` (`suricata_binary_unverified`). |
| Kurulum | Kurulu değilse durum `unavailable` (`suricata_not_installed`). Uygulama çökmez. |
| Yapılandırma | Windows profili (4 dosya) ve fikstür kuralları pinlidir. Dosya eksikse `unavailable`, pinden farklıysa `blocked`. |
| Çıktı | EVE JSON; `eve_max_bytes` sınırı vardır. |
| Sınırlar | 512 MiB bellek, zaman aşımı, Windows Job Object. |
| Canlı mod | Her zaman `live: "blocked"`. |

Gerçek koşu sonucu:

| Alan | Değer |
|---|---|
| Sürüm | 8.0.8 |
| Platform | `windows-native` |
| Süre | 0,365 sn |
| Çıkış kodu | 0 |

## 2. Zeek adaptörü

| Denetim | Davranış |
|---|---|
| Dağıtım | `agnobet-zeek-9.0.2`. Kurulu değilse durum `unavailable` (`zeek_wsl_not_installed`). **Otomatik kurulum ve otomatik başlatma yoktur.** |
| Sürüm ve imaj kaynağı | Zeek 9.0.2. İmaj manifest digest'i `sha256:72ce114e…f320`. |
| Sandbox pinleri | `sandbox.sh`, `wsl.conf` ve `agnobet.zeek` her koşuda doğrulanır. Eksik pin `zeek_pins_missing` verir. |
| Docker Desktop | Çalışıyorsa durum `blocked` (`docker_desktop_running`). Süreç listesi okunamazsa da Docker çalışıyor kabul edilir (güvenli taraf). |
| Loglar | conn, dns, http, ssh, ssl. |
| İzolasyon | cgroup v2 (512 MiB, swap 0, 1 CPU, 64 pid), setpriv 65534, yetki (capability) yok, salt okunur kök, `/mnt` ve `/usr/lib/wsl` ayrılmış. |

Gerçek koşu sonucu:

| Alan | Değer |
|---|---|
| Sürüm | 9.0.2 |
| Platform | `wsl2-linux` |
| Süre | 1,573 sn |
| CPU süresi | 0,50 sn |
| `oom_kill` | 0 |
| Çıkış kodu | 0 |

Zeek hata verirse Suricata sonucu yine yayımlanır; Zeek koşusu `failed` ve bir hata koduyla kaydedilir. Zeek hazır değilse kayıt `not_run` ve nedeniyle düşülür. `require_zeek=True` ise koşu tamamen reddedilir.

## 3. Windows API

Yeni uçlar `server.py` içindedir:

| Uç | Yetki | Açıklama |
|---|---|---|
| `GET /api/v1/windows/ids/engines` | Oturum | Motor hazırlık durumu, nedeni, sınırları ve sürümlü sensörlerin son koşusu. `auto_install: false`, `auto_start: false`, `live_capture: "requires_separate_consent"`. |
| `GET /api/v1/windows/ids/unified` | Oturum | Koşu başına ayrı sayaçlar ve audit sayısı. |
| `POST /api/v1/windows/ids/engines/analyze` | Yalnız admin + CSRF | Gövde tam olarak `{"case":"lab_fixture"}` olmalıdır. Sonuç `lab_simulation` olarak etiketlenir, `liveCounted: false`. |

Hata ve denetim kuralları:
- Gövde hatalıysa 422, yetki yoksa 403.
- Motor meşgulse 409 (`engine_busy`); motor hatasında 503.
- Her deneme `ids.engines.analyze` audit kaydı bırakır.

Sensör modeli:
- **Sürümlü Zeek sensörü:** `offline-zeek-9.0.2` sabit bir UUID ile eklendi (`uuid5 "agnobet:sensor:offline-zeek-9.0.2"`).
  - Sürümü yalnızca başarılı ve doğrulanmış bir koşudan gelir; o zamana kadar `engine_version: null` kalır.
  - Son koşu başarısızsa durumu `error / last_analysis_engine_failed` olur.
- **Eski sensör:** `offline-zeek-9.0.1` kayıtları ve kimliği korunur; `recorded_reference_engine` olarak işaretlenir.
- **Sağlık bilgisi:** Durum ve son koşu bilgisi kalıcı durumdan değil, yüklü gerçek koşulardan yeniden hesaplanır.

Test: `test_http_engine_routes_rbac_audit_dedup_and_counters`. Oturumsuz istek 401 alır; analist okuyabilir ama analiz başlatamaz (403); hatalı gövde 422 alır; ilk analiz 24 kayıt ekler; ikincisi kopya döner. Audit sayısı 2 olur ve 902 sensörü 9.0.2 sürümünü 11 gözlemle gösterir.

## 4. SOC ekranları

Mevcut tasarım korundu; yalnız var olan bileşenler kullanıldı (`MetricCard`, `Chip`, `Notice`, `Button`).

| Ekran | Değişiklik |
|---|---|
| Sensörler | Yeni `IdsEnginesPanel`: her motor için hazır/kullanılamıyor/engellendi durumu, nedeni (i18n allow-list), beklenen sürüm, doğrulanmış sürüm ("Henüz bir koşuyla doğrulanmadı"), sınırlar ve son koşu. Son birleşik koşu için 6 ayrı sayaç (kayıt, ortak akış, Suricata alarm kaydı, sinyal, olay, kanıt zinciri) ve "lab_simulation, canlı trafik değildir" etiketi. |
| Sensörler (admin) | "Lab fikstürünü analiz et" düğmesi gerçekten POST eder. Sonuç bildirimi yeni kayıt, kopya veya hata nedeni olabilir. Suricata hazır değilse düğme devre dışıdır. Analistler düğmeyi görmez. Ayrı bir admin yapılandırma sayfası eklenmedi; pin, sınır ve durum bilgisi bu paneldedir. |
| Telemetri | Mevcut Suricata/Zeek motor filtresi kullanılıyor; API testi `engine=zeek` filtresini doğruladı. |
| Tespitler | Yeni not: sinyaller, kayıtlı telemetriden dedektörlerin ürettiği tespitlerdir; her kayıt tespit değildir. Telemetri ekranına bağlantı verilir. |
| Olaylar / Kanıt | Koşu satırı motor sürümüyle birlikte platformu da gösterir (`windows-native` / `wsl2-linux` / `docker-recorded`). Yeni "Diğer motordaki aynı akış" bölümü motor, sürüm, `log:satır`, zaman ve kopyalanabilir kayıt SHA-256'sını listeler (en fazla 50). |
| Orbital | Yeni "İki motorun gördüğü akışlar" metriği, API'nin `flow_links` alanından gelir. Ayrıştırıcı her bağlantının iki motoru kapsadığını ve sayfadaki gözlemlere işaret ettiğini doğrular. |

Savunmacı ayrıştırıcı (`src/lib/ids-engines.ts`) şu yükleri reddeder: `auto_start: true`, `live` alanı `blocked` olmayan bir motor, hazır olduğu halde bir neden taşıyan bir durum, çevrimdışı koşuda canlı kayıt, `total ≠ suricata + zeek`.

## 5. 24 kayıtlık birleşik çevrimdışı doğrulama

| Ölçüt | Gerçek koşu (10.12.2026) | Kayıtlı çıktı testleri |
|---|---|---|
| Telemetri kaydı | 24 (Suricata 13 + Zeek 11) | 24 / 13 / 11 |
| Ortak akış (Community ID) | 6 | 6 |
| Suricata IDS alarm kaydı | 1 | — |
| Dedektör sinyali | 1 (`suricata_sid_9000001`) | < 24 |
| Olay | 1 | < 24 |
| Tamamlanmış kanıt zinciri | 1 | tamamı |
| Yinelenen olay kimliği | 0 | 0 |
| Canlı kaynaklı kayıt | 0 | 0 |
| İkinci gönderim | kopya, eklenen 0 | kopya |

Sayaçlar bilinçli olarak ayrıdır: **24 kayıt ≠ 24 alarm ≠ 24 olay.**

Doğrulanan diğer davranışlar:
- **Kopya önleme:** PCAP SHA-256 ile motor sürümleri birlikte anahtar olarak kullanılır. Yalnız Suricata'nın işlediği bir koşu, sonraki bir Zeek koşusunu gizlemez.
- **Zaman damgaları:** Olay kimlikleri koşu başına deterministiktir; zaman damgaları normalize edilir.
- **Kalıcılık:** Yeniden başlatmada koşular bir kez yüklenir; mevcut olay durumu korunur.

## 6. Kanıt ve korelasyon

Kanıt zinciri şu sırayı izler: PCAP (SHA-256) → koşu manifestosu → motor logu (`log:satır`) → kayıt SHA-256 → sinyal → olay → audit.

- `incident_evidence` artık her koşunun platformunu ve `cross_engine_flows` bilgisini döner. Bu alan, aynı koşu ve aynı Community ID için diğer motorun kayıtlarını içerir. Bu kayıtlar ek alarm değildir; akışı doğrular.
- Orbital `flow_links`, aynı akışın iki motorda görüldüğünü gösterir; kayıtlar ayrı tutulur.
- Kaynak ve sensör güveni: Suricata ve Zeek 9.0.2 kayıtları kendi sensör kimlikleriyle ilişkilendirilir. 9.0.1 referans kayıtları kendi kimliğinde kalır.

## 7. RAM / disk

| Kalem | Değer |
|---|---|
| Koşudan önce boş RAM | 7,26 GiB (5,5 GiB kapısının üstünde) |
| Koşudan sonra boş RAM | 6,04 GiB; dağıtım durduruldu |
| Motor başına bellek sınırı | 512 MiB (Suricata: Job Object; Zeek: cgroup v2, swap 0) |
| Birleşik koşu süresi | 2,47 sn |
| WSL dağıtımı (`ext4.vhdx`) | ≈ 650 MB, korunuyor |
| Blob önbelleği | 165,7 MB |
| Faz 4A kanıt klasörü | 12 KB |

RAM güvenlik kapıları (`HOST_RESERVE` 2 GiB, `COMMIT_RESERVE` 1 GiB, Zeek için 5,5 GiB) değiştirilmedi. Faz 3C'de her iki motorun tepe bellek kullanımı ölçülmüştü; bu koşunun manifestosunda tepe bellek alanı yok, bu yüzden burada yeni bir tepe değeri iddia edilmiyor.

## 8. Tek yakalama hattı tasarımı

Bu bölümde yalnız tasarım ve tüketici tarafı vardır. **Canlı yakalama uygulanmadı ve diske PCAP yazılmadı; ayrı ve açık onay gerektirir.**

```
Npcap + dumpcap (tek, doğrulanmış adaptör, BPF)
   └─ ring buffer: chunk-NNNNNN.pcap  →  kapandıktan sonra atomik chunk-NNNNNN.pcap.done {sha256, bytes, seq}
         └─ capture_spool.ready_chunks()  (işaretsiz = yazılıyor, okunmaz; hash/boyut uyuşmazlığı = karantina)
               └─ capture_spool.distribute() → ids_engines.analyze_offline() → Suricata + Zeek → SOC store
                     └─ enforce_quota(): yalnız analiz edilmiş en eski parçalar silinir
```

| Konu | Karar |
|---|---|
| Onay sınırı | Kullanıcı adaptörü, süreyi ve kapsamı açıkça onaylar. Onay süreli olur ve audit kaydına yazılır. Varsayılan durum kapalıdır. |
| Adaptör doğrulama | Npcap adaptör listesinden tek bir GUID seçilir. Sanal, VPN ve WSL adaptörleri reddedilir. Monitor modu kullanılmaz. |
| Rotasyon ve tamamlanma işareti | dumpcap `-b duration:60 -b filesize:16384 -b files:N`. İşaret dosyası yalnız parça kapandıktan sonra atomik olarak yazılır. |
| Hash denetimi | İşaretteki SHA-256 ve boyut yeniden hesaplanır. Uyuşmazlıkta parça karantinaya alınır ve analiz edilmez (test edildi). |
| Motorlar arası kopya önleme | Anahtar PCAP SHA-256 ve motor sürümleridir. Aynı parça iki kez işlenmez (test edildi). |
| Bir motorun hata vermesi | Diğer motor sonuç yayımlar. Zeek başarısızsa sonraki gönderimde yeniden denenir. Suricata meşgul veya hatalıysa parça yeniden deneme için bekler (test edildi). |
| Disk kotası ve saklama | Bayt kotası uygulanır; önce analiz edilmiş en eski parçalar silinir, analiz edilmemiş parça asla silinmez (test edildi). Saklama süresi yapılandırılabilir. |
| Gizlilik ve veri azaltma | Snaplen sınırı, BPF ile kapsam daraltma ve parçalar için kısa saklama. Analizden sonra yalnız loglar ve hash'ler tutulur. Alarm örneklerinde uç noktalar maskelenir. |
| RAM/CPU bütçesi | Motor başına 512 MiB ve 1 CPU. Kapılardan biri ihlal edilirse yakalama durur. Aynı anda tek analiz çalışır (`engine_busy`). |
| Güvenli durdurma | dumpcap'e kapanma sinyali gönderilir; yarım parça işaretsiz kalır ve okunmaz. Kuyruktaki parçalar bitirilir, ardından dağıtım `wsl --terminate` ile durdurulur. |

Kod ve test: `deploy/professional-live/capture_spool.py` ve `test_capture_spool.py` (4 test, yalnız lab fikstürü). Testler şunları kapsar: işaretsiz parça okunmaz; hash, boyut veya işaret bozuksa parça karantinaya alınır; kopya önlenir; Zeek hata verirken Suricata yayımlar; meşgul motorda parça yeniden deneme için korunur; kota yalnız analiz edilmiş parçaları siler; canlı kaynak reddedilir.

## 9. Kalan canlı engeller

1. Canlı yakalama için ayrı ve açık kullanıcı onayı; onay kaydı ve süresi.
2. Npcap kurulumu ve lisans değerlendirmesi. dumpcap üreticisinin yazılması ve doğrulanması (bu görevde yok).
3. Fiziksel adaptör seçimi; sanal, VPN ve WSL adaptörlerinin reddi için gerçek donanımda test.
4. ET Open deneysel kural seti canlı kullanıma açılmadı; ayrı değerlendirme gerekir.
5. Sürekli çalışmada WSL dağıtımının yaşam döngüsü: kimin başlatıp durduracağı ve Docker Desktop ile çakışma.
6. Paketlenmiş uygulama: `build.py` motor yapılandırmalarını ve fikstürü kopyalayacak şekilde güncellendi, ancak çalıştırılmadı ve ZIP üretilmedi.

## 10. Faz 4B sonraki adımlar

1. dumpcap üreticisi (yalnız onay sonrası), adaptör doğrulama ve onay/audit akışı.
2. `capture_spool` için bir zamanlayıcı ve servis döngüsü, ayrıca saklama süresi politikası.
3. Sensör panelinde spool durumu (kuyruk, karantina, kota).
4. Paketleme provası (`build.py`) ve yeni ZIP; yalnızca açık onayla.
5. Uzun süreli kaynak testi: 30–60 dakikalık çevrimdışı parça akışında RAM, CPU ve disk.

---

## Kalite sonuçları

| Paket | Sonuç |
|---|---|
| professional-live pytest | 296 geçti, 1 atlandı (opt-in gerçek motor testi) |
| Gerçek motor testi (`AGNOBET_REAL_ENGINES=1`) | 2 geçti |
| `test_ids_engines.py` + `test_capture_spool.py` | 25 + 4 |
| Ingest (`not integration`) | 350 geçti, 1 atlandı |
| API / dedektör / korelatör | 198 geçti |
| Vitest | 41 dosya, 631 test geçti |
| TypeScript (`tsc --noEmit`) | temiz |
| ESLint (`--max-warnings=0`) | temiz |
| Ruff F, I, B (yeni dosyalar) | temiz |

## Depo durumu (commit yapılmadı)

- **Sır taraması:** Değişen ve yeni 73 dosyada anahtar, parola veya token yok; kişisel yol ve e-posta yok.
- **Depoya alınmayanlar:** İmaj katmanı, PCAP, VHDX, rootfs veya geçici profil yok. "rootfs" adıyla eşleşen iki dosya yalnızca metindir (manifest JSON ve oluşturma betiği).
- **Değişmeyenler:** Önceki ZIP ve kabul kanıtları değişmedi; `sensors/suricata/*` ve `sensors/zeek/agnobet.zeek` dokunulmadı.
- **Grafik:** `graphify update .` çalıştırıldı.

### Faz 4A ile eklenen veya değişen dosyalar

| Alan | Dosyalar |
|---|---|
| Backend | `ids_engines.py`, `capture_spool.py`, `soc_engine.py`, `server.py`, `native_suricata.py`, `wsl_zeek.py`, `build.py` |
| Backend testleri | `test_ids_engines.py`, `test_capture_spool.py`, `test_soc_engine_and_api.py` |
| Web | `lib/ids-engines.ts`, `lib/incidents.ts`, `lib/orbital.ts`, `components/sensors/ids-engines-panel.tsx`, `sensors-view.tsx`, `incidents/evidence-panel.tsx`, `orbital/orbital-view.tsx`, `detections/detections-view.tsx`, `orbital.css`, i18n (app, detect, incident, orbital; en/tr) |
| Web testleri | `ids-engines-panel.test.tsx`, `orbital.test.ts` |
| Kanıt | `docs/evidence/unified-phase4a/` |
