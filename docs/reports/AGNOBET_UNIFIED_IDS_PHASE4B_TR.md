# AğNöbet — Faz 4B: Güvenli Yakalama Hattı ve Birleşik IDS Operasyonel Hazırlık

Tarih: 10 Aralık 2026 · Dal: `checkpoint/final-completion-phase1` · Push: **yapılmadı** · ZIP: **üretilmedi**

## Özet

Tek izinli yakalama hattının tamamı kodlandı ve test edildi:

ham PCAP izni → dumpcap halka parçası → yazma tamamlandı doğrulaması → SHA-256 ve mühür → Suricata/Zeek kuyruğu → SOC (normalizasyon, korelasyon, API, kanıt zinciri) → güvenli silme.

Bu fazda hiçbir ağ bağdaştırıcısı açılmadı, paket yakalanmadı ve gerçek PCAP spool'u üretilmedi.

- **Üretici tarafı:** Sahte dumpcap süreçleriyle ve doğrulanmış lab fikstürüyle test edildi.
- **Gerçek motorlar:** Lab fikstürü, hattın içinden bir kez gerçek Suricata 8.0.8 ve Zeek 9.0.2 ile işlendi.
  - Ön koşullar: 7,39 GiB kullanılabilir RAM, Docker Desktop kapalı.
  - Sonuç: 24 kayıt, 6 ortak akış, 1 sinyal, 1 olay.
  - Parça analizden sonra güvenli silindi ve oturum temiz kapandı.

**Durum:**

| Parça | Durum |
|---|---|
| Hat mantığı (mühürleme, kuyruk, yinelenen parça, kota, saklama, kurtarma, güvenli silme) | Çevrimdışı testlerde **PASS** |
| İki gerçek motorun hat içinden fikstür işlemesi | **PASS** |
| Gerçek dumpcap üreticisi ile canlı yakalama | **Doğrulanmadı.** Ayrı ve açık izin gerektirir; PASS değildir. |
| Canlı kaynakların (`live`, `lab_live`) SOC'ye yayımlanması | **Bilinçli olarak engelli.** Faz 4C kabulüne kadar açılmaz. |

---

## 1. Git checkpoint

| Alan | Değer |
|---|---|
| Commit | `76f5fe01760ef303a7ab6ae30951a0e77b3d3191` |
| İçerik | Faz 3, 3B, 3C ve 4A (74 dosya) |
| Push | Yapılmadı |

**Commit öncesi taramalar:**
- Sır, anahtar ve token taraması: temiz.
- İkili dosya ve büyük dosya kontrolü: temiz. PCAP, VHDX, imaj katmanı, rootfs arşivi ve ZIP yok.
- Kişisel yol ve e-posta: yok.

**Gizlilik düzeltmesi:** `docs/evidence/zeek-phase3c/probes/sandbox-probe-results.txt` içindeki Windows makine adı ve WSL NAT ağ geçidi IP'si commit'ten önce maskelendi.

**Önceden var olan sızıntı:** Daha önce commit edilmiş `docs/evidence/test-stability/**/run-*.xml` dosyalarında makine adı geçiyor. Bunlar önceki kabul kanıtı olduğu için değiştirilmedi. Temizlenmeleri ayrı bir karar gerektirir.

**Kimlik ve satır sonları:**
- Git kimliği küresel ayara dokunulmadan, önceki commit'lerle aynı yazar adıyla (`-c user.name/-c user.email`) kullanıldı.
- Pinli dosyalar `.gitattributes` ile `eol=lf`. Index'teki `sandbox.sh` SHA-256'sı pin ile aynı: `6296ed20…279b`.

**Korunanlar:** Windows v1.2.4 teslim adayı ve ZIP'i, Suricata/Zeek pinleri ve önceki kabul kanıtları değiştirilmedi.

**Faz 4B değişiklikleri commit edilmedi.** 14 kod/test dosyası ve 3 kanıt dosyası çalışma ağacında; ayrıntı aşağıdaki listede.

## 2. Yakalama hattı durumu

Mevcut yakalama (`capture.py`) değişmedi. Bu yakalama RAM'de çalışır, dumpcap çıktısını stdout'tan okur, snaplen 128'dir, payload kaydetmez ve izni `noRawPcap: true` gerektirir.

