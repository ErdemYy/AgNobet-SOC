# AĞNÖBET — Full Product Completion · Faz 1: Suricata + Zeek Üretim Entegrasyonu Kurtarma

Tarih: 9 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` (HEAD `105f5c8`) · Commit/push yapılmadı.

**Özet:** Eski `PRODUCTION_IDS_READINESS: BLOCKED` kararının engellerinin çoğu, Docker/WSL içinde PostgreSQL, Redis ve iki motoru birlikte çalıştıran tam laboratuvar mimarisinden kaynaklanıyordu. Windows paketi bugün bu yığını kullanmıyor.

**Önerilen yol, tek yakalama noktası üzerine kurulu:**
- Mevcut, izinli dumpcap yakalaması paket akışını AğNöbet'e verir. AğNöbet bu akışı ayrıca boyut ve süre sınırlı, döndürülen pcap dosyalarına yazar. Bu "halka tampon" Faz 2'de eklenecek; bugün dumpcap yalnız standart çıktıya yazıyor (`capture.py`: `-w -`).
- **Suricata 8.0.8 Windows'ta yerel çalışır** (resmî MSI ve kurulu Npcap). Bu dosyaları sürekli pcap modunda işler.
- **Zeek 9.0.1 ayrı ve kaynak sınırlı bir Linux konteynerinde çalışır.** Aynı dosyaları ağ erişimi olmadan okur.
- Her iki motorun çıktısı, gerçek motor çıktısıyla doğrulanmış mevcut EVE/Zeek sözleşmesinden geçer.

**Bu fazda:**
- Hiçbir şey kurulmadı veya başlatılmadı; hiçbir ayar değiştirilmedi.
- Kod tarafında iki kaynak etiketi açığı kapatıldı.
- İki ayrıştırıcı arasına sözleşme eşitlik testi eklendi.

> **Not:** Görev metni v1.2.3'ü "mevcut teslim adayı" olarak anıyor. Güncel teslim adayı **v1.2.4** (`105f5c8`, `AGNOBET_FINAL_RELEASE_CANDIDATE_TR.md`). İki paket de korunuyor; bu fazda hiçbir paket değiştirilmedi veya yeniden üretilmedi.

**Gerçek motor ve mock/replay ayrımı:** Bu fazda gerçek Suricata veya Zeek **çalıştırılmadı**. "Gerçek motor çıktısı" ifadesi, 14 Kasım 2026'da gerçek Suricata 8.0.8 ve Zeek 9.0.1 konteynerlerinin fikstür PCAP üzerinde ürettiği **kayıtlı** dosyaları (`apps/ingest/tests/data/golden`, `data/runs/596049a4…`) anlatır. Canlı yakalama hiç yapılmadı.

---

## 1. Eski 6 GiB engelinin güncel durumu

| Konu | Eski kayıt (3 Aralık) | Bugün (salt okunur ölçüm) |
|---|---|---|
| Kapının kapsamı | Tam 4M laboratuvarı: Docker Desktop VM + PostgreSQL + Redis + Suricata + Zeek. Başlangıçta ≥6 GiB boş Windows RAM. | Windows paketi PostgreSQL ve Redis kullanmıyor (JSON profil deposu). 6 GiB kapısı önerilen mimari için gerekli değil. |
| Fiziksel RAM | 15,25 GiB | 15,25 GiB, AMD Ryzen 7 7735HS, 8 çekirdek / 16 mantıksal |
| Boş RAM | 1,94–2,34 GiB (o gün) | Ölçüm anında 7,46 GiB. Bu oturum boyunca 2,9–7,5 GiB arasında değişti (ör. başka bir işin `rustc` derlemesi ~2,2 GiB tuttu). |
| Commit | 21,4 / 25,6 GiB kullanılıyordu | Boş 14,9 / 26,25 GiB |

**Karar:** 6 GiB kapısı **eski mimariye özgü**. Ondan bağımsız olarak, RAM bu makinede değişken ve gerçek risk.

Önerilen bütçe (ölçülerek doğrulanacak tahminler):
- **Yerel Suricata:** ~0,2–0,5 GiB.
- **Zeek konteyneri:** 512 MiB sınırlı. Docker Desktop VM'i açık olduğu sürece ek ~1,2–2,4 GiB getirir. 3 Aralık ölçümü: `vmmemWSL` private ~2,41 GiB; Docker Desktop süreçleri ~0,7 GiB.
- Mevcut AğNöbet kapıları (`HOST_RESERVE` 2 GiB, `COMMIT_RESERVE` 1 GiB) **düşürülmeden** korunur. Motorlar da bu kapıların arkasında başlatılır ve durdurulur.

## 2. Disk ve Docker/WSL engelleri

| Konu | Bulgu |
|---|---|
| Disk | C: 116,2 GiB boş / 475,8 GiB (NTFS). Docker `docker_data.vhdx` 39,27 GiB, `ext4.vhdx` 0,09 GiB. |
| Kota | `fsutil quota query C:` yönetici ister ("Erişim engellendi"). Oturum yönetici değil. Eski `REAL_QUOTA_ACCEPTED = FALSE` geçerli: Docker Desktop overlayfs üzerinde çekirdek düzeyinde byte/inode kotası kanıtlanamadı. |
| WSL | WSL 3.0.5.0, çekirdek 6.18.58.1. Tek dağıtım `docker-desktop` (Stopped). Ayrı bir Linux dağıtımı yok. `.wslconfig` yok, yani VM sınırı varsayılan: host RAM'inin %50'si ≈ 7,6 GiB ([wsl-config](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)). |
| Docker | İstemci 29.9.3; Docker Desktop **kapalı** (named pipe yok). Bugün imaj listesi okunamadı. 3 Aralık envanterinde yerel olarak `agnobet-suricata:8.0.8-v1qa` ve `agnobet-zeek:9.0.1-r7-ubuntu-minimal` vardı. |
| Guest UID | 14 Kasım'daki gerçek koşu: Suricata uid 998:998, Zeek 65534:65534. `--read-only --cap-drop ALL --no-new-privileges --network none` ile sorunsuz çalıştı (`phase-1-telemetry.md`). |
| AFET360 | Docker Desktop'u paylaşıyor (`afet360-eq-runtime-postgis` konteyneri; 3 Aralık'ta Docker başlangıcıyla otomatik başladığı kaydedildi). Bugün çalışan AFET360 süreci yok. Tüm WSL2 dağıtımları **tek bir VM'i paylaşır**; `.wslconfig` sınırı AFET360'ı da etkiler. |

**Önerilen disk çözümü:** Çekirdek kotası bu platformda kanıtlanamıyor. Önerilen, uygulama düzeyinde zorlanan ve test edilebilir bir bütçe:
- Halka tamponunun dosya sayısı ve boyutu sabit; işlenen pcap'ler silinir.
- `eve.json` ve Zeek logları boyuta göre döndürülür.
- AğNöbet toplam byte'ı ölçer; sınır aşılırsa yakalamayı durdurur. Bu, mevcut `DISK_RESERVE` 512 MiB kapısına benzer.

Bu bir **politika değişikliğidir** (eski hard-quota şartının yerine geçer) ve kullanıcı onayı gerektirir (§9).

## 3. Suricata için en uygun çalışma yöntemi

**Seçim: B — yerel Windows Suricata 8.0.8**, `-r <halka-tampon-dizini> --pcap-file-continuous --pcap-file-delete` ile.

- **Resmî destek:** [İndirme sayfası](https://suricata.io/download/) 8.0.8'i güncel kararlı sürüm olarak listeliyor (29 Ekim 2026, güvenlik sürümü). Windows kurulum dosyası `Suricata-8.0.8-1-64bit.msi`. [Windows belgesi](https://docs.suricata.io/en/latest/install/windows.html), son kullanıcılara bu kurulum dosyasını öneriyor. Aynı belgeye göre Npcap canlı yakalama için gerekli, yalnız pcap işlemek için gerekmiyor.
- **Sürekli pcap modu:** [Komut satırı](https://docs.suricata.io/en/latest/command-line-options.html) ve [PCAP dosya okuma](https://docs.suricata.io/en/latest/capture-hardware/pcap-file.html) belgelerine göre:
  - `-r` bir dizin verildiğinde dosyaları değişiklik zamanına göre işler ve akış durumunu dosyalar arasında korur.
  - `--pcap-file-continuous` yeni dosyaları beklemeye devam eder.
  - `--pcap-file-delete` işlenen dosyayı siler.
  - `delay` ayarı yarım yazılmış dosyayı okumayı önler.
- **Neden doğrudan `-i` canlı yakalama değil?**
  - AğNöbet zaten izinli, bağdaştırıcı sınırlı, süreli bir dumpcap yakalaması yapıyor (`capture.py`). Bu yakalama bugün paketleri standart çıktıdan okuyor; halka tampon dosyaları aynı akıştan yazılacak (Faz 2). Tek yakalama noktası, izin ve kapsam kontrolünü tek yerde tutar.
  - Suricata ve Zeek aynı paketleri görür.
  - İki yakalayıcının çift kayıt üretmesi önlenir.
  - Suricata ağ arayüzüne hiç dokunmaz.
- **Gecikme:** dumpcap dosya döndürme aralığı + `delay`. 10–30 s dosya aralığıyla yakın gerçek zamanlıdır; tam satır içi (inline) gerçek zamanlı değildir.
- **Kaynak sınırı:** Suricata, dumpcap gibi başlatıcının Job Object'ine bağlanır (mevcut `windows_job.bind_launcher`). Kaynak kapısı aşılırsa durdurulur.
- **Npcap:** 1.10.7 kurulu, `AdminOnly=0`. **Npcap pakete konamaz:** lisansı kişisel kullanımda ücretsiz, ticari kullanım ve yeniden dağıtımda ücretli ([Zeek kaynak derleme belgesi](https://docs.zeek.org/en/current/building-from-source.html)). Kullanıcının kurulu Npcap'i kullanılır.

Değerlendirilen alternatifler:
- **A (Docker/WSL Suricata):** Docker Desktop VM'i Windows Wi-Fi paketlerini doğrudan göremez (NAT varsayılan). [WSL ağ belgesi](https://learn.microsoft.com/en-us/windows/wsl/networking) mirrored modda ham paket yakalamayı belgelemiyor. Pcap dosyasıyla çalışır, ama yerel MSI'a göre ek VM RAM'i ve AFET360 ile paylaşılan bir daemon getirir.
- **C:** Suricata için gereksiz; yerel çözüm daha hafif.

## 4. Zeek için en uygun çalışma yöntemi

**Seçim: C — ayrı ve kaynak sınırlı Linux konteyneri.** Zeek 9.0.1, aynı halka tampon dosyalarını dosya başına `zeek -r` ile işler.

- **Yerel Windows neden değil?** [Resmî belge](https://docs.zeek.org/en/current/building-from-source.html) şunları söylüyor:
  - Windows desteği deneysel ("Windows support is experimental"); hazır ikili paket yok.
  - Derleme Visual Studio 2019 Build Tools ile yapılıyor; depoyu klonlamak için Windows Geliştirici Modu gerekiyor.
  - Varsayılan libpcap ile Windows'ta yakalama desteklenmiyor; Npcap SDK'ya bağlanmak gerekiyor.
  - Bunlar sistem değişikliği ve büyük indirme demek. Kararlılık da garanti değil.
- **Zeek'te sürüm durumu:** [Belge](https://docs.zeek.org/) güncel sürümü 9.0.1 gösteriyor. 9.0 bir LTS sürümü ve yeni NTP logları getiriyor; bu loglar sözleşmede "atlanan" olarak sayılıyor (yeni test, §8). Proje 9.0.1'e sabitli.
- **Konteyner sınırları:** 14 Kasım'da gerçekten çalışan kilitli profil korunur:
  - `--network none --read-only --cap-drop ALL --no-new-privileges`
  - `--memory 512m --cpus 1 --pids-limit 64`
  - girdi salt okunur, yazma yalnız `/output`
  - imaj yerelde sabit, `pull` kapalı
- **Sınırlama:** dosya başına işleme, dosya sınırını geçen bağlantıları böler. Zeek'te Suricata'nın `--pcap-file-continuous` modunun karşılığı yok. Etkisi, daha uzun döndürme aralığıyla (ör. 60 s) azaltılabilir. Kalan bölünme community-id korelasyonuyla görünür kalır.
- **Alternatif:** ayrı bir hafif WSL dağıtımı (Docker Desktop olmadan). Daha az RAM kullanır, ancak aynı WSL VM'ini AFET360'ın Docker'ıyla paylaşır ve dağıtım kurulumu gerektirir. İkinci tercih.

## 5. AFET360 ile güvenli izolasyon planı

1. **Yerel Suricata Docker'a hiç dokunmaz.** AFET360 ile ortak bileşeni yok.
2. **Zeek konteyneri:**
   - Ayrı Compose projesi ve etiketi (`org.agnobet.engine=zeek`).
   - `--network none`, yani hiçbir Docker ağına (AFET360'ınkiler dahil) bağlı değil.
   - Volume yok; yalnız AğNöbet profil dizinine bind mount.
   - Adla değil, etiketle sahiplik kontrolü yapılır. AğNöbet yalnız kendi etiketli konteynerini durdurur ve siler (mevcut `docker_sequential` sahiplik ve lease mantığı).
3. **Docker Desktop'u başlatmak** AFET360 konteynerini de otomatik başlatabilir (3 Aralık'ta gözlendi). Bu yüzden Zeek motoru yalnız kullanıcı açıkça istediğinde açılır, AğNöbet başlarken otomatik açılmaz.
4. **`.wslconfig` bellek sınırı** (ör. `memory=3GB`) tüm WSL2 dağıtımlarını, dolayısıyla AFET360'ı da etkiler. Ancak kullanıcı onayıyla ve AFET360'ın ihtiyacı değerlendirilerek ayarlanmalı. Bu fazda dokunulmadı.
5. Mevcut RAM kapıları motor başlamadan önce ve çalışırken uygulanır. Kapı aşılırsa yalnız AğNöbet'in kendi motorları durdurulur, başka projelerin süreçlerine dokunulmaz.

## 6. Gerekli indirmeler ve yaklaşık disk/RAM maliyetleri

| Bileşen | İndirme | Disk | RAM (çalışırken) | Not |
|---|---|---|---|---|
| Suricata 8.0.8 MSI | Resmî MSI ([suricata.io/download](https://suricata.io/download/)) | ~0,1–0,2 GiB kurulum *(tahmin)* | ~0,2–0,5 GiB *(tahmin; kural setine bağlı, ölçülecek)* | Yönetici (UAC) kurulumu ister |
| Kural seti | Başlangıçta yalnız AğNöbet yerel kuralları (indirme yok). ET Open isteğe bağlı. | ET Open ~50–100 MiB *(tahmin)* | ET Open ile bellek belirgin artar *(ölçülecek)* | ET Open lisansı ve internet erişimi ayrı onay |
| Zeek 9.0.1 | 3 Aralık'ta yerel imaj vardı (`agnobet-zeek:9.0.1-r7-ubuntu-minimal`); bugün Docker kapalı olduğu için doğrulanamadı. Yoksa resmî `zeek/zeek:9.0.1` (digest `sha256:524cb0ce…`). | İmaj ~1–2 GiB *(tahmin)* | Konteyner ≤512 MiB + Docker Desktop VM ~1,2–2,4 GiB | Docker Desktop'un açık olması gerekir |
| Halka tampon + loglar | — | Uygulama bütçesi ör. ≤1 GiB | — | Uygulama düzeyinde zorlanır (§2) |
| Yerel Zeek (önerilmez) | VS2019 Build Tools + Zeek kaynağı + Npcap SDK | Birkaç GiB *(tahmin)* | — | Geliştirici Modu ve deneysel destek |

Tahmini toplam ek bellek:
- **Yalnız Suricata:** ~0,5 GiB.
- **Suricata + Zeek:** ~2–3,5 GiB.

Mevcut 2 GiB host rezervi korunduğunda, Zeek'in açılabilmesi için başlangıçta en az **~5,5 GiB boş RAM** gerekir. Bu oturumda bu değer her zaman sağlanmadı.

## 7. Uygulanabilir kod düzeltmeleri (bu fazda yapıldı, geri alınabilir)

1. **Çevrimdışı normalizer canlı etiket üretemez** (`apps/ingest/src/agnobet_ingest/normalize.py`):
   - Sorun: `NormalizeContext` her olayı çevrimdışı sensör kimliği ve `<motor>-offline` üreticisiyle damgalıyor, ama `origin` alanını doğrulamıyordu. `LIVE_CAPTURE` veya `EXTERNAL_FEED` verilirse, oynatılan paketler canlı trafik gibi etiketlenirdi.
   - Mevcut çağıranlar (`pipeline`, `sequential`) bunu zaten önlüyordu; koruma artık normalizer'ın kendisinde de var: `OFFLINE_ORIGINS = {lab_simulation, pcap_replay}`, aksi halde `ValueError`.
   - Gelecekteki canlı hat bu fonksiyonu yanlışlıkla kullanırsa sessizce yanlış etiketleme olmaz.
2. **Windows çalışma zamanı kanıt manifesti canlı etiket taşıyamaz** (`deploy/professional-live/soc_engine.py`):
   - Sorun: `_parse_run_events`, `origin` alanını manifestten doğrulamadan alıyordu. `live`, `lab_live` veya `offline_replay` yazan bir manifest, çevrimdışı Suricata/Zeek kayıtlarını `LIVE_ORIGINS` kümesine sokup canlı sayaçlara karıştırabilirdi.
   - Artık yalnız `EVIDENCE_ORIGINS = (lab_simulation, pcap_replay)` kabul ediliyor. Diğer manifest hatalarında olduğu gibi (ör. bozuk JSON) başlangıç kapalı başarısız oluyor.
   - Depodaki ve v1.2.4 paketindeki tüm kanıt manifestleri `lab_simulation`; bu yüzden mevcut davranış değişmiyor (doğrulandı).

**İncelenen, düzeltilmesi bu fazda gerekmeyen riskler** (canlı hat tasarımında ele alınmalı):
- **Dosya döndürmede çift kayıt:** Ingest olay kimliği `run_id|motor|log dosyası adı|satır SHA-256`. Canlı bir `eve.json` döndürülürse (`eve.json` → `eve.json.1`), dosyayı yeniden okuyan bir izleyici aynı satıra farklı kimlik verir. Canlı izleyici dosya adını kimliğe katmamalı; okuma konumunu döndürmeye dayanıklı biçimde (inode/offset veya kayıt özeti penceresi) tutmalı. Bugünkü çevrimdışı hatta risk yok: her koşu dosyayı bir kez okuyor.
- **Uydurulmuş varsayılanlar:** Çalışma zamanı ayrıştırıcısı, eksik `proto` için `tcp`, eksik IP için `0.0.0.0` yazıyor; ingest normalizer'ı ise bu kayıtları reddediyor. Paketlenmiş kanıtta etkisi yok (kayıtlar tam). Canlı hatta, değer uydurmamak için tek ortak normalizer (`agnobet_ingest.normalize`) kullanılmalı.
- **İki motor aynı akışı gördüğünde:** kayıtlar ayrı kalıyor (farklı sensör kimlikleri ve olay kimlikleri), ortak anahtar community-id. Birleştirme korelasyon katmanında yapılmalı, olay düzeyinde yapılmamalı (yeni test kilitliyor).
- **mTLS sensör girişi** (`sensor_inbox.py`) bilinçli olarak yalnız `lab_simulation` kabul ediyor. Canlı uzak sensör için ayrı ve onaylı bir kabul modu gerekecek.

## 8. Test sonuçları

| Paket | Sonuç | Kapsam |
|---|---|---|
| Windows çalışma zamanı (`deploy/professional-live`) | **212/212 PASS** | Yeni `test_evidence_origin.py` (10 test) dahil |
| Ingest birim (`apps/ingest`, `-m "not integration"`) | **350 PASS, 1 skip** | 3 yeni test dahil; 50 entegrasyon testi seçilmedi |
| API birim (`apps/api`, `-m "not integration"`) | **87/87 PASS** | 182 entegrasyon testi (sensör bağlantısı ve mTLS inbox dahil) PostgreSQL/Redis gerektiriyor, **çalıştırılmadı** (Docker kapalı; başlatmak bu fazın sınırları dışında) |
| Schema / detector / correlator birim | **156/156 PASS** | — |
| Frontend: sensör, telemetri, tespit, olay, sağlık, Windows canlı | **282/282 PASS** (19 dosya) | — |
| `ruff`, `mypy` (değişen ingest dosyası) | PASS | — |

**Yeni testler:**
- `test_offline_normaliser_refuses_live_or_external_labels` (2 parametre).
- `test_engines_seeing_the_same_flow_stay_separate_records`: Suricata ve Zeek aynı 6 akış için ortak community-id taşıyor; ama olay kimlikleri, sensör kimlikleri ve motor alanları ayrı.
- `test_zeek_9_streams_outside_the_contract_are_skipped_not_rejected`: Zeek 9.0'ın `ntp.log` akışı reddedilmeyip atlanıyor; diğer olay kimlikleri değişmiyor.
- `test_evidence_run_with_a_non_offline_origin_is_refused` (6 parametre) ve `test_offline_evidence_keeps_its_offline_label` (3 parametre).
- `test_runtime_parser_matches_the_ingest_contract_on_real_engine_output`: kayıtlı gerçek Suricata 8.0.8 / Zeek 9.0.1 koşusunda Windows çalışma zamanı ve ingest ayrıştırıcıları **24/24 kayıtta** aynı satır SHA-256 değerlerini, aynı tür sayılarını, aynı 6 akış community-id'sini ve aynı `lab_simulation` etiketini veriyor.

**Gerçek ve mock ayrımı:**

| Test türü | Ne kullanıldı |
|---|---|
| Golden / eşitlik testleri | 14 Kasım'daki gerçek motor koşusunun kayıtlı çıktısı |
| Kenar durum testleri | Sentetik JSON satırları |
| Gerçek motor testleri (`test_ingest_real_engines.py`) | Docker gerektiriyor, bu fazda çalıştırılmadı |

Bu fazda **hiçbir motor çalıştırılmadı** ve **hiçbir ağ yakalaması yapılmadı**.

## 9. Gerçek motorları çalıştırmak için gereken kullanıcı onayları

1. **Suricata 8.0.8 MSI kurulumu.** Yönetici (UAC) ister; bir sistem yazılımı kurulumudur.
2. **Kural seti seçimi.** Yalnız AğNöbet yerel kuralları (önerilen ilk adım) veya ET Open (indirme, lisans ve internet erişimi).
3. **Docker Desktop'u başlatma** (Zeek için). AFET360 konteynerini de otomatik başlatabilir.
4. **İsteğe bağlı `.wslconfig` bellek sınırı.** Tüm WSL2 dağıtımlarını ve AFET360'ı etkiler.
5. **Disk politikası.** Kanıtlanamayan çekirdek hard-quota şartının yerine uygulama düzeyinde zorlanan byte bütçesinin kabulü (`REAL_QUOTA_ACCEPTED` kararının yerine geçer).
6. **Canlı yakalama izni.** Mevcut, oturum başına ve bağdaştırıcı sınırlı. Bilgisayar kafe gibi paylaşılan bir ağda fiziksel yakalama yapılmamalı.
7. **Npcap lisansı.** Ticari veya kurumsal kullanımda ücretli Npcap lisansı gerekir.

## 10. Sonraki somut uygulama adımı

**Faz 2 — Yerel Suricata'nın çevrimdışı doğrulaması** (yalnız onay 1 ve 2'nin "yerel kurallar" seçeneği gerekir; ağ yakalaması yok):

1. Kullanıcı Suricata 8.0.8 MSI'ını kurar (UAC). AğNöbet yalnız sürümü ve SHA-256'yı doğrular.
2. Fikstür PCAP `agnobet-ingest fixture` ile byte'ı byte'ına aynı biçimde üretilir (SHA-256 `4ee8ebdd…6cf88c`).
3. `suricata.exe -r <fikstür> -l <geçici dizin>` yerel kurallarla, Job Object içinde, bellek kapısı arkasında çalıştırılır. Ardından:
   - üretilen `eve.json`, mevcut normalizer'dan geçirilir;
   - konteynerdeki 14 Kasım koşusuyla karşılaştırılır: 13 kayıt, `sid 9000001` alarmı, 6 community-id;
   - yeni eşitlik testine "yerel Windows Suricata" olarak eklenir.
4. Yakalama akışından boyut ve süre sınırlı, döndürülen pcap dosyaları yazan halka tampon eklenir. Testi sentetik akışla yapılır; ağ yakalaması gerekmez. Ardından Suricata, sentetik pcap dosyalarının bir dizine bırakıldığı bir testte `--pcap-file-continuous` modunda denenir.
5. Döndürmeye dayanıklı bir EVE izleyicisi yazılır: kimlik dosya adından bağımsız, kaynak etiketi girdiden türetilir:
   - fiziksel izinli yakalama → `live`
   - sanal lab → `lab_live`
   - sabit kayıt → `offline_replay`
6. Suricata dedektörü başlangıçta `shadow_ready` olur. Ayrı doğrulama olmadan `liveAlert` yetkisi verilmez.

Zeek konteyneri (onay 3 ve 5) bundan sonraki adımdır.

---

**Kaynaklar (resmî):**
- [Suricata indirme](https://suricata.io/download/) · [Suricata 8.0.8 duyurusu](https://suricata.io/2026/10/29/suricata-8-0-8-released/)
- [Suricata Windows](https://docs.suricata.io/en/latest/install/windows.html) · [Komut satırı seçenekleri](https://docs.suricata.io/en/latest/command-line-options.html) · [PCAP dosya okuma](https://docs.suricata.io/en/latest/capture-hardware/pcap-file.html)
- [Zeek kaynaktan derleme (Windows)](https://docs.zeek.org/en/current/building-from-source.html) · [Zeek belgeleri](https://docs.zeek.org/) · [Zeek 9.0.0 LTS duyurusu](https://community.zeek.org/t/zeek-lts-release-v9-0-0/8070)
- [WSL ağ](https://learn.microsoft.com/en-us/windows/wsl/networking) · [WSL yapılandırması](https://learn.microsoft.com/en-us/windows/wsl/wsl-config)

**Önceki raporlar:**
- `V1_PHASE_4MA32_REAL_PILOT_DECISION.md`, `V1_PHASE_4MA32R_READONLY_ENVIRONMENT_AUDIT.md`
- `V1_QUOTA_CAPABILITY_AND_GAPS.md`, `V1_DOCKER_INVENTORY_RECONCILIATION.md`
- `V1_PHASE_4MA_REAL_ENGINE_READINESS.md`, `phase-1-telemetry.md`
- `AGNOBET_PRODUCT_COMPLETION_TRACKER_TR.md`
