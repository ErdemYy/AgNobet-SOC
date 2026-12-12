# AğNöbet — Faz 4J: Nihai Sürüm Cilası ve Profesyonel USB Demo Kit

## Künye

- **Tarih:** 2026-12-12
- **Dal:** `checkpoint/final-completion-phase1`
- **Taban:** `58dd7d48` (Windows rc2 kabulü)
- **Durum:** Değişiklikler commit edilmedi; kullanıcı incelemesi bekleniyor. Push yapılmadı. Yeni Windows ZIP üretilmedi.
- **Dokunulmayan paketler:**
  - rc1 ZIP: SHA-256 `554f9212…a44f2`
  - rc2 ZIP: SHA-256 `6ab14b30…5bae7`
  - Faz sonunda ikisi de yeniden hash'lendi ve değişmediği doğrulandı.
- **Kanıt klasörü:** `docs/evidence/phase4j-final-polish/` (ev dizini `<home>` olarak maskelendi).

## Özet

| Konu | Sonuç |
|---|---|
| Sürüm kimliği | Tek kaynak: `apps/web/package.json`. Paket oluşturucu uyuşmazlığı reddediyor. Hakkında satırında, altbilgide ve `RELEASE.json` içinde sürüm aynı: **1.3.0-rc.3**. |
| Next.js önbelleği | Kurulum klasörüne hiçbir şey yazılmıyor. Salt okunur kurulumdan başlatma PASS; kurulum klasöründe değişiklik `[]`. |
| Adaptör keşfi | Yenile başına `tshark -D` iki yerine **bir** kez çalışıyor. Otomatik keşif yok. |
| Yönetici/normal test | Test, token'ın ayrıcalığına göre gerçek Windows davranışını ölçüyor. Üç bağlamda da PASS (ayrıntı §4). |
| USB Demo Kit | Kit oluşturuldu: 40 dosya, 28 MB. `verify-kit` 0 sorun, kit taraması 0 bulgu. |
| Lisans | **CIC-IDS2017 kesitlerinin yeniden dağıtım şartı doğrulanamadı.** Bu kesitler kite konmadı; ayrıntı §6 ve §9. |
| Testler | Backend 628 PASS / 17 SKIP; Vitest 676 PASS; tsc 0 hata; ESLint 0 uyarı. Kabul koşusu **21/21 PASS**. |

---

## 1. Sürüm kimliği

### Sorun
rc2 paketinin adı `v1.3.0-rc2` idi, ancak arayüz "Build 1.0.0-rc.2" gösteriyordu. Sürüm bilgisi iki ayrı yerde tutuluyordu.

### Çözüm
**Tek kaynak** `apps/web/package.json` içindeki `version` alanıdır. Biçim SemVer: `X.Y.Z` veya `X.Y.Z-rc.N`.

- **Arayüz:** Next.js derlemesi sürümü bu dosyadan okuyor (mevcut `publicEnv.version`).
- **Sunucu:** `release_version.py` (yeni) aynı dosyayı okuyor.
  - Paket içinde yalnız paketlenmiş arayüzün `package.json` dosyasına bakıyor.
  - Paket dışına hiç bakmıyor.
  - Okuduğu değeri `/api/v1/health/ready` yanıtında `version` alanı olarak döndürüyor.
- **Paket (`build.py`):** Üç kontrol yapıyor:
  1. Paketlenmiş arayüzün sürümü kaynak sürüme eşit olmalı; değilse `ReleaseVersionError`.
  2. Paket köküne `RELEASE.json` yazıyor. İçeriği: şema, ürün, sürüm, etiket `v1.3.0-rc3`, arşiv adı.
  3. `--archive-name` sürümle uyuşmuyorsa çıkış kodu 2 ile duruyor; hiçbir dosya üretmiyor. Örneğin bu kaynakta `…-v1.3.0-rc2-Windows.zip` adı reddediliyor.
- **Arayüz kontrolü:** Durum panelinde yeni bir **Hakkında** satırı var ve arayüz ile sunucu sürümünü yan yana gösteriyor. İkisi farklıysa TR/EN uyarı çıkıyor.

