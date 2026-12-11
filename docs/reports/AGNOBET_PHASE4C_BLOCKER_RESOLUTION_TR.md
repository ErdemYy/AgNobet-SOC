# AğNöbet — Faz 4C Engel Kapanışı: Tek Yakalama Mimarisi, Motor Güvenliği ve Şifreleme Hazırlığı

10 Aralık 2026 · Dal `checkpoint/final-completion-phase1` · Taban `45e3007` (Faz 4C hazırlık değişiklikleri üzerinde) · Commit yapılmadı

## Özet

Faz 4C'nin kod engelleri kapatıldı. Bu fazda gerçek yakalama, tarama, WSL, Docker veya dumpcap başlatılmadı. Tüm doğrulamalar sahte süreçlerle ve kayıtlı motor çıktılarıyla yapıldı.

| Konu | Durum |
|---|---|
| İzinsiz WSL/motor başlatma | **Kapatıldı.** Depo genelinde süreç düzeyinde koruma, kapsamlı ve süreli izin, kontrollü koşucu |
| Tek dumpcap mimarisi | **Uygulandı.** Tek akış PortScan'i bellekte, izin varsa spool'u besliyor (sahte süreçle test edildi) |
| Disk şifrelemesi kapısı | **Uygulandı.** Sizin yönetici çıktınız değerlendirildi: **BLOCKED** (koruma kapalı, anahtar koruyucu yok) |
| Ham PCAP | **BLOCKED** (şifreleme doğrulanana kadar) |
| `lab_live` motor yayını | Mekanizma hazır, ana anahtar **kapalı**; SOC katmanındaki ikinci engel de yerinde |
| Motor kurtarma | Yalnız Zeek yeniden işleme, çiftlenme yok, hash kontrolü, saklama ve kota korunuyor; hata nedenleri audit'te |

## 1. İzinsiz WSL başlatma kusurunun kapanışı

**Kök neden:** Önceki fazda iki şey vardı:

- Hattın Zeek tamamlama varsayılanı gerçek motoru gösteriyordu; testler gerçek WSL Zeek'i 3 kez başlattı.
- Denetimde iki eski yol daha bulundu. `test_wsl_zeek` içindeki pin testi, dağıtım yüklü olduğu sürece her koşuda WSL'yi başlatıyordu. `test_native_suricata` ve `test_wsl_zeek` içindeki 11 test de, Suricata kurulu olduğu için her tam koşuda gerçek `suricata.exe`'yi çalıştırıyordu.

**Kalıcı çözüm:**

1. **Depo genelinde süreç koruması:** Yeni kök [`conftest.py`](../../conftest.py), `subprocess.Popen._execute_child` düzeyinde çalışıyor. Bu, `subprocess.run`, varsayılan argümana bağlanmış `Popen` ve `apps/` ile `deploy/` altındaki tüm testleri kapsar.
   - Testlerde engellenenler: `wsl`, `suricata`, `dumpcap`, `tshark`, `docker`, `Docker Desktop`, `com.docker.*`, `dockerd`, `wslservice`, `manage-bde`.
   - Ürün kodu `except OSError` ile hatayı yutsa bile, deneme kaydedilir ve test teardown'da **başarısız sayılır**.
2. **`AGNOBET_REAL_ENGINES=1` tek başına yetki değil.** [`real_engine_consent.py`](../../deploy/professional-live/real_engine_consent.py) şunların hepsini ister:
   - Test `real_engine` ile işaretli olmalı.
   - İzin dosyası bulunmalı, token hash'i eşleşmeli, süresi dolmamış olmalı (en fazla 30 dk).
   - Kapsam: yalnız lab fikstürü, ağ yok, yakalama `never`, Docker `never`, motor listesi `suricata` ve/veya `zeek`.
   - İzolasyon kapıları o anda geçmeli: Docker Desktop çalışmıyor (bilinmiyorsa da red), Zeek için ≥ 5,5 GiB, Suricata için ≥ 2 GiB kullanılabilir RAM.
3. **dumpcap, tshark ve Docker hiçbir izinle açılmaz.** Bunlar `NEVER` kümesinde.
4. **Kontrollü koşucu:** [`run_real_engine_tests.py`](../../deploy/professional-live/run_real_engine_tests.py) yalnız tam onay cümlesiyle (`I approve real engine fixture tests`) izin yazar ve kapıları pytest'ten önce denetler. Yalnız `pytest -m real_engine` çalıştırır, izni sonra siler ve yalnız `agnobet-zeek-9.0.2` dağıtımını sonlandırır. **Bu fazda çalıştırılmadı.**
5. Önceki geçici `conftest` koruması (yalnız `wsl_exe`) kaldırıldı; yerini bu kapsamlı koruma aldı.