Diske ham PCAP yazmak için **ayrı bir izin türü** eklendi (`capture_pipeline.SpoolConsentStore`, amaç `raw_pcap_spool`):

| Koşul | Uygulama |
|---|---|
| Yetki | Yalnız admin (aksi 403) |
| Açık beyan | `rawPcapToDisk: true` ve `acknowledgement: "raw-pcap-to-disk"`. Eski `noRawPcap` izinleri bu yolu açmaz. |
| Sınırlar | Süre ≤ 60 dk, kota 64–2048 MiB, saklama 1–72 sa, snaplen 128–1600 |
| Bağlama | Tek bağdaştırıcı, tek oturum. Süresi dolmuş veya iptal edilmiş izin kullanılamaz. |
| Token | Yalnız bir kez gösterilir; diskte yalnız SHA-256 özeti tutulur. |
| API | **Bu fazda izin veren veya yakalamayı başlatan bir uç yok.** Test bunu doğrular: `POST /spool*` 404/405 döner. |

Hattın adımları:

| Adım | Uygulama |
|---|---|
| Üretici | `producer_args`, cihaz/link/BPF filtresini mevcut doğrulanmış `capture_args`'tan alır. dumpcap şu ayarlarla çalışır: `-b duration:60 -b filesize:16384` (halka tampon üzerine yazmaz, `-b files:` yok), `-a files:N` kota tavanı (N = kota/16 MiB). `shell=False`. |
| Yazma tamamlandı | Üretici çalışırken en yeni halka dosyası **asla okunmaz**. Kapanmış dosyada pcap kayıt çerçevesi baştan sona yürütülür. Dönmüş bir dosyada yarım kayıt bozulma sayılır ve dosya karantinaya alınır. Üretici durduktan sonra yalnız son yarım kayıt kesilir (`truncated_tail_bytes` deftere yazılır). |
| Mühür | Atomik taşıma `chunk-NNNNNN.pcap`, salt okunur dosya, atomik `.done` işareti (SHA-256, boyut, sıra), `sealed` defter kaydı. |
| Sahiplenme | `work/` dizinine atomik taşıma ve SHA/boyut yeniden doğrulaması. Böylece üretici ile analiz arasında TOCTOU yarışı kalmaz. |
| Motorlar | `ids_engines.analyze_offline` (Suricata + Zeek, motor başına 512 MiB). |
| Motor hash kontrolü | Motorun hesapladığı `pcap.sha256` mühür ile aynı olmalı; değilse parça karantinaya alınır. |
| SOC | `sink = LocalSocStore.add_run`: normalizasyon, korelasyon, SOC API ve kanıt zinciri. |
| Silme | Başarılı analizden hemen sonra `secure_delete`: sıfırlarla üzerine yazma, fsync, silme, yokluk doğrulaması. Her silme deftere yazılır. |
| Kurtarma | Yeniden başlatmada `recover()` yarım kalmış oturumu `session.json` üzerinden devralır ve üreticiyi yeniden başlatmaz. `work/` içindeki parçalar kuyruğa geri döner ve yeniden doğrulanır. Çökme sonrası yarım kalan defter satırı yok sayılır ve sonraki kaydı bozmaz. |
| Kapanış | `finalize()` sırasıyla durdurur, kuyruğu boşaltır, geçici dizinleri kaldırır ve temizliği doğrular. Saklanan veya karantinadaki parçalar listelenir; sessizce silinmez. |

**Canlı yayın engeli:** Hat, izin türüne göre kaynak etiketini `lab_live` (sanal lab) veya `live` (fiziksel) olarak belirler. Çevrimdışı motor sözleşmesi bu etiketleri reddeder. Sonuçta parça `failed / live_origin_not_accepted` olarak saklanır ve SOC'ye canlı veri yazılmaz (test edildi).

## 3. Suricata/Zeek dağıtımı

**Gerçek koşu:** Kanıt `docs/evidence/capture-phase4b/ram_probe.{py,json}` ve `ram_samples.csv` dosyalarında. Fikstür, sahte üretici ile spool'a yazıldı.

| Motor | Sürüm | Platform | Süre | Tepe bellek | Sınır | Diğer |
|---|---|---|---|---|---|---|
| Suricata | 8.0.8 | windows-native | 0,307 sn | 45,1 MiB (Job Object `PeakJobMemoryUsed`) | 512 MiB | exit 0 |
| Zeek | 9.0.2 | wsl2-linux | 3,16 sn | 99,4 MiB (cgroup `memory.peak`) | 512 MiB | 22 pid, CPU 0,52 sn, `oom_kill` 0 |

