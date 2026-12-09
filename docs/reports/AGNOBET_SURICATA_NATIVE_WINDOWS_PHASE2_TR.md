# AĞNÖBET — Full IDS Recovery · Faz 2: Yerel Windows Suricata Kurulumu ve Çevrimdışı Motor Kabulü

Tarih: 9 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` (HEAD `105f5c8`) · Commit/push yapılmadı.
Kanıtlar: `docs/evidence/suricata-native-phase2/` (yerel kullanıcı yolları `%USERPROFILE%` ile maskelendi).

## Özet

| Kontrol | Durum | Kanıt |
|---|---|---|
| Resmî MSI ve imza doğrulaması | **PASS** | Authenticode `Valid`, yayıncı OISF; SHA-256 kaydedildi |
| Resmî checksum ile karşılaştırma | **NOT VERIFIED** | OISF, Windows MSI için checksum veya PGP imzası yayımlamıyor |
| Kurulum (sistem yan etkisi yok) | **PASS** | Yeni servis, sürücü, bağdaştırıcı ve güvenlik duvarı kuralı yok (önce/sonra karşılaştırması) |
| Gerçek ikili doğrulaması | **PASS** | `Suricata version 8.0.8 RELEASE`, Npcap desteği var, WinDivert kapalı |
| Fikstür PCAP üzerinde çevrimdışı motor | **PASS** | Çıkış 0, 0,6 s, 13 EVE kaydı |
| 14 Kasım referansıyla karşılaştırma | **PASS** | 13/13 kayıt eşleşiyor, 1 alarm (SID 9000001), 6 ortak community-id |
| Ingest sözleşmesi | **PASS** | 13/13 kayıt normalize ediliyor, ret yok |
| Alarm / incident / evidence zinciri | **PASS** | Tek sinyal, tek incident, iki koşu da kanıtta |
| Aynı PCAP'in yeniden analizinde tekilleştirme | **FAIL → düzeltildi → PASS** | Önce çift sinyal oluşuyordu; düzeltmeden sonra yok |
| Kaynak etiketleri (canlı sayılmıyor) | **PASS** | Tüm olaylar `lab_simulation`, canlı kaynak 0 |
| Temiz durdurma | **PASS** | Çalışan `suricata.exe` yok; Job Object kill-on-close |
| Yapılandırma uyarısı (`vars` override) | **FAIL (bilinen, düzeltme önerildi)** | §4.3; mevcut sabitlenmiş dosyaya dokunulmadı |
| Canlı fiziksel ağ tespiti | **NOT VERIFIED** (bilinçli olarak yapılmadı) | Kapsam dışı; hiçbir ağ yakalaması yapılmadı |

**Kısa sonuç:** AğNöbet'in gerçek Suricata 8.0.8 Windows motoruyla **çevrimdışı** analizi uçtan uca doğrulandı. Bu, **canlı fiziksel ağ saldırı tespiti kabulü değildir.**

---

## 1. Kurulan sürüm

- **Suricata IDS/IPS 8.0.8-1-64bit** (ProductCode `{42AB4288-8940-4B7D-97E2-75901A1D188F}`, Manufacturer: Open Information Security Foundation).
- `suricata.exe -V`: `This is Suricata version 8.0.8 RELEASE`.
- Derleme bilgisi (`build-info.txt`):
  - Npcap desteği: **yes**
  - WinDivert: **no**
  - Rust, Lua, JA3/JA4, PCRE JIT: var
  - GCC 16.1.0, `_FORTIFY_SOURCE=2`, stack protector
- `suricata.exe` SHA-256: `5afc463e0e4f11634a2a1ed100d79e908506902e49f1f3633b5ce0d6b42a6672`. Bu çalıştırılabilir dosya ayrıca imzalı değil; imza MSI'da. Bu yüzden ikili, adaptörde (`native_suricata.EXPECTED_EXE_SHA256`) hash ile sabitlendi.

## 2. İndirilen MSI doğrulaması

| Alan | Değer |
|---|---|
| Kaynak sayfa | [suricata.io/download](https://suricata.io/download/): "Suricata (Stable) version 8.0.8", 29 Ekim 2026 |
| URL | `https://www.openinfosecfoundation.org/download/windows/Suricata-8.0.8-1-64bit.msi` (HTTPS, TLS ≥1.2, HTTP 200) |
| Boyut | 37.081.088 byte (dizin listesinde "35M") |
| SHA-256 | `7c6b302e51a166c5b87b383ff2550406bc72faba9d690bd3a0532869a95dd084` |
| Authenticode | **Valid**, "Signature verified." |
| İmzalayan | `CN=Open Information Security Foundation Inc., O=Open Information Security Foundation Inc., L=Boston, C=US` |
| Sertifika veren | `CN=Certum Code Signing 2021 CA, O=Asseco Data Systems S.A., C=PL` |
| Sertifika geçerliliği | 15.09.2026 – 18.12.2027, parmak izi `1CC0A04E667EB4C1C23AABD304F1F7D54A017D38` |
| Zaman damgası | `CN=Certum Timestamp 2026` |
| Resmî checksum | **Yayımlanmıyor.** Ne indirme sayfasında ne [dosya dizininde](https://www.openinfosecfoundation.org/download/windows/) bir `.sha256`, `.asc` veya `.sig` var. PGP imzası yalnız kaynak arşivi (`suricata-8.0.8.tar.gz.sig`) için var. |

**Kurulumdan önce MSI içeriği salt okunur incelendi** (`msi-tables.txt`):
- `ServiceInstall`, `ServiceControl` ve `Environment` tabloları **yok**: servis kurulmuyor, PATH'e dokunulmuyor.
- Tek özel eylem `WixUIPrintEula` (lisans metnini yazdırma düğmesi).
- Dosyalar: 51 dosya. `WinDivert64.sys` ve `WinDivert.dll` yalnız **dosya olarak kopyalanıyor**; sürücü servisi kaydı yok. WinDivert ancak IPS modunda yönetici yetkisiyle açılınca yüklenir; bu ikili WinDivert desteği kapalı derlenmiş.
- Kısayollar: Başlat menüsü ve masaüstü. Registry: `HKLM\Software\Open Information Security Foundation\…` anahtarı.

## 3. Kurulum yolu

- Kurulum dizini: `C:\Program Files\Suricata\` (124,0 MiB). Alt klasörler: `rules\` (yalnız `*-events.rules` dosyaları), `log\`.
- Yöntem: `msiexec /i … /passive /norestart /l*v`, UAC kullanıcı tarafından onaylandı. Çıkış kodu 0. Günlükte "Installation completed successfully".
- **Sistem farkı (önce/sonra):**
  - Yeni servis, yeni sürücü ve yeni ağ bağdaştırıcısı: yok.
  - Güvenlik duvarı kuralı sayısı: 551 → 551.
  - Npcap: Running, değişmedi.
  - Masaüstü kısayolu kullanıcı masaüstünde oluştu.
- **Kaldırma:** "Uygulamalar > Suricata IDS/IPS 8.0.8" veya `msiexec /x {42AB4288-8940-4B7D-97E2-75901A1D188F}`.
- **Önemli çalışma ayrıntısı:** Npcap "WinPcap uyumluluk" modu kapalı kurulu (`WinPcapCompatible=0`). Bu yüzden `wpcap.dll`, `System32` yerine `C:\Windows\System32\Npcap\` içinde.
  - Suricata ilk çalıştırmada `0xC0000135` (DLL bulunamadı) ile kapandı.
  - Çözüm: sistem PATH'i **değiştirilmedi**; yalnız Suricata alt sürecinin ortamına bu klasör eklendi (`native_suricata.engine_env`).

## 4. Gerçek motor test sonuçları

**Girdi:** deterministik AğNöbet lab fikstürü.
- `agnobet_ingest.fixture.write_fixture` ile yeniden üretildi.
- SHA-256 `4ee8ebdd…6cf88c`, 36 paket, 2.536 byte.
- Girdi dosyası değiştirilmedi (testte byte karşılaştırmasıyla doğrulandı).

**Komut** (konteynerdekiyle aynı bayraklar; yalnız `-r`, arayüz yok):
```
suricata.exe -c "C:\Program Files\Suricata\suricata.yaml" --include sensors\suricata\agnobet-overrides.yaml
  -S sensors\suricata\rules\agnobet-fixture.rules --init-errors-fatal --runmode single -r <pcap> -l <geçici dizin>
```

### 4.1 Koşu 1: depodaki sabitlenmiş yapılandırma

| Alan | Değer |
|---|---|
| Çıkış kodu | 0 |
| Süre | 0,615 s |
| Çıktı | `eve.json` 7.807 B, `suricata.log` 2.540 B, toplam 10,3 KiB |
| EVE kayıtları | **13** (flow 6, dns 4, alert 1, http 1, ssh 1) |
| Motor günlüğü | `read 1 file, 36 packets, 2536 bytes` |

### 4.2 EVE alan incelemesi

- **flow:** 6 akış (TCP 80/443/22, UDP 53 IPv4 ve IPv6, ICMP); her biri benzersiz `flow_id`.
- **alert:** 1 kayıt.
  - `signature_id 9000001`, `rev 1`, "AGNOBET FIXTURE canary URI (harmless local test rule)".
  - 10.20.0.10:41000 → 10.20.0.80:80.
- **Kaynak/hedef ilişkisi:** her alert, dns, http ve ssh kaydının `flow_id` değeri bir flow kaydına ait (testle doğrulandı).
- **timestamp:** Windows Suricata **yerel saat diliminde** yazıyor (`2026-01-15T13:00:00.068001+0300`). Konteyner UTC yazıyordu (`10:00:00.068001+0000`). UTC'ye çevrildiğinde aynı an.
  - `agnobet_ingest` normalizer'ı ve Windows çalışma zamanının `_iso_from_ts` fonksiyonu `+0300` biçimini doğru biçimde UTC'ye çeviriyor (Python 3.12.16 ve 3.14.10 ile denendi).
- **flow_id:** Suricata her koşuda yeniden üretiyor; referansla farklı olması beklenen davranış. Tekilleştirme anahtarlarında kullanılmıyor.

### 4.3 Bulunan yapılandırma hatası: `vars` override

Motor günlüğü:
```
Configuration node 'vars' redefined.
E: rule-vars: Variable "TEREDO_PORTS" / "GENEVE_PORTS" / "VXLAN_PORTS" is not defined
```

- **Neden:** `--include` ile yüklenen `agnobet-overrides.yaml` içindeki `vars:` bloğu, stok yapılandırmadaki `vars` düğümünü **bütünüyle değiştiriyor**. Bu yüzden `HTTP_SERVERS` gibi diğer adres grupları ve tüm port grupları (`HTTP_PORTS`, `SSH_PORTS`, tünel portları) siliniyor.
  - Aynı dosya 14 Kasım konteyner koşusunda da kullanıldı; hata Windows'a özgü değil.
- **Bugünkü etkisi:** Fikstür kuralı `any` kullandığı için sonuç değişmiyor.
- **Gerçek trafikteki etkisi:**
  - Teredo, VXLAN ve GENEVE tünelleri çözülmez.
  - `$HTTP_PORTS` veya `$HTTP_SERVERS` kullanan standart kurallar (ör. ET Open) `--init-errors-fatal` altında motoru başlatmaz.
- **Kanıtlanan düzeltme (koşu 2):** stok 8.0.8 adres ve port gruplarını geri ekleyen bir varyant (`agnobet-overrides-fullvars.yaml`, **depo dışında**) ile:
  - `E:` satırı kalmadı.
  - 13/13 kayıt koşu 1 ile birebir aynı (`compare-run2-vs-run1.txt`).
  - Çıkış 0, 0,515 s.
- **Depodaki dosya değiştirilmedi:** `sensors/suricata/agnobet-overrides.yaml`, `scripts/v1_local_acceptance.py` içinde SHA-256 (`a3afd2a8…`) ile sabitlenmiş ve 19.259 paketlik 4M kabul referansına bağlı. Dosyayı değiştirmek önceki kabul kanıtını geçersiz kılar ve yeniden kabul için Docker gerekir. Bu bir **karar maddesidir** (§9).

Diğer uyarılar zararsız:
- `threshold.config` bulunamadı (MSI bu dosyayı dağıtmıyor).
- `setrlimit unavailable` (Windows).
- Stats logger yok.

## 5. Referansla karşılaştırma (14 Kasım konteyner koşusu)

| Ölçüt | Hedef | Windows yerel | Sonuç |
|---|---|---|---|
| EVE kayıt sayısı | 13 | 13 | PASS |
| Kayıt türleri | flow 6, dns 4, alert 1, http 1, ssh 1 | aynı | PASS |
| Test alarmı | 1 (SID 9000001) | 1 (SID 9000001, rev 1) | PASS |
| Ortak akış community-id'leri | 6 | 6, kümeler birebir aynı | PASS |
| Kayıt eşleşmesi (tür + UTC zaman + 5'li + community-id) | 13 | 13/13, ne fazla ne eksik | PASS |
| Run-local alanlar çıkarıldıktan sonra içerik farkı | 0 | 0 kayıt | PASS |
| Flow başlangıç/bitiş anları (UTC) | aynı | aynı | PASS |
| `flow_id` değerleri | — | farklı (beklenen, run-local) | bilgi |
| Zaman damgası biçimi | `+0000` | `+0300` (aynı an) | bilgi |

**Değerler zorla eşitlenmedi.** Karşılaştırmada yalnız run-local alanlar (`flow_id`, `pcap_cnt`, `tx_id`, `host`, `in_iface`, `pkt_src`, `parent_id`) ve zaman damgalarının yazım biçimi dışarıda bırakıldı; zaman damgaları UTC anına çevrilerek karşılaştırıldı (`compare-run1-vs-nov14.txt`).

## 6. AğNöbet ingest entegrasyonu

### 6.1 Yeni adaptör: `deploy/professional-live/native_suricata.py`

- **`locate()`:** MSI'ın varsayılan kurulum yolunu bulur.
- **`verify(exe)`:**
  - SHA-256 sabitlenmiş ikiliyle eşleşmezse `suricata_binary_unverified`.
  - Sürüm 8.0.8 değilse `suricata_version_mismatch`.
- **`analyze(pcap, runs_dir, origin=…, classification=…)`:**
  - **Yalnız `-r`.** Arayüz, servis ve ağ kullanılmaz.
  - **Yalnız çevrimdışı köken:** `EVIDENCE_ORIGINS = (lab_simulation, pcap_replay)`. `live`, `lab_live`, `offline_replay`, `live_capture` veya `external_feed` verilirse `ValueError` ve hiçbir dizin oluşturulmaz.
  - **Kaynak sınırı:** Süreç 512 MiB bellek sınırlı bir **Job Object** içinde çalışır; tutamaç kapanınca kalan her şey öldürülür (kill-on-close). Zaman aşımı 120 s; EVE dosyası en fazla 16 MiB olabilir.
  - **Çıktı doğrulaması:** EVE'nin her satırı geçerli JSON olmalı ve `event_type` içermeli.
  - **Başarısız analiz manifest yayımlamaz**, yani SOC yarım bir koşuyu hiç yüklemez. Manifest en son ve atomik (`os.replace`) yazılır.
  - **Manifest:**
    - `engines.suricata.platform = "windows-native"`
    - `binary_sha256`, `version`, `exit_code`, `duration_s`, `log_files`
    - `engines.zeek.status = "not_run"`
    - `ruleset = agnobet-local-fixture-v1@sha256:502d69d60071`
  - **Yerleşim:** Çıktı, kayıtlı konteyner koşularıyla aynı (`<runs>/<hex>/manifest.json` + `suricata/eve.json`). Bu sayede `soc_engine._parse_run_events` onu değiştirmeden okuyor.
- Adaptör henüz sunucu uç noktalarına veya arayüze **bağlanmadı** ve paketleme (`build.py`) değişmedi. Mevcut ZIP'ler etkilenmedi.

### 6.2 `soc_engine.py` düzeltmeleri (geri alınabilir)

1. **Yeniden analizde alarm tekilleştirmesi.**
   - Önceki durum (deneyle bulundu): aynı PCAP, kayıtlı konteyner koşusu ve Windows koşusu olarak iki kez yüklenince ikinci bir `suricata_sid_9000001` sinyali oluşuyor ve ilgili incident'ın sinyal sayısı 1'den 2'ye çıkıyordu (`store_probe` çıktısı).
   - Düzeltme: alarmlar paketin anlattığına göre gruplanıyor: köken, PCAP SHA-256, SID, UTC an, 5'li. En erken analiz sinyalin kimliği oluyor, diğer analizler aynı sinyale kanıt olarak ekleniyor.
   - Tek koşulu veride sinyal kimlikleri değişmiyor (testle kilitlendi).
   - Düzeltmeden sonra: 8 sinyal, 1 SID sinyali, incident değişikliği yok (`store-probe-after-dedup.txt`).
2. **Çalışmamış motora sürüm uydurulmuyor.** Manifest `zeek.status = not_run` diyorsa `zeek_version` artık `null`; önceden sabit "9.0.1" yazılıyordu. Arayüz tipi zaten `string | null`. Eski manifestler, sürüm alanı yoksa ve durum `succeeded` ise eskisi gibi 8.0.8 / 9.0.1 alıyor.

### 6.3 Doğrulanan zincir (gerçek motor testi)

- **Sensör kimliği ve kaynak güveni:**
  - 13 olayın hepsi `origin = lab_simulation`, `is_synthetic = true`.
  - Sensör kimliği `offline-suricata-8.0.8` (`SENSOR_SURICATA_ID`).
  - `LIVE_ORIGINS` içindeki olay sayısı 0. Offline sonuç fiziksel canlı olarak **gösterilmiyor**.
- **Ingest sözleşmesi:** `agnobet_ingest.normalize_suricata` 13/13 kaydı kabul ediyor, ret yok. Tür, UTC an ve community-id kümeleri referansla aynı.
- **Alarm → incident → evidence:**
  - Tek SID sinyali, köken `lab_simulation`.
  - Tek incident, sinyal sayısı 1.
  - Kanıt zinciri `pcap → sensor → observation → signal → incident`; iki koşu da listeleniyor.
  - Windows koşusu `zeek_version: null` gösteriyor. Sinyalde 2 gözlem var: aynı alarm iki bağımsız analizle doğrulanmış oluyor.
- **TR/EN kaynak etiketleri:**
  - Bu olaylar `windows-live` canlı alarm hattına girmiyor (o hat yalnız `live/lab_live/offline_replay` alarmlarını alıyor). Bu yüzden Faz 1'de doğrulanan "Canlı · fiziksel ağ / Sanal lab · canlı sayılmaz / Offline replay · canlı sayılmaz" etiketleri değişmedi; ilgili 282 frontend testi Faz 1'de geçti.
  - Bu fazda frontend'e dokunulmadı.
- **Bilinen sınırlama:** Arayüzdeki koşu ve kanıt kartları, motorun Linux konteyner mi yoksa yerel Windows mu olduğunu henüz göstermiyor. Bilgi manifestte (`platform`) var, ama API'ye taşınmıyor (§9).

## 7. RAM ve disk ölçümleri

| Ölçüm | Değer |
|---|---|
| Boş RAM (kurulum öncesi / sonrası) | 7,64 GiB / 7,72 GiB (toplam 15,25 GiB) |
| Suricata tepe working set (fikstür) | **52,5 MiB** (koşu 2: 52,6 MiB) |
| Suricata tepe private commit | 43,9 MiB |
| Job Object bellek sınırı | 512 MiB |
| Analiz süresi | 0,52–0,62 s (36 paket) |
| Kurulum dizini | 124,0 MiB |
| İndirilen MSI | 35,4 MiB (`%LOCALAPPDATA%\AgNobet\suricata-phase2\download`) |
| Koşu çıktısı | koşu başına ~15 KiB |
| Faz 2 çalışma klasörü toplam | 35,7 MiB |
| C: boş alan | 114,6 GiB |

RAM güvenlik eşikleri (`HOST_RESERVE` 2048 MiB, `COMMIT_RESERVE` 1024 MiB) **değiştirilmedi**.

**Not:** 52 MiB, tek yerel kuralla ve küçük bir PCAP ile ölçüldü. ET Open gibi büyük bir kural setiyle bellek belirgin biçimde artar; yeniden ölçülmesi gerekir.

## 8. Güvenlik kontrolleri

| Sınır | Durum |
|---|---|
| Kullanıcı onayı | İndirme ve UAC kurulumu için açık onay alındı; UAC penceresini kullanıcı onayladı |
| Fiziksel Wi-Fi / ağ yakalaması | **Yapılmadı.** Yalnız `-r <dosya>` |
| Saldırı, tarama, DDoS | Yapılmadı |
| Windows servisi | Oluşturulmadı (MSI tablosu + önce/sonra farkı) |
| Güvenlik duvarı | Değişmedi (551 → 551 kural) |
| Yeni ağ bağdaştırıcısı / sürücü | Yok. WinDivert yalnız dosya olarak var; servis ve sürücü yüklü değil |
| Sürekli arka plan servisi / otomatik canlı yakalama | Yok |
| Npcap | Değişmedi (Running) |
| Docker / WSL | Başlatılmadı (Docker pipe yok) |
| AFET360, S, diğer projeler | Dokunulmadı (AFET360 süreci yok) |
| Büyük kural paketleri | İndirilmedi. Yalnız AğNöbet'in tek yerel kuralı kullanıldı |
| Sistem PATH | Değişmedi. Npcap DLL klasörü yalnız alt sürece verildi |
| Mevcut ZIP'ler | Değişmedi. v1.2.4 SHA-256 `71c5f946…553614` aynı; dosya tarihleri aynı |
| Önceki kabul kanıtları | Korundu. Sabitlenmiş override dosyasına dokunulmadı |
| Temiz durdurma | Testten sonra `suricata.exe` süreci 0; Job Object kill-on-close |
| Git | Commit/push yapılmadı |

## 9. Kalan canlı entegrasyon işleri ve karar maddeleri

1. **`vars` override düzeltmesi (karar gerekli).** §4.3'teki varyant depoya alınırsa `CONFIG_DIGESTS` güncellenmeli ve 4M kabul referansı (19.259 paket) yeniden üretilmeli; bunun için Docker gerekir. Alternatif: Windows yerel motor için ayrı, kendi hash'iyle sabitlenmiş bir override dosyası. Canlı trafikten ve ET Open'dan **önce** yapılmalı.
2. **Halka tampon.** dumpcap bugün standart çıktıya yazıyor (`capture.py`: `-w -`). Boyut ve süre sınırlı, döndürülen pcap dosyalarına yazım eklenmeli; ardından `--pcap-file-continuous --pcap-file-delete` denenmeli (sentetik akışla, ağ yakalaması olmadan).
3. **Döndürmeye dayanıklı EVE izleyicisi.** Kimlik dosya adından bağımsız olmalı. Kaynak etiketi girdiden türetilmeli: izinli fiziksel yakalama → `live`, sanal lab → `lab_live`, sabit kayıt → `offline_replay`.
4. **Davranışsal dedektörlerde yeniden analiz.** Bu fazda yalnız imza alarmları tekilleştirildi. Port tarama ve beaconing gibi akış eşikli dedektörler aynı PCAP iki kez yüklenirse akışları iki kez sayabilir. Fikstürde bu dedektörler tetiklenmediği için gözlenmedi; canlı izleyiciden önce aynı ilkeyle (PCAP SHA-256 + 5'li + an) ele alınmalı.
5. **Motor platformunun arayüzde gösterilmesi.** `engines.suricata.platform` alanı API ve arayüzde gösterilmeli ("Linux konteyner" / "Windows yerel").
6. **Sessiz zaman uydurma riski.** `soc_engine._iso_from_ts`, okunamayan bir zaman damgasını sessizce "şimdi"ye çeviriyor. Paketlenmiş kanıtta görülmedi; canlı hatta reddedilmeli (ingest normalizer zaten reddediyor).
7. **Detector etiketi.** Suricata imza sinyalleri `detector = "beaconing"` altında üretiliyor (mevcut davranış). Canlı hatta ayrı bir `suricata_signature` dedektörü tanımlanmalı.
8. **Canlı kabul.** Suricata dedektörü başlangıçta `shadow_ready` olmalı; ayrı doğrulama olmadan `liveAlert` yetkisi verilmemeli. Paylaşılan bilgisayar kafe ağında fiziksel yakalama yapılmamalı.
9. **Npcap lisansı.** Ticari veya kurumsal kullanımda ücretli Npcap OEM lisansı gerekir. Npcap pakete konamaz.

## 10. Zeek Faz 3 hazırlığı

- **Seçilen yol** (Faz 1, §4): Zeek 9.0.1, ayrı ve kaynak sınırlı bir Linux konteynerinde.
  - Kilitli profil: `--network none --read-only --cap-drop ALL --no-new-privileges --memory 512m --cpus 1 --pids-limit 64`.
  - Aynı pcap dosyalarını `zeek -r` ile okur.
- **Hazır olanlar:**
  - `agnobet_ingest.normalize_zeek` sözleşmesi ve golden testleri.
  - Zeek 9.0 `ntp.log` atlama testi (Faz 1).
  - Runtime/ingest eşitlik testi.
  - Bu fazdaki köken guard'ları.
  - Tekilleştirme: Zeek olayları zaten ayrı sensör ve olay kimliği taşıyor; community-id ile Suricata'ya bağlanıyor.
- **Faz 3 için gereken kullanıcı onayları:**
  1. Docker Desktop'un başlatılması. AFET360 konteynerini de otomatik başlatabilir; bu önce gözlemlenmeli.
  2. Yerel imaj kontrolü (`agnobet-zeek:9.0.1-r7-ubuntu-minimal`). Yoksa digest sabitli `zeek/zeek:9.0.1` çekimi (~1–2 GiB, tahmin).
  3. Uygulama düzeyi disk bütçesi kararı (`REAL_QUOTA_ACCEPTED` yerine).
  4. İsteğe bağlı `.wslconfig` bellek sınırı (tüm WSL2 dağıtımlarını etkiler).
- **İlk Faz 3 adımı:** Bu fazdaki adaptörün Zeek karşılığı.
  - Aynı fikstür PCAP'i konteynerde `zeek -r` ile çalıştırılır.
  - Çıktı 14 Kasım referansıyla karşılaştırılır: 13 kayıt, 11 normalize, 6 conn community-id.
  - Ardından Windows Suricata koşusuyla aynı koşu dizininde birleştirilir; hedef 24 olay ve iki motor arasında 6 ortak akış.

---

## Test özeti

| Paket | Sonuç |
|---|---|
| `deploy/professional-live` (tümü) | **227/227 PASS** (Faz 1'de 212; +15 yeni `test_native_suricata.py`) |
| — `test_native_suricata.py`: adaptör guard'ları, kayıtlı veri (gerçek motor gerektirmeyen) | 9 PASS |
| — `test_native_suricata.py`: **gerçek motor** (`test_real_engine_*`; pinned ikili yoksa atlanır, sahte sonuç üretmez) | 6 PASS |
| `apps/ingest` birim (`-m "not integration"`) | 350 PASS, 1 skip (değişiklik yok) |
| `ruff` (yeni dosyalar) | PASS |
| API entegrasyon (PostgreSQL/Redis) | Çalıştırılmadı (Docker kapalı; bu fazın sınırları dışında) |

**Gerçek ve mock ayrımı:**
- `test_real_engine_*` testleri bu makinedeki gerçek `suricata.exe`'yi fikstür PCAP üzerinde çalıştırdı.
- `test_recorded_*` testleri 14 Kasım'daki gerçek konteyner koşusunun **kayıtlı** çıktısını kullanıyor.
- `test_adapter_*` testleri motor çalıştırmıyor.
- Hiçbir testte canlı yakalama yok.

**Değişen dosyalar** (commit yok):
- yeni: `deploy/professional-live/native_suricata.py`, `deploy/professional-live/test_native_suricata.py`
- değişen: `deploy/professional-live/soc_engine.py` (tekilleştirme, sürüm)
- yeni rapor: `docs/reports/AGNOBET_SURICATA_NATIVE_WINDOWS_PHASE2_TR.md`
- kanıt: `docs/evidence/suricata-native-phase2/`

Faz 1 değişiklikleri de hâlâ commit edilmemiş duruyor.

**Kaynaklar:** [Suricata indirme](https://suricata.io/download/) · [OISF Windows dosya dizini](https://www.openinfosecfoundation.org/download/windows/) · [Suricata Windows belgesi](https://docs.suricata.io/en/latest/install/windows.html) · [PCAP dosya okuma](https://docs.suricata.io/en/latest/capture-hardware/pcap-file.html)