**Testler** ([`test_real_engine_guard.py`](../../deploy/professional-live/test_real_engine_guard.py), 18 test):

- Yedi programın `Popen` ve `run` çağrıları engelleniyor.
- WSL yardımcıları WSL başlamadan reddediliyor.
- **Başlangıç engeli:** Docker açık veya bellek yetersizken `run_zeek` hiçbir süreç denemeden duruyor; korumanın deneme listesi boş.
- Ortam değişkeni tek başına yetmiyor; token, süre, kapsam ve sahte motor adı reddediliyor.
- Kapılar kullanım anında denetleniyor.
- Koşucu, yanlış cümle veya başarısız kapıyla pytest'i hiç çağırmıyor. Doğru izinle yalnız `-m real_engine` çağırıyor, izni siliyor ve yalnız Zeek dağıtımını kapatıyor.

Koruma, bu fazda yazılan bir testte varsayılan argümanın gerçek `manage-bde`'yi çağırmasını da yakaladı; kod düzeltildi.

## 2. Tek dumpcap mimarisinin durumu

**Önceki durum:** PortScan için `capture.py` bir dumpcap (`-w -`, bellek) açıyordu; spool hattı ayrı bir dumpcap halkası açıyordu.

**Yeni durum:**

```
Npcap Loopback ─► tek dumpcap (-w -) ─► FanoutReader ─┬─► PortScan/live_ids (bellek, 118 bayt görünüm)
                                                      └─► ChunkWriter (yalnız ayrı raw_pcap_spool izniyle)
                                                              └─► CapturePipeline: mühür → Suricata/Zeek → SOC
```