- **Hat süresi:** 4,45 sn (mühür, analiz, SOC, silme).
- **Defter akışı:** `sealed` → `analysis:analysed` → `deleted:analysed`.
- **Kapanış:** `finalize` sonucu `clean: true`.
- **SOC sonucu:** 24 kayıt (13 + 11), 6 ortak akış, 1 sinyal, 1 olay.

**Yeni ölçüm alanı:** Suricata tepe belleği artık `windows_job.peak_bytes` ile ölçülüp manifestoya `memory_peak_bytes` olarak yazılıyor. Sınır ve pin değerleri değişmedi.

## 4. Disk ve gizlilik kontrolleri

| Kontrol | Sonuç | Test |
|---|---|---|
| Yazılmakta olan parça okunmaz | PASS | `test_full_lifecycle…`, `test_partial_tail…` |
| Hash/boyut uyuşmazlığı karantinaya alınır (mühür ile sahiplenme arasında değişen parça dahil) | PASS | `test_tampered_chunk…` |
| Motor hash'i mühürden farklıysa karantina | PASS | `test_engine_hash_must_match…` |
| pcap olmayan veya beklenmeyen dosyalar karantinaya alınır | PASS | `test_non_pcap…` |
| Junction/symlink izlenmez; hedef dosya korunur | PASS | aynı test, `test_secure_delete…` |
| Path traversal (`..evil.pcap`) karantinaya alınır | PASS | aynı test |
| Önceden hazırlanmış oturum dizini veya junction kök reddedilir | PASS | `test_preplanted…` |
| Kota dolunca üretici durur; analiz edilmemiş parça silinmez | PASS | `test_quota…` |
| Disk tabanı (kota + 2 GiB) başlangıçta ve çalışırken korunur | PASS | `test_disk_floor…` |
| Saklama süresi dolunca silme yapılır, defter ve audit kaydıyla | PASS | `test_retention…` |
| Boş (yalnız başlık) parça analiz edilmez; kayıtla silinir | PASS | yaşam döngüsü testleri |
| Defterde paket baytı veya IP adresi yok; alan beyaz listesi | PASS | `test_full_lifecycle…`, `test_ledger_refuses…` |
| İşlem sonunda geçici dizinler kaldırılır ve doğrulanır | PASS | `finalize` testleri |

**Sınırlama:** Sıfırlarla üzerine yazma SSD ve NTFS'te eski blokların silindiğini garanti etmez. Gerçek koruma BitLocker gibi disk şifrelemesidir. Bu, Faz 4C onay koşullarına eklendi.

## 5. Motor hata toleransı

| Durum | Davranış | Test |
|---|---|---|
| Zeek hata verir | Suricata sonucu yayımlanır (13 kayıt). Parça `partial` olarak raporlanır ve Zeek için sınırlı süre saklanır. | `test_zeek_failure…` |
| Docker Desktop açık | Zeek `not_run / docker_desktop_running`, sonuç `partial` | `test_docker_or_missing_zeek…` |
| Suricata kurulu değil | 3 deneme yapılır, sonra `failed`. Parça saklanır, metadata korunur, silinmez. | aynı test |
| Motor meşgul | `engine_busy`; parça yeniden deneme için korunur | `test_capture_spool` |
| Aynı parça yeniden gönderilir | `duplicate` olarak işaretlenir; sinyal ve olay sayısı değişmez (oturumlar arası ve yeniden başlatmadan sonra da) | `test_resubmitted…` |
| Kaynak baskısı (`keep_running`: 2 GiB RAM, 1 GiB commit) | Üretici durur, analiz duraklar, parçalar korunur. Baskı kalkınca analiz devam eder. | `test_resource_pressure…` |
| Çökme ve yeniden başlatma | Oturum devralınır, yarım defter satırı atlanır, kuyruk tamamlanır, kapanış temiz | `test_clean_restart…` |

Ek bilgiler:
- 6 ortak akışın korelasyonu ve motor sürüm/kaynak etiketleri, hat içinden gerçek koşuda korundu.
- WSL hiçbir zaman otomatik başlatılmaz. Zeek, yalnızca bir analiz istendiğinde ve kapılar uygunsa çalışır.