### Sürüm değeri (karar sizin)
- `1.0.0-rc.2` → **`1.3.0-rc.3`** yapıldı.
- **Gerekçe:** rc1/rc2 paketleri değiştirilemediği için bir sonraki aday rc3 olmalı.
- **Kapsam:** rc1/rc2 içerikleri değişmedi; yalnız kaynak sürüm değişti.
- **Nihai etiket:** `1.3.0` olacaksa yalnız bu tek alan değiştirilir.

### Doğrulama
- **Birim testleri:** `test_release_version.py` (yeni) ve `status-version.test.tsx` (yeni). Kapsadıkları:
  - eşleşme;
  - uyuşmazlık uyarısı;
  - bozuk sürümün reddedilmesi;
  - `null` sürümde "bilinmiyor" gösterilmesi;
  - rc2 arşiv adının reddedilmesi.
- **Kabul koşusu:**
  - `RELEASE.json`, paketlenmiş arayüz ve `readiness.version` üçü de `1.3.0-rc.3`.
  - Hakkında satırı TR/EN'de `ui = api = 1.3.0-rc.3`; uyuşmazlık uyarısı yok.
  - Altbilgi TR: "Sürüm 1.3.0-rc.3"; EN: "Build 1.3.0-rc.3".

## 2. Next.js cache çözümü

### Bulgu
Next.js 16.4.6 standalone sunucu çalışırken kurulum klasörüne iki yoldan veri yazıyordu:

| Yazma yolu | Neden | Konum |
|---|---|---|
| Route cache | `experimental.isrFlushToDisk` varsayılan olarak açık | `…/server/route-cache/APP_ROUTE/<hash>/$/icon.svg.body/.meta` |
| Görüntü optimizasyon önbelleği | Ana sayfa `next/image` kullanıyor | `distDir/cache/images` |

Salt okunur bir kurulumda bu yazmalar başarısız olur. Yazılabilir bir kurulumda ise kurulum klasörünü kullanıcı verisiyle kirletir.

### Çözüm
- **`next.config.ts`:** Yalnız Windows canlı derlemesinde iki ayar eklendi:
  - `experimental.isrFlushToDisk: false`: route cache bellekte kalır.
  - `images.unoptimized: true`: görüntü önbelleği tutulmaz; görseller zaten yerel ve küçük.
- **Veri konumu:** Hiçbir veri AğNöbet'in güvenli kullanıcı veri dizinine de taşınmadı. Önbellek diske hiç yazılmıyor; bu yüzden yeni bir veri konumu gerekmedi.
- **Paket oluşturucu:** Yeni `check_no_runtime_disk_cache()` paketlenmiş `server.js` içindeki nextConfig'i okur. İki ayardan biri eksikse paketlemeyi durdurur. 4 negatif testi var.

### Doğrulama
- **Hazırlık:** Paket yalnız stage klasörüne hazırlandı; ZIP üretilmedi. Paket politikası PASS: 3.451 dosya, 5 pinli PCAP.
- **Salt okunur kopya:** Stage klasörü bir test klasörüne kopyalandı. Yalnız bu test klasörüne geçerli kullanıcı için bir yazma/dizin oluşturma DENY ACE'si eklendi. Yazma ve dizin oluşturma denemesi reddedildi (`installWritable: false`).
- **Kabul koşusu:** AğNöbet bu salt okunur kurulumdan başlatıldı:
  - 56 ekran açıldı (TR/EN, masaüstü/mobil).
  - Kapanış temiz.
  - Başlangıç ve bitiş envanteri arasında **kurulum klasörü değişikliği `[]`**.
- **Temizlik:** Test sonrası DENY ACE kaldırıldı. Sistem genelinde ACL değişmedi.
- **Profiller:** Mevcut 50 profile ve Faz 4C profiline dokunulmadı. Kabul koşusu yeni ve ayrı bir test profili kullandı.

## 3. Adaptör keşfi