| Gereksinim | Uygulama | Test |
|---|---|---|
| Tek yakalama oturumu | `CapturePipeline.attach()` kendi dumpcap'ini açmaz, `Capture.start(spool=…)`'a yazıcı verir. `start()` (kendi dumpcap'i) varsayılan olarak `single_capture_required` ile reddedilir. | `Popen` çağrısı 1; bağımsız `start` reddi |
| PortScan bozulmaz | `FanoutReader` dedektöre, 118 baytlık dumpcap çıktısıyla **bayt bayt aynı** akışı verir (snaplen alanı ve kayıtlar kesilir, kablo uzunluğu korunur) | Görünüm eşitliği; aynı High PortScan alarmı (100 port) |
| Spool izni yoksa diske yazılmaz | `spool=None` → argümanlar değişmez (`-s 118`, `-w -`); hiçbir dosya yok | Testte `*.pcap` sayısı 0 |
| Bellekte PortScan | İzin olmadan bugünkü gibi çalışır | aynı test |
| Spool hatası izlemeyi durdurmaz | Yazıcı hatası, kota dolması veya tap istisnası → tap ayrılır, audit `capture.spool_writer_failed`; yakalama ve tespit devam eder | Disk dolu benzetimi ve hatalı tap |
| İzinler bağımsız | Spool izni tek başına yakalama başlatamaz (`lab_consent_required`); başka bağdaştırıcıya bağlı veya durmuş yazıcı reddedilir. Fiziksel bağdaştırıcıda spool snaplen'i reddedilir. `attach` ham PCAP izni, yalnız-lab, şifreleme, bellek ve disk kapılarını kendisi denetler. | Bağımsız izin testi |
| Paketler iki kez sayılmaz | Paket sayacı yalnız yakalamada; yazıcı yalnız sakladığı kaydı sayar | `packets == records == satır sayısı` |
| Parça bütünlüğü | Yalnız tüm kayıtlar yazılır; dosya kapanmadan yenisi açılmaz; boyut ve süreyle döner; kota aşılmaz | Döndürme ve kota testi; `truncated_tail_bytes == 0` |

Spool etkinken tek dumpcap, spool'un snaplen'iyle (≤ 1600, lab'da) çalışır. Spool yalnız lab bağdaştırıcısında olabilir. Gerçek dumpcap ile davranış **NOT VERIFIED**; aktif kabulde doğrulanacak.

## 3. Disk şifrelemesi doğrulama mekanizması

[`disk_encryption.py`](../../deploy/professional-live/disk_encryption.py) salt okunurdur. Şifrelemeyi açmaz, değiştirmez ve yetki yükseltmez.

- **PASS koşulları (hepsi):**
  - `Protection Status: Protection On`.
  - Dönüşüm tamamlanmış: `Fully Encrypted` veya `Used Space Only Encrypted`. Windows Home cihaz şifrelemesi ikincisini kullanır; ikisi de yeni yazılan her bloğun şifreli olduğu anlamına gelir.
  - `%100`.
  - En az bir anahtar koruyucu.
  - Spool dizininin birimi doğrulanan birim.
- **BLOCKED:** Erişim reddi, tanınmayan veya yerelleştirilmiş çıktı, farklı birim, eksik yüzde, `None Found` koruyucu, süresi dolmuş veya elle uzatılmış kabul. Atlama yolu yok.
- **Kabul mekanizması:** `python disk_encryption.py accept C: <dosya>` komutu, yönetici `manage-bde -status C:` çıktısını stdin'den okur ve 24 saatlik bir kabul kaydı yazar.
  - Yalnız alan listesindeki alanlar saklanır: koruma, dönüşüm, yüzde, yöntem, kilit, koruyucu **türleri**.
  - Ham metin, kurtarma parolası, anahtar kimliği, birim etiketi ve boyut **saklanmaz**. Girdinin yalnız SHA-256'sı tutulur.
- **Kapı:** `raw_pcap_gate` önce yükseltilmemiş okuma dener (reddedilirse BLOCKED), sonra profildeki kabul kaydına bakar. `CapturePipeline` bu kapıyı hem `start` hem `attach` içinde, dizin oluşturmadan önce çağırır ve reddi audit'e yazar (`capture.spool_encryption_blocked`).

**Sizin çıktınızın değerlendirmesi:** Kanıt: [`disk-encryption-attestation-observed.json`](../evidence/capture-phase4c/disk-encryption-attestation-observed.json)

| Alan | Değer |
|---|---|
| Conversion Status | Used Space Only Encrypted, %100,0 |
| Protection Status | **Protection Off** |
| Key Protectors | **None Found** |
| Sonuç | **BLOCKED**: `protection_not_on`, `no_key_protectors_clear_key` |

Bu, Windows cihaz şifrelemesinin "etkinleştirme bekliyor" durumu: veri şifreli, ama anahtar diskte korumasız (açık anahtar). Disk başka bir sistemde okunursa veri korunmaz. Bu kayıt gerçek profile yazılmadı; yalnız kanıt olarak duruyor.

**Engeli kaldırmak için (sizin işleminiz, AğNöbet yapmaz):**

- Cihaz şifrelemesini bir Microsoft hesabıyla etkinleştirin (Ayarlar → Gizlilik ve güvenlik → Cihaz şifreleme). Bu, kurtarma anahtarını yedekler ve korumayı açar.
- Ardından yönetici `manage-bde -status C:` çıktısında `Protection On` ve en az bir koruyucu (ör. `TPM`, `Numerical Password`) görünmeli.
- Kurtarma anahtarını kimseyle paylaşmayın. AğNöbet çıktıdaki kurtarma parolasını zaten saklamaz.

## 4. Ham PCAP koruması

| Katman | Davranış |
|---|---|
| İzin | Ayrı `raw_pcap_spool` izni (admin, açık onay, kota, saklama, snaplen) |
| Bağdaştırıcı | Yalnız Npcap Loopback lab; fiziksel bağdaştırıcı ve Wi-Fi reddedilir |
| Şifreleme | Doğrulanmamışsa `disk_encryption_not_verified`; oturum dizini oluşmaz, dumpcap başlamaz |
| Tek yakalama | Spool yalnız onaylı yakalamaya eklenir; kendi dumpcap'ini açamaz |
| Dosya | Yalnız kullanıcı ACL'li profil; salt okunur mühürlü parça; SHA-256; atomik sahiplenme |
| Temizlik | Analizden sonra sıfırlarla üzerine yazma ve silme; `partial`/`failed`/karantina en geç saklama süresinde silinir |
| Kota ve RAM | Kota, kota + 2 GiB disk tabanı, 2 GiB / 1 GiB bellek kapıları değişmedi |

## 5. Motor kurtarma testleri

| Durum | Sonuç | Test |
|---|---|---|
| Suricata başarılı, Zeek başarısız | Suricata sonucu korunur; parça saklanır; audit `capture.spool_engine_partial` başarısız motoru ve nedenini yazar (ör. `zeek: failed / RuntimeError`) | `test_failed_engine_reason_is_audited` |
| Yalnız Zeek yeniden işlenir | Aynı koşuya eklenir; Suricata 1 kez çalışmış kalır | `test_zeek_completion_adds_zeek_to_the_same_run…` |
| Çift sinyal/olay yok | Kayıt/sinyal/olay sayıları tek geçişteki iki motorlu referansla aynı; yeniden başlatmadan sonra da | aynı test |
| Her başarısız deneme audit'te | `capture.spool_zeek_retry_failed` (deneme, neden); 3. denemeden sonra `capture.spool_zeek_retry_exhausted` | `test_zeek_completion_failures_are_bounded…` |
| Hash değişmişse ret | Yeniden hash → karantina (`integrity_mismatch`), motor çağrılmaz | `test_zeek_completion_rehashes…` |
| Saklama ve kota | Tamamlanamayan parça saklama süresinde silinir; saklanan parçalar diskte kotaya sayılır | aynı test ve kota testleri |

## 6. SOC kaynak ayrımı

| Köken | Durum |
|---|---|
| `lab_simulation`, `pcap_replay` (çevrimdışı) | Değişmedi; motor koşuları SOC'ye yayımlanır |
| `lab_live` (izole loopback lab) | PortScan dedektör alarmı mevcut lab yolundan `lab_live` olarak gelir (değişmedi). Motor koşusu yayını **kapalı**. |
| `live` (fiziksel) | Motor koşusu her koşulda reddedilir; fiziksel canlı izinler değişmedi |
| `offline_replay` | Değişmedi |

**Hazırlanan `lab_live` yayın mekanizması:** `ids_engines.lab_live_publish_decision` şu koşulların hepsini ayrı ayrı denetler ve nedenleriyle raporlar:

1. Ana anahtar `LAB_LIVE_PUBLISH_ENABLED`, şu an **False**.
2. Oturum `lab_live`, `adapterKind: lab` ve lab bağdaştırıcısı.
3. Disk şifrelemesi PASS.
4. İzolasyon: yalnız loopback yolu, lab adresli bağdaştırıcı 0, yönlendirme 0.
5. Kaynak ayrımı ve izin testleri PASS.

**Katmanlı engel:**

- Anahtar kapalıyken `analyze_offline`, izinli bir kararla bile `lab_live`'ı reddeder.
- Anahtar açılsa da koşullardan biri eksikse reddeder.
- Her ikisi tamamsa bile SOC yükleyicisi (`soc_engine._parse_run_events`) `lab_live` koşusunu reddetmeye devam eder.

Gerçek yayın için bu iki engelin ayrı ve açık onayla kaldırılması gerekir. Testler: [`test_source_gate.py`](../../deploy/professional-live/test_source_gate.py) (16 test).

## 7. Test sonuçları

Bu fazda yeni test dosyaları:

| Dosya | Test |
|---|---|
| `test_real_engine_guard.py` | 18 |
| `test_disk_encryption.py` | 10 |
| `test_single_capture.py` | 8 |
| `test_source_gate.py` | 16 |

`test_capture_pipeline.py` ve `test_disk_encryption.py` yeni kapı parametreleriyle güncellendi. Hiçbir testte gerçek WSL, Docker, dumpcap, Suricata, manage-bde veya ağ trafiği başlatılmadı; koruma bunu zorunlu kılıyor.

| Paket | Sonuç |
|---|---|
| professional-live pytest | **364 geçti, 13 atlandı** (atlananlar `real_engine`; izinsiz çalışmaz). İlk koşuda 2 hata bulunup düzeltildi: `build.py` yeni `disk_encryption.py`'yi paketlemiyordu; `lab_live` red mesajı eski testin beklediği "not offline" ifadesini kaybetmişti. |
| Ingest (`not integration`) | 350 geçti, 1 atlandı |
| API / dedektör / korelatör (`not integration`) | 87 / 65 / 46 geçti (kök süreç korumasıyla hiçbir engel denemesi yok) |
| Vitest | 42 dosya, 635 test geçti |
| TypeScript / ESLint | tsc 0 hata · ESLint 0 uyarı |
| Ruff (F, I, B, E9; yeni dosyalar) | temiz; yeni satırlar ≤ 120 karakter (dosyaların mevcut düzeni) |

## 8. Gerçek loopback kabulü için kalan izinler

**Önkoşullar (kod dışı, sizin işleminiz):**

1. **Disk şifrelemesi:** Koruma açılmalı ve yönetici çıktısı `disk_encryption.py accept` ile PASS olmalı. Şu an BLOCKED.

**Önkoşullar (ayrı onaylı kod değişiklikleri):**

2. `lab_live` motor yayınının açılması: `LAB_LIVE_PUBLISH_ENABLED` ve SOC yükleyicisinde yalnız `lab_live` için koşullu kabul.
3. Sunucu bağlantıları:
   - admin + CSRF + audit ile `POST /ids/spool/consents`, `/start`, `/stop`;
   - tek `CapturePipeline` örneği ve `tick` döngüsü;
   - `Capture.start(spool=pipeline.attach(...))`;
   - Zeek tamamlamanın (`complete=ie.complete_zeek`) bağlanması;
   - açılışta `recover`, kapanışta `finalize`.

**Aktif kabul anında ayrı ve açık onaylar** (Faz 4C hazırlık raporu bölüm 8 ile aynı, değişmedi):

1. Npcap Loopback yakalaması: `\Device\NPF_Loopback`, lab BPF süzgeci, tek dumpcap, ≤ 5 dk, snaplen 512.
2. Geçici ham PCAP:
   - yalnız şifreleme PASS iken;
   - yalnız kullanıcı ACL'li profil;
   - kota 256 MiB, parça 60 sn / 16 MiB, saklama 1 sa.
3. Lab bağlantıları:
   - yalnız `127.77.0.10 → 127.77.0.20`;
   - ≤ 100 port, ≤ 20/sn, ≤ 8 soket, ≤ 60 sn;
   - 95 paket/sn'de durdurma; tekrar yok.
4. WSL Zeek: yalnız `agnobet-zeek-9.0.2`, ≥ 5,5 GiB, Docker kapalı, sonunda yalnız bu dağıtım sonlandırılır.
5. Sınırlar: 2 GiB / 1 GiB bellek kapıları, Suricata 512 MiB, Zeek 512 MiB, kota + 2 GiB disk tabanı.
6. Temizlik: analiz sonrası güvenli silme; kalanlar en geç 1 sa; `finalize` doğrulaması.

Gerçek motor fikstür testlerini yeniden çalıştırmak isterseniz, bu da ayrı onayla ve yalnız şu komutla olur (bu fazda çalıştırılmadı):

```powershell
python deploy\professional-live\run_real_engine_tests.py --engines suricata,zeek --approve "I approve real engine fixture tests"
```

## Değişen ve eklenen dosyalar (commit edilmedi)

Bu engel kapanışında eklenen ve değişen dosyalar aşağıda. Önceki Faz 4C hazırlık değişiklikleri de çalışma ağacında duruyor.

| Dosya | Değişiklik |
|---|---|
| `deploy/professional-live/build.py` | `disk_encryption.py` paket modül listesine eklendi |
| `conftest.py` (yeni, kök) | Depo genelinde süreç koruması, `real_engine` işareti |
| `deploy/professional-live/real_engine_consent.py` (yeni) | Kapsamlı ve süreli izin, izolasyon kapıları, engel listesi |
| `deploy/professional-live/run_real_engine_tests.py` (yeni) | Kontrollü koşucu |
| `deploy/professional-live/disk_encryption.py` (yeni) | Şifreleme ayrıştırıcısı, kapı, kabul CLI'si |
| `deploy/professional-live/capture.py` | `FanoutReader`, `start(spool=)`, spool snaplen'i (yalnız lab), `rawSpool` durumu |
| `deploy/professional-live/capture_pipeline.py` | `ChunkWriter`, `attach`, `single_capture_required`, şifreleme kapısı, motor hatası audit'leri |
| `deploy/professional-live/ids_engines.py` | `lab_live_publish_decision`, kapalı ana anahtar, `analyze_offline` kaynak kapısı |
| `deploy/professional-live/conftest.py` | Eski WSL fixture'ı kaldırıldı (kök korumaya taşındı) |
| `test_native_suricata.py`, `test_wsl_zeek.py`, `test_ids_engines.py` | Gerçek motor testleri `real_engine` işaretine bağlandı |
| `test_capture_pipeline.py` | Şifreleme ve tek yakalama parametreleri |
| Yeni testler | `test_real_engine_guard.py`, `test_disk_encryption.py`, `test_single_capture.py`, `test_source_gate.py` |
| `docs/evidence/capture-phase4c/disk-encryption-attestation-observed.json` | Gözlenen çıktının alan listesiyle süzülmüş değerlendirmesi |