**Bilinçli sınır:** Kısmi bir parça için yalnız Zeek'in yeniden çalıştırılması uygulanmadı. Tüm parçayı yeniden çalıştırmak Suricata kayıtlarını çiftlerdi. Bu yüzden parça saklanır; Zeek'in ayrı yeniden çalıştırılması Faz 4C'ye bırakıldı.

## 6. SOC ekran entegrasyonları

- **API:** `GET /api/v1/windows/ids/spool` eklendi; salt okunurdur. Veriler deftere ve izin deposuna dayanır. RBAC: oturum gerekir (aksi 401); analist okuyabilir. Başlatma veya izin ucu yok.
- **Sensörler ve Canlı Ağ:** Yeni "Yakalama hattı" paneli. Panelde düğme yoktur.

  | Alan | Kaynak |
  |---|---|
  | Ham PCAP izni (verilmedi / etkin sayısı) | izin deposu |
  | Üretici durumu ve durma nedeni | hat durumu; bu sürümde "Başlatılmadı" |
  | Suricata ve Zeek çalışma durumu | gerçek `/engines` yoklaması |
  | Son işlenen parça (sıra, durum, hash, zaman, hata) | defter |
  | Kuyrukta bekleyen, başarısız, kısmi, karantina ve silinen sayıları | defter |
  | Saklama, kota ve gizlilik kuralları | sunucunun politika sınırları |
  | Veri kaynağı: "canlı veri yok" | sözleşme |

  Ayrıştırıcı güvensiz yükleri reddeder: kalıcı ham PCAP, defterde paket baytı veya canlı yayın iddiası içeren yanıtlar gösterilmez.
- **Telemetri, Tespitler, Olaylar:** Ayrı bir spool alanı eklenmedi. Bir parçadan gelen koşu, mevcut kaynak etiketi, sınıflandırma ve kanıt bilgileriyle (PCAP adı `chunk-NNNNNN.pcap`, SHA-256, motor/platform) görünür. Canlı bir parça bugün yayımlanamadığı için bu ekranlarda gösterilecek canlı spool verisi yoktur ve sahte kayıt üretilmedi.

## 7. RAM/CPU ölçümleri

Ölçüm yöntemi: 0,5 sn aralıkla örnekleme.
- Windows **kullanılabilir** bellek (`GetPerformanceInfo`).
- **boş+sıfır** ve **bekleme (standby)** listeleri (`NtQuerySystemInformation`).
- `vmmemWSL` çalışma kümesi.
- commit payı ve CPU.

| Aşama | Kullanılabilir (medyan) | Boş+sıfır | Standby | vmmemWSL | CPU meşgul |
|---|---|---|---|---|---|
| Taban (15 sn) | 7609 MiB | 1306 MiB | 6303 MiB | 0 | %4,4 |
| Hat koşusu | 6865 (en düşük 6273) | 581 | 6284 | 659 (en yüksek 1108) | %19,7 (en yüksek 22,4) |
| Koşu sonrası, VM açık (20 sn) | 6569 | 27 | 6544 | 724 | %4,6 |
| `wsl --terminate` sonrası (90 sn) | 7669 | 1311 | 6358 | 0 | %4,6 |
| Son 5 sn | **7697** | — | 6366 | 0 | — |

**Faz 4A farkının açıklaması (7,26 → 6,04 GiB):**
- WSL VM'i açıkken kullanılabilir RAM yaklaşık 1,04 GiB düşüyor. Bu düşüş `vmmemWSL`'in tuttuğu 0,7–1,1 GiB ile uyumlu.
- `wsl --terminate` hemen dönüyor, ancak VM belleği **yaklaşık 40 sn sonra** serbest kalıyor. Bu, WSL yardımcı VM'inin kapanma gecikmesidir.
- Faz 4A'daki 6,04 GiB, terminate'ten hemen sonra alınmış tek bir ölçümdü; VM henüz kapanmamıştı.
- Bu ölçümde VM kapandıktan sonra kullanılabilir RAM tabanın 88 MiB üstüne döndü.

Tek ölçümden bellek sızıntısı sonucu çıkarılmadı; mevcut veri bir sızıntıyı göstermiyor.