### Kök neden
Elle Yenile'ye her basışta `capture.discover()` `tshark -D` çalıştırıyordu. Ardından çağrılan `lab_adapter()` aynı listeyi almak için `tshark -D` komutunu bir kez daha çalıştırıyordu. Her `tshark -D` ayrıca bir `dumpcap -D -Z` alt süreci başlatır.

### Çözüm
- `discover()` listeyi bir kez alıp `lab_adapter(listing, dumpcap)` fonksiyonuna parametre olarak veriyor.
- Değişmeyenler:
  - otomatik keşif;
  - izin, RBAC, Origin, CSRF ve Npcap kontrolleri;
  - yakalama başlatma akışı.
- Yeni bir yakalama veya PCAP üretilmiyor.

### Doğrulama
- **Birim testi:** `test_one_refresh_lists_interfaces_once` tam olarak bir `tshark -D` bekliyor. Bu test HEAD'deki kodla **FAIL**, yeni kodla PASS veriyor.
- **Kabul koşusu:** Süreç başlangıçları `Win32_ProcessStartTrace` ile kaydedildi.

| | rc2 | Faz 4J |
|---|---|---|
| Başlangıçta keşif | yok | yok |
| Yenile'ye basmadan keşif | yok | yok |
| Tek Yenile | 2 × tshark, 4 × dumpcap | **1 × tshark** (+1 alt dumpcap), 2 × `dumpcap -i <dev> -L` (fiziksel + lab) |
| Yenile sonrası çalışan süreç | yok | yok |
| Profilde yakalama dosyası | yok | yok |

## 4. Yönetici/normal test değerlendirmesi

### Kök neden
`test_real_windows_refuses_a_foreign_owner_too` testi yönetici oturumunda FAIL veriyordu. Bu bir kod hatası değil, Windows'un gerçek davranışıdır. Token'da **SeRestorePrivilege etkinse**, Windows `CreateDirectoryW` çağrısında başka bir kullanıcının SID'ini sahip olarak kabul eder. Git Bash (MSYS) yükseltilmiş süreçlerde bu ayrıcalığı etkinleştiriyor. PowerShell'de ise ayrıcalık token'da var ama kapalıdır.

### Düzeltme
- **Kapsam:** Test gevşetilmedi. Gerçek profil güvenlik sözleşmesi de değişmedi.
- **İki ayrı test:** Test, token'daki ayrıcalığı açıkça ayarlayan iki teste bölündü:
  1. **`…refuses_a_foreign_owner_without_restore_privilege`**
     - Ayrıcalık varsa test boyunca kapatılır; test sonunda eski durumuna döner.
     - Beklenen: `profile_create_failed` ve dizin oluşmaz.
     - Her bağlamda çalışır.
  2. **`…honours_an_enabled_restore_privilege`**
     - Ayrıcalık token'da yoksa SKIP olur.
     - Varsa etkinleştirilir. Windows'un yabancı sahipli dizini oluşturduğu doğrulanır.
     - Uygulamanın kendi kontrolü (`user_sid_mismatch`) bu durumda bile reddeder.

### Sonuçlar (ayrı ayrı)

| Bağlam | Token | `test_secure_profile.py` | Tüm backend |
|---|---|---|---|
| Yönetici, Git Bash | Administrators etkin, SeRestore **etkin** | 36 PASS | 628 PASS, 17 SKIP |
| Yönetici, PowerShell | Administrators etkin, SeRestore var ama kapalı | 36 PASS (yabancı sahip testleri ayrıca 2/2) | 628 PASS, 17 SKIP |
| Normal token (`runas /trustlevel:0x20000`) | Administrators **yalnız deny**, SeRestore **yok** | 35 PASS, **1 SKIP** (ayrıcalık yok, gerekçesi yazılı) | 626 PASS, 19 SKIP |

**Not:** Normal token'ın bütünlük etiketi yine **Yüksek** (S-1-16-12288). Bu, ayrı bir standart kullanıcı hesabıyla yapılan bir test kadar kesin değildir; bkz. §9.

## 5. USB kit klasör yapısı

- **Kitin yeri:** `<home>\AgNobet-Phase4J-20261212\AGNOBET-DEMO-KIT\`. Repo dışında oluşturuldu; USB'ye kopyalanmaya hazır.
- **Oluşturma komutu:** `build_demo_kit.py --include-pcap --pdf`.
- **Boyut:** 40 dosya, 28 MB.

```
AGNOBET-DEMO-KIT/
├─ README-TR.md / README-EN.md
├─ MANIFEST-SHA256.txt               ← kitteki her dosyanın SHA-256 değeri
├─ docs/                             ← .md + .html (+ sunum rehberi .pdf)
│  ├─ SUNUM-REHBERI-TR               ← 10 adımlı, ≈14 dakikalık akış
│  ├─ DEMO-STUDIO-KULLANIM-TR        ← A–G sekmeleri
│  ├─ KAYIT-VE-SENARYO-KATALOGU-TR   ← katalogdan otomatik üretilir (10 senaryo, 5 kayıt)
│  ├─ GERCEK-VE-KAYITLI-ANALIZ-TR    ← gerçek / kayıtlı / replay / Shadow / canlı farkları
│  └─ LISANS-VE-VERI-KAYNAKLARI-TR
├─ pcap/
│  ├─ agnobet-lab-fixture.pcap, agnobet-detection-scenarios.pcap
│  ├─ RECORDINGS.json                ← 5 kaydın pini, boyutu, kaynağı, yeniden dağıtım durumu
│  └─ CITATION-CICIDS2017.txt
├─ scenarios/scenarios.json
├─ fallback/recorded-results.json + RECORDED-SHA256.txt
├─ evidence/                         ← rc2 ZIP sha256, build-result, verify-clean-install, gates, negative, secret-scan
├─ presentation/                     ← ayrıntılı Demo Studio rehberi + soru-cevap (.md/.html/.pdf)
├─ reports/                          ← 9 faz raporu (tarihsel kayıt; değiştirilmedi)
└─ scripts/verify-kit.ps1, check-readiness.ps1
```

### `build_demo_kit.py` değişiklikleri

- **Yeniden dağıtım kapısı (`REDISTRIBUTION`):**
  - PCAP baytları yalnız kaydı `verified` olan kayıtlar için kopyalanır.
  - CIC kesitleri `--include-pcap` ile bile **asla** kopyalanmaz.
  - `RECORDINGS.json` her kayıt için `redistribution`, `redistributionBasis`, `kitFile` ve `includedInKit` alanlarını içerir.
- **Kit dosya adları:** sentetik kayıtlar `agnobet-*.pcap`, CIC kayıtları kimlikleriyle `cicids2017-*.pcap`. CIC kayıtları kitte yalnız metadata olarak bulunur.
- **Yeni klasörler:** `docs/` (dört belge ve otomatik katalog; HTML çıktıları) ve `evidence/`.
- **Kit taraması `audit_kit()`:** Fail-closed çalışır; herhangi bir bulgu varsa kit oluşturma başarısız olur. Kontroller:
  - yalnız izinli dosya uzantıları;
  - yalnız izinli ve pinli PCAP; uzantısı değiştirilmiş PCAP da yakalanır;
  - paket politikasının sır kalıpları;
  - ev dizini yolu;
  - e-posta adresi;
  - `password=`, `token:` biçimli atamalar.
- **PDF:** Edge, geçici ve ayrı bir profille çalıştırılıyor. Böylece açık bir Edge oturumu işi devralıp PDF'i boş bırakamıyor.
- **HTML dönüştürücü:** Alıntı/not blokları, numaralı listelerin devam etmesi ve iç içe maddeler eklendi.
- **`verify-kit.ps1`:**
  - Manifest kontrolüne ek olarak manifestte olmayan dosyaları raporlar.
  - Her PCAP'i `RECORDINGS.json` pinine karşı kontrol eder.
  - İzinsiz veya eksik PCAP'te hata verir.
  - Dosya ASCII olarak kaldı.
- **`test_demo_kit.py`:** 4 testten **14 teste** çıktı. Yeni testler:
  - CIC'in hiç kopyalanmaması;
  - 7 negatif tarama testi;
  - HTML dönüştürücü.

### Kit doğrulaması
- **`verify-kit.ps1`:** `Dogrulanan: 40  Sorunlu: 0`, her iki PCAP için "pin OK".
- **Bozulmuş kopya testi:**
  - Değişiklik: bir belge değiştirildi ve ekstra bir PCAP eklendi.
  - Sonuç: `DEGISTI` ve `IZINSIZ PCAP` raporlandı; 2 sorun; çıkış kodu 1.
- **Kit taraması:** 42 dosya, 0 bulgu.
- **Faz 4I sır ve kişisel veri tarayıcısı:** 0 bulgu.
- **Kitte olmayanlar:** parola, token, kullanıcı profili, `soc-state` verisi.

## 6. PCAP SHA-256 ve lisans doğrulamaları

| Kayıt | SHA-256 | Bayt | Kaynak | Lisans doğrulaması | Kitte |
|---|---|---:|---|---|---|
| agnobet-lab-fixture | `4ee8ebddc4a1c0d9377aea1f504997a4d24a733e1f74078e7e34c7e86d6cf88c` | 3.136 | `agnobet_ingest.fixture.write_fixture` | Proje üretimi; üretici yeniden çalıştırıldı, **bayt bayt aynı** | **Evet** |
| agnobet-detection-scenarios | `30fd99cb5954f08422041f44e372a852fb66c9eda243a432e78a2060a2439ed5` | 27.669.512 | `agnobet_detector.scenario.write_scenarios` | Proje üretimi; üretici yeniden çalıştırıldı (4I-R), **bayt bayt aynı** | **Evet** |
| cicids2017-portscan | `6c529ee4a0e8994ae81399dfb512fc0cab955f12fd5fae77e7c4201cf26c3e84` | 146.412 | CIC-IDS2017 (UNB CIC) | Atıf zorunlu; **yeniden dağıtım şartı belirtilmemiş** | Hayır (metadata) |
| cicids2017-dos | `8fa08805822298763fb07480c454f75cb08f65715cdd89ece6a5a441c7f3acf4` | 27.574 | CIC-IDS2017 (UNB CIC) | aynı | Hayır (metadata) |
| cicids2017-ddos | `c9890ffa24ffe7e19416d174db556947e86eb69ad957011de0ae589534e7d974` | 1.224.534 | CIC-IDS2017 (UNB CIC) | aynı | Hayır (metadata) |

### CIC-IDS2017 lisans kontrolü
Yayıncının sayfası (`https://www.unb.ca/cic/datasets/ids-2017.html`) 2026-12-12'de yalnız okunarak incelendi; veri indirilmedi.