**Terim düzeltmesi:** Önceki raporlarda "boş RAM" olarak geçen değer, Windows'un "kullanılabilir" değeriydi (standby önbelleği dahil). Gerçek boş+sıfır listesi çok daha küçük (taban 1,3 GiB). Kapılar kullanılabilir değeri ölçer; bu doğru metriktir ve kapılar değiştirilmedi.

**Diğer gözlemler:**
- Motor tepe değerleri: Suricata 45 MiB, Zeek 99 MiB; ikisi de 512 MiB sınırının epey altında.
- En düşük commit payı 13,8 GiB oldu.
- Örnekleyicinin kendi `tasklist` çağrıları ölçüme küçük bir CPU yükü ekler.

## 8. Test sonuçları

| Paket | Sonuç |
|---|---|
| professional-live pytest | **317 geçti**, 1 atlandı (opt-in gerçek motor testi) |
| `test_capture_pipeline.py` (yeni) | 21 geçti |
| `test_capture_spool.py` | 4 geçti |
| `test_ids_engines.py` (HTTP testi `/spool` RBAC ile genişletildi) | 24 geçti, 1 atlandı |
| `test_native_suricata.py` | 31 geçti |
| Ingest (`not integration`) | 350 geçti, 1 atlandı |
| API / dedektör / korelatör | 198 geçti |
| Vitest | **42 dosya, 635 test geçti** (yeni: `capture-spool-panel.test.tsx`, 4 test) |
| TypeScript (`tsc --noEmit`) | temiz |
| ESLint (`--max-warnings=0`) | temiz |
| Ruff F, I, B (yeni ve değişen kod) | temiz. `windows_job.py` içindeki I001 önceden vardı. |
| Gerçek motorlar (hat içinden, fikstür) | PASS (Bölüm 3) |

Dosya, symlink ve junction, path traversal, yarış koşulu (mühür sonrası değişiklik), kota, saklama, kısmi başarı, yinelenen parça, RBAC/CSRF, güvenli kapanış ve temiz yeniden başlatma testlerle kapsandı.

**Kapsanmayanlar:**
- Gerçek dumpcap halka tamponu: gerçek dosya kapanma zamanlaması ve Npcap davranışı.
- Fiziksel veya sanal bağdaştırıcıda yakalama.

## 9. Gerçek canlı laboratuvar kabulü için gereken açık izinler

Aşağıdakilerin her biri ayrı ve açık onay gerektirir; bu fazda hiçbiri yapılmadı.

1. **Ham PCAP'in diske yazılması:** Hangi bağdaştırıcı (öneri: yalnız Npcap loopback sanal lab, `127.77.0.0/24`), süre (≤ 60 dk), kota (öneri 256 MiB), saklama (öneri 1 sa) ve snaplen (öneri 512).
2. **İzin uçlarını açmak:** `raw_pcap_spool` izni oluşturma ve kullanma uçlarının, yalnız admin + CSRF ile API'ye eklenmesi.
3. **Canlı kaynak etiketlerini yayımlamak:** `lab_live` (ve ayrı onayla `live`) kaynak etiketli motor sonuçlarının SOC'ye yazılması; motor sözleşmesine canlı kabul kapısı eklenmesi.
4. **Lab trafiği üretmek:** Yalnız izole loopback ağında, önceden tanımlı ve hız sınırlı test trafiği. PortScan/DDoS/flood ve fiziksel ağ yok.
5. **Kabul sırasında WSL başlatmak:** Mevcut kapılar geçerli (≥ 5,5 GiB kullanılabilir RAM, Docker kapalı).
6. **Disk şifrelemesi:** Spool dizininin bulunduğu birimde BitLocker durumunun doğrulanması veya bu riskin yazılı kabulü.

## 10. Faz 4C uygulama planı