- **Atıf:** Sayfa kullanıcılardan Sharafaldin, Lashkari ve Ghorbani'nin ICISSP 2018 makalesine atıf yapmalarını istiyor.
- **Erişim:** Veri seti "araştırmacılara açık" olarak tanımlanıyor.
- **Yeniden dağıtım:** Sayfada yeniden dağıtım, yeniden yayımlama veya yansılama hakkında **hiçbir ifade yok**.
- **Repodaki eski iddia:** "Atıf koşuluyla yeniden dağıtım serbest" ifadesi bugün doğrulanamadı.

Faz talimatı açıktı: "PCAP dosyalarını yalnız kaynak ve lisans şartları doğrulanıyorsa --include-pcap ile dahil et." Bu nedenle CIC kesitleri **kite konmadı**. Kitte yalnız hash'leri, kaynakları ve atıf metni var.

**Düzeltilen doğrulanamayan iddialar:**
- `demo_studio.CIC_LICENSE`: Artık "atıf zorunlu; yayıncı yeniden dağıtım şartı belirtmiyor" diyor. Bu metin `RECORDINGS.json` ve arayüz kataloğu tarafından da kullanılıyor.
- Arayüzdeki `licenseCic` metinleri (TR/EN).
- Ayrıntılı rehberdeki ilgili soru-cevap satırı.
- Kitteki `CITATION-CICIDS2017.txt`.

**Değiştirilmeyenler:** Faz raporları tarihsel kayıttır ve değiştirilmedi. Kit README'si güncel ve bağlayıcı açıklama olarak `docs/LISANS-VE-VERI-KAYNAKLARI-TR.md` belgesini gösteriyor.

### Sunumda doğru anlatım için korunan kurallar
- **Sentetik kayıtlar:** "Sentetik lab trafiği" olarak etiketli; gerçek saldırı kaydı olarak sunulmuyor.
- **CIC kesitleri:** Yalnız canlı IDS replay kanıtı olarak sunuluyor; Suricata/Zeek analizi gibi gösterilmiyor.
- **DDoS/Botnet:** Shadow Mode'da; canlı tespit yapıyormuş gibi anlatılmıyor.
- **Suricata aday imzaları:** Eski ve yeni adaylar etkinleştirilmedi. IDS kapıları değişmedi; kabul koşusunda yalnız PortScan canlı.

## 7. Sunum rehberi

`docs/SUNUM-REHBERI-TR` yaklaşık 14 dakikalık, istenen sırayla 10 adım içerir:

1. Amaç ve mimari
2. SOC Overview
3. Ağ telemetrisi
4. Normal trafik karşılaştırması
5. PortScan tespiti (offline replay; açıkça "replay" diye anlatılır)
6. Suricata ve Zeek kanıtları (kayıtlı sonuç; tarihi ve hash'i gösterilir)
7. Olay inceleme
8. Demo Studio
9. Güvenlik kapıları ve kanıt bütünlüğü
10. Sonuç ve sınırlar

**Güvenli akış:**
- Sunumdan önce kit doğrulaması ve salt okunur hazırlık kontrolü yapılır.
- AğNöbet yeni ve ayrı bir sunum profiliyle başlatılır.
- Sırayla: admin → Live → Offline replay → PORTSCAN (bir kez).
- "Bağdaştırıcıları yenile" ve "Yakalamayı Başlat" düğmelerine **basılmaz**.
- "Gerçek analiz çalıştır" isteğe bağlıdır; motorlar kurulu değilse kayıtlı sonuç etiketiyle gösterilir.
- İnternet ve gerçek yakalama gerekmez. Rehberde sorun giderme tablosu da var.

## 8. Test sonuçları

| Test | Sonuç |
|---|---|
| Backend pytest — yönetici, Git Bash | **628 PASS, 17 SKIP** |
| Backend pytest — yönetici, PowerShell | **628 PASS, 17 SKIP** |
| Backend pytest — normal token | **626 PASS, 19 SKIP** |
| Vitest | **676 PASS** (45 dosya) |
| TypeScript `tsc --noEmit` | 0 hata |
| ESLint `--max-warnings=0` | 0 uyarı |
| `test_demo_kit.py` | 14 PASS |
| Faz 4I negatif testleri (N1–N5, stage üzerinde) | 5/5 PASS |
| Paket politikası (stage) | PASS: 3.451 dosya, 5 pinli PCAP |
| Stage sır taraması | 1 bulgu: `password_assignment`. Bu, i18n çevirisindeki `password:"Password"` etiketi; rc2'de de aynı ve bilinen yanlış pozitif. |
| Kit taraması ve kit sır taraması | 0 bulgu |
| `verify-kit.ps1` | 40 doğrulandı, 0 sorun; bozulmuş kopyada 2 sorun ve çıkış kodu 1 (beklenen) |
| rc1/rc2 ZIP hash'leri | değişmedi |
| **Faz 4J kabul koşusu (salt okunur kurulum)** | **21/21 PASS** |

### Kabul koşusu kontrolleri
- launcher başlangıcı
- başlangıçta tshark/dumpcap yok
- yeni güvenli profil ACL'i
- API'de sürüm
- health/ready uyarısız
- giriş/çıkış ve yanlış parola 401
- RBAC ve CSRF
- yalnız PortScan canlı
- motor sağlığı salt okunur
- lab anahtarları False/False, Npcap PASS
- 5 kaydın hash'i ve kataloğu
- Demo Studio sağlığı
- offline replay canlı değil
- 56 ekran
- canlı "taranmadı" durumu
- Hakkında satırı ve altbilgide sürüm
- istek olmadan keşif yok
- açık Yenile yalnız listeleme yapar
- kurulum klasörü değişmedi
- temiz kapanış
- Suricata/Zeek/WSL/Docker yok

### Kabul koşusu ölçümleri
- **Başlangıç:** 9,4 sn.
- **Boşta bellek:** yaklaşık 160 MiB (python 37 MiB + node 123 MiB).
- **Kapanış:** Kapanıştan sonra süreç ve dinleyen port kalmadı; çıkış kodu 0.
- **Konsol hataları:** Kapanıştan sonra sayfanın yoklamasından gelen 3 `ERR_CONNECTION_REFUSED`. rc2 run3'te de aynı; beklenen davranış.

### Açıkça atlananlar
- **17 SKIP (yönetici bağlamları):**
  - Sebep: tamamı `real_engines_not_requested`.
  - Kapsam: gerçek Suricata/Zeek/WSL motor testleri.
  - Bu fazda motor başlatmak yasaktı.
- **Normal token'da +2 SKIP:**
  - Sembolik bağlantı oluşturma Geliştirici Modu gerektiriyor.
  - "SeRestore etkin" testi için ayrıcalık token'da yok.
- **Kabulde çalıştırılmayanlar:**
  - `DEMO-analyze-recording`: gerçek motorları başlatır.
  - `DEMO-pcap-upload`: yeni PCAP girdisi gerektirir.
- **Faz dışı tutulanlar:** Gerçek ağ yakalaması, PortScan üretimi ve yeni veri seti indirme yapılmadı.

## 9. Kalan engeller

1. **CIC-IDS2017 yeniden dağıtımı doğrulanamadı.** Bu, **sürüm engeli** olarak raporlanıyor.
   - **Kit:** Etkilenmedi; CIC baytları kite konmadı.
   - **Mevcut paketler:** rc1 ve rc2 paketleri bu üç kesiti `app/showcase/` altında **zaten içeriyor**. Paketler talimat gereği değiştirilmedi.
   - **Sonraki paket:** Paket politikası (`ALLOWED_PCAPS`) bu kesitlere hâlâ izin veriyor. Bir sonraki Windows paketi de bunları içerecek.
   - **Seçenekler (karar sizin):**
     - (a) UNB CIC'den yazılı yeniden dağıtım izni almak;
     - (b) nihai paketten bu üç kesiti çıkarıp CIC replay'i yalnız kullanıcının kendi indirdiği veriyle sunmak;
     - (c) yalnız akademik ve kapalı sunum kullanımıyla sınırlamak. Hukuki açıdan en zayıf seçenek budur.
2. **Sürüm etiketi.** Kaynak sürüm `1.3.0-rc.3` olarak ayarlandı. Nihai etiketin `1.3.0` olup olmayacağı sizin kararınız.
3. **Kabul edilen stage, lisans metni düzeltmesinden önce üretildi.**
   - Sunucudaki `CIC_LICENSE` metni stage'de hâlâ eski.
   - Kod değişikliği yalnız metin düzeltmesi; testleri yeniden çalıştırıldı ve geçiyor.
   - Nihai paket yeni kaynaktan üretilecek.
4. **Normal token testinin sınırı.** `runas /trustlevel:0x20000` Administrators grubunu "yalnız deny" yapıyor, ama bütünlük etiketi Yüksek kalıyor. Gerçek bir standart kullanıcı hesabında (Orta bütünlük) ayrıca doğrulama önerilir.
5. **Süreç komut satırları kaydedilemedi.** Keşif süreçleri izleyici bakmadan sonlandığı için komut satırları `<exited before lookup>` olarak kaydedildi. Sayım, ebeveyn ilişkisi ve isimler kesin; argümanlar ise birim testinden doğrulandı.
6. **Zeek sürüm ifadesi tutarsız.**
   - Ana sayfa "Zeek 9.0.1" diyor.
   - Sağlık kontrolü ve hazırlık betiği 9.0.2 pinini gösteriyor.
   - Kayıtlı koşular 9.0.1 ile üretildi.
   - Ayrıntılı rehber bunu açıklıyor, ancak ana sayfa metni nihai sürümde düzeltilmeli.
7. **Faz raporlarında eski lisans ifadesi.** Kitteki faz raporları tarihsel olarak "atıflı yeniden dağıtım" ifadesini içeriyor. Kit README'si güncel ve bağlayıcı belgeyi gösteriyor.

## 10. Nihai Windows sürümü için önerilen adımlar

1. **CIC kararını verin** (§9-1). Seçenek (b) seçilirse:
   - `ALLOWED_PCAPS` ve `demo_studio.RECORDINGS` içindeki CIC girdileri kaldırılır veya isteğe bağlı yapılır;
   - paket politikası testleri güncellenir.
2. **Nihai sürümü belirleyin:** `apps/web/package.json` → `1.3.0` veya `1.3.0-rc.3`. `build.py --archive-name` uyuşmazlığı zaten reddediyor.
3. **Ana sayfadaki Zeek sürüm metnini** pinle uyumlu hale getirin.
4. **Bu faz değişikliklerini inceleyip commit edin.** `.claude/launch.json` dosyası commit edilmemeli.
5. **Temiz bir ortamda nihai paketleri üretin:** Next derlemesi → `build.py` → ZIP.
6. **Kabulü yeniden çalıştırın:** `phase4j_acceptance.cjs` salt okunur kurulumda çalışmalı ve sürüm argümanı nihai değer olmalı. Ek kontroller:
   - Faz 4I negatif testleri;
   - temiz kurulum doğrulaması;
   - sır taraması.
7. **Gerçek bir standart kullanıcı hesabında** launcher ve `test_secure_profile.py` koşusu yapın.
8. **Demo kitini yeniden oluşturun:** `build_demo_kit.py --include-pcap --pdf --force`. `evidence/` klasörü nihai paketin kanıtlarını göstermeli; bunun için `EVIDENCE` listesi yeni kanıt klasörüne çevrilir. Ardından `verify-kit.ps1` çalıştırılır ve kit USB'ye kopyalanır.
9. **USB'de sunum provası:** `verify-kit.ps1` ve `check-readiness.ps1` çalıştırın, sonra `SUNUM-REHBERI-TR` akışını internet bağlantısı olmadan bir kez prova edin.

---

### Değişen dosyalar (commit edilmedi)
- **Sürüm:**
  - `apps/web/package.json`
  - `apps/web/src/lib/health.ts`
  - `apps/web/src/components/health/status-panel.tsx`
  - `apps/web/src/i18n/dictionaries/{tr,en}.ts`
  - `apps/web/src/components/health/status-version.test.tsx` (yeni)
  - `deploy/professional-live/release_version.py` (yeni)
  - `deploy/professional-live/test_release_version.py` (yeni)
  - `deploy/professional-live/build.py`
  - `deploy/professional-live/server.py`
  - `deploy/professional-live/test_readiness_and_showcase.py`
- **Önbellek:**
  - `apps/web/next.config.ts`
  - `deploy/professional-live/build.py`
  - `deploy/professional-live/test_build_runtime_modules.py`
- **Keşif:**
  - `deploy/professional-live/capture.py`
  - `deploy/professional-live/test_startup_discovery.py`
- **Test güvenilirliği:** `deploy/professional-live/test_secure_profile.py`
- **Lisans metni:**
  - `deploy/professional-live/demo_studio.py`
  - `apps/web/src/i18n/demo-studio.ts`
  - `apps/web/src/components/demo/demo-studio.test.tsx`
  - `docs/guides/AGNOBET_DEMO_REHBERI_TR.md`
- **Demo kit:**
  - `deploy/demo-kit/build_demo_kit.py`
  - `deploy/demo-kit/README-{TR,EN}.md`
  - `deploy/demo-kit/scripts/verify-kit.ps1`
  - `deploy/demo-kit/docs/*` (yeni, 4 belge)
  - `deploy/professional-live/test_demo_kit.py`
- **Kanıt ve rapor:**
  - `docs/evidence/phase4j-final-polish/` (yeni)
  - bu rapor