1. İzin ve başlatma uçları (yalnız admin + CSRF + audit): `POST /ids/spool/consents`, `POST /ids/spool/start` ve `POST /ids/spool/stop`. Arayüzde onay ifadesi, kota ve saklama süresi gösterilir.
2. Sunucu içinde tek bir `CapturePipeline` örneği ve `tick` döngüsü; kapanışta `finalize`, açılışta `recover`.
3. Gerçek dumpcap üreticisiyle sanal lab'da kısa (≤ 5 dk) kabul. Doğrulanacaklar: dosya kapanma davranışı, `-a files:N` tavanı, `truncated_tail_bytes` ve motor sonuçları.
4. Motor sözleşmesine canlı kabul kapısı: `lab_live` kaynağının yayımlanması, `liveCounted` ve kaynak ayrımının uçtan uca doğrulanması.
5. Yalnız-Zeek yeniden çalıştırma: kısmi parçada Suricata kayıtlarını çiftlemeden Zeek'i mevcut koşuya eklemek.
6. Uzun süreli kaynak testi: 30–60 dk boyunca RAM, CPU ve disk ölçümü; VM'in kapanma gecikmesi kapı hesaplarına eklenir.
7. Kabul ve paketleme provası: yalnız açık onayla; yeni ZIP.

---

## Faz 4B ile eklenen veya değişen dosyalar (commit edilmedi)

| Alan | Dosyalar |
|---|---|
| Backend | `capture_pipeline.py` (yeni), `server.py` (`/ids/spool`), `native_suricata.py` ve `windows_job.py` (tepe bellek ölçümü), `build.py` (runtime modülleri) |
| Backend testleri | `test_capture_pipeline.py` (yeni), `test_ids_engines.py` |
| Web | `lib/capture-spool.ts`, `components/sensors/capture-spool-panel.tsx`, `capture-spool-panel.test.tsx`, `sensors-view.tsx`, `app/live/page.tsx`, i18n `app-en.ts` ve `app-tr.ts` |
| Kanıt | `docs/evidence/capture-phase4b/` (`ram_probe.py`, `ram_probe.json`, `ram_samples.csv`; toplam 24 KB) |

Sır ve gizlilik taraması temiz. Depoda ve yerel profilde spool veya PCAP artığı yok. `graphify update .` çalıştırıldı.

## Ek: Eski kanıtlardaki gizlilik bulguları (değiştirilmedi)

Faz 4B commit'inden önce yapılan taramada yeni dosyalarda sır, kişisel yol, makine adı, MAC/GUID veya ikili dosya bulunmadı. Bulunan IP'lerin tümü loopback (`127.x`) veya lab fikstürünün sentetik `10.20.0.0/24` ağıdır. Daha önce commit edilmiş kabul kanıtlarında ise şu bulgular var; **hiçbiri sessizce değiştirilmedi**:

| Bulgu | Kapsam | Kaynak commit | Hash ile sabitli mi |
|---|---|---|---|
| Windows makine adı (JUnit `hostname="…"` özniteliği) | `docs/evidence/test-stability/{baseline,final,stress}/run-*.xml`, 28 dosya, dosya başına 1 kez | `a2b6f73` | Hayır (raporlar yalnız dizine atıf yapıyor) |
| Yerel kullanıcı yolu (`C:\Users\<kullanıcı>\…`) | 55 dosya: çoğunlukla `docs/reports/V1_*` raporları ve `docs/evidence/windows-package-phase2` | `a2b6f73` (50), `105f5c8` (4), `591e707` (1) | Bazı paket kanıtlarında olabilir; maskelemeden önce kontrol edilmeli |

Depoda tanımlı bir uzak (remote) yok; bu commit'ler hiç push edilmedi.

**Maskeleme önerisi** (ayrı onay gerektirir):

1. **Tercih edilen yol: ileri yönlü maskeleme commit'i.**
   - XML'lerde `hostname="…"` değeri `hostname="redacted-host"` ile değiştirilir.
   - Raporlarda kullanıcı yolu `%USERPROFILE%\…` veya `<repo>\…` biçimine çevrilir.
   - Hash ile sabitlenmiş paket kanıtı varsa, ilgili dosya değiştirilmez; yanına bir maskeleme notu eklenir.
   - Commit mesajı maskelemeyi açıkça belirtir; böylece kabul kanıtının değiştiği kayıt altında olur.
2. **Geçmişin yeniden yazılması** (`git filter-repo`): Yalnız depo ilk kez push edilmeden önce ve açık onayla yapılabilir. Bu işlem `a2b6f73` sonrasındaki tüm commit hash'lerini değiştirir (`76f5fe0` ve Faz 4B commit'i dahil); bu yüzden raporlardaki commit atıfları da güncellenmelidir.
3. Depo yalnız yerelde ve özel kalacaksa bulgu kabul edilmiş risk olarak bırakılabilir.
