<p align="center"><img src="docs/assets/cover-tr.png" alt="AğNöbet: uyarının nedenini gösteren yerel ağ gözlemcisi" width="100%"></p>

<p align="center"><a href="README.md">English</a> · <b>Türkçe</b></p>

<p align="center">
  <a href="https://github.com/ErdemYy/AgNobet-SOC/actions/workflows/ci.yml"><img src="https://github.com/ErdemYy/AgNobet-SOC/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/kod-MIT-1fb8a9" alt="Kod lisansı: MIT"></a>
</p>

AğNöbet, izlemeye yetkili olduğunuz ağın **paket başlıklarını** okur, şüpheli davranışı bulur ve **nedenini** gösterir: hangi koşul, hangi sınır, hangi ölçüm ve bilinmeyen ne. Tek bir Windows bilgisayarında çalışır, buluta veri göndermez, ağa tarama paketi yollamaz, hiçbir şeyi engellemez. Kararı insan verir.

**Çözdüğü sorun.** Güvenlik araçlarının çoğu bir şeyin yanlış olduğunu söyler, nedenini söylemez. AğNöbet ölçülen değeri sınırının yanına koyar, aynı görünen zararsız nedenleri yazar ve neyi göremediğini açıkça belirtir.

> **2.0.0-rc.17 bir sürüm adayıdır, üretim sürümü değildir.** Paket imzalı değildir. Bağımsız etiketli tek sınama bir sanal makineyi kapsar ve yakalama oranı vermeye yetmez; bu yüzden burada oran yoktur.

![Yerleşik güvenli deneme çalışırken ana ekran](docs/assets/gallery/03-home-tr.png)

## İçindekiler

[Özellikler](#özellikler) · [Ekranlar](#ekranlar) · [Mimari](#mimari) · [Paket işleme hattı](#paket-işleme-hattı) · [Tespit motorları](#tespit-motorları) · [Sekiz dedektör](#sekiz-davranışsal-dedektör) · [Modeller](#yapay-zekâ-modelleri) · [Canlı deney](#deneysel-canlı-analiz) · [Cihazlar](#cihazlar-ve-ağ-haritası) · [Windows](#windows-uygulaması) · [Tablet](#android-tablet) · [Teknolojiler](#teknolojiler) · [Veri](#veri-setleri-ve-araştırma) · [Kurulum](#kurulum) · [Klasörler](#klasör-yapısı) · [Testler](#test-ve-doğrulama) · [Sınırlar](#bilinen-sınırlar) · [Yol haritası](#yol-haritası) · [Lisans](#lisans-ve-atıflar)

## Özellikler

- **Açıklanan uyarı.** Her uyarı koşulu, sınırı, ölçülen değeri, zararsız olası nedeni ve sonraki adımı gösterir.
- **Sekiz açık kural**, 10 ve 60 saniyelik pencerelerde çalışır. Canlı uyarının tek kaynağı bunlardır.
- **Aynı kayıtta üç model:** Isolation Forest, LightGBM ve Autoencoder. Puan gösterirler, uyarı üretmezler.
- **Taramasız cihaz haritası.** Bu bilgisayarın zaten bildiklerinden çizilir; toplam bilinmiyorsa bunu yazar.
- **Boşluğu gizlemeyen ekran.** Ölçülmeyen değer boş kalır, sıfır gibi çizilmez.
- **Türkçe ve İngilizce**, bilgisayarda ve eşleştirilen Android tablette.

## Ekranlar

Görüntüler paketteki uygulamadan alındı. Trafik ve cihazlar **görüntüler için kurgulanmıştır**; hiçbiri gerçek bir ağa ait değildir.

| | |
|---|---|
| ![Canlı trafik](docs/assets/gallery/04-live-traffic-tr.png)<br>**Canlı trafik.** Hız, protokoller ve en yoğun maskeli adresler. | ![Ağ haritası](docs/assets/gallery/05-network-map-tr.png)<br>**Ağ haritası.** Çizgiler bu bilgisayar ile cihaz arasındaki trafiktir. |
| ![Kayıtlı analiz](docs/assets/gallery/07-recorded-analysis-tr.png)<br>**Kayıtlı analiz.** Üç gerçek model, yapay bir karışımı oynarken puanlar. | ![Üç model canlı](docs/assets/gallery/06-three-models-tr.png)<br>**Deneysel canlı analiz.** Puanlar ve eşikler aynı zaman ekseninde. |
| ![Uyarı merkezi](docs/assets/gallery/08-alert-centre-tr.png)<br>**Uyarı merkezi.** Hangi kural, hangi kanıt, hangi sınır. | ![Tehdit kapsamı](docs/assets/gallery/09-threat-coverage-tr.png)<br>**13 tehdit sınıfı.** Ne aranıyor, uygulama nerede kör? |

<details><summary>Giriş, tanıtım, dedektör sağlığı ve tablet</summary>

| | |
|---|---|
| ![Giriş](docs/assets/gallery/01-sign-in-tr.png)<br>Giriş | ![Tanıtım](docs/assets/gallery/02-introduction-tr.png)<br>İlk girişteki tanıtım |
| ![Dedektör sağlığı](docs/assets/gallery/10-detector-health-tr.png)<br>Hangi kurallar çalışıyor, verileri ne kadar iyi? | ![Tablet](docs/assets/gallery/11-tablet-home-tr.png)<br>Tablet boyutu |

</details>

## Mimari

Yayımlanan paket Windows uygulamasıdır. Docker, veritabanı ve internet bağlantısı istemez.

```mermaid
flowchart LR
  subgraph PC["Tek Windows bilgisayarı"]
    N["Npcap + dumpcap<br/>ilk 128 bayt"] --> P["Python sunucusu<br/>127.0.0.1:47632"]
    P --> R["Sekiz kural<br/>uyarı ve olay"]
    P -.->|sınırlı kuyruk| M["Üç model<br/>ayrı süreç"]
    P --> J[("Profil klasörü<br/>JSON dosyaları")]
    P <--> W["Next.js sayfaları<br/>127.0.0.1:47631"]
  end
  W --> B["Tarayıcı"]
  P <-->|"Sahibinin Tailscale<br/>ağında HTTPS"| T["Eklenen Android tablet"]
```

İkinci ve ayrı sürüm, birden çok sensör için Docker'da çalışır. Suricata ve Zeek'in çözdüğü kayıtlı dosyaları işler; örnek yapılandırmadır ve Windows uygulamasına bağlı değildir.

```mermaid
flowchart LR
  S["Suricata / Zeek<br/>kayıtlı dosya"] --> I["ingest"] --> Q[("Redis")] --> D["detector,<br/>correlator"] --> V[("PostgreSQL")] --> A["FastAPI"] --> U["Next.js"]
```

Ayrıntılı karşılaştırma: [iki sürüm](docs/v2/EDITIONS_CAPABILITY_TABLE.md).

## Paket işleme hattı

```mermaid
flowchart LR
  A["Tek ağ ve süre<br/>için izin"] --> B["Yakalama<br/>yalnız başlık"] --> C["Ayrıştırma<br/>adres, port, bayrak"] --> D["Kural pencereleri<br/>10 veya 60 sn"] --> E{"Veri yeterince<br/>iyi mi?"}
  E -- hayır --> X["Çekimser kal,<br/>nedenini yaz"]
  E -- evet --> F["Sinyal"] --> G["Uyarı<br/>300 sn içinde birleşir"] --> H["Kararı analist verir"]
```

Yakalama, bu ağı izleyebileceğinizi belirten süreli bir beyandan sonra başlar. Adresler saklanmadan ve gösterilmeden önce anahtarlı etikete çevrilir; anahtar her açılışta değişir. Ham paket diske yazılmaz.

## Tespit motorları

| Motor | Buradaki işi | Canlı uyarı |
|---|---|---|
| AğNöbet kuralları | Zaman pencerelerinde davranış sayar | **Evet, tek kaynak** |
| Suricata 8.0.8 | Kayıtlı dosyayı okur; içinde yalnız zararsız bir deneme kuralı var | Hayır |
| Zeek 9.0.2 | Kayıtlı dosyadan bağlantı günlüğü çıkarır | Hayır |
| Üç model | Aynı pencereleri deney olarak puanlar | Hayır |

Bu parçalar birlikte oy kullanmaz. Bir model puanı ya da Suricata sonucu, kuralın kararını değiştirmez.

## Sekiz davranışsal dedektör

| Dedektör | Pencere | Neye bakar? |
|---|---|---|
| Port taraması | 10 sn | En az 20 port veya 20 bilgisayar, az cevap |
| Tekrarlanan giriş denemeleri | 60 sn | SSH, RDP, FTP veya Telnet'e en az 10 bağlantı |
| Düzenli bağlantılar | geçmiş | 10 sn ile 1 saat arasında neredeyse eşit aralıklı en az 8 bağlantı |
| Olağan dışı DNS soruları | 60 sn | Uzun ve rastgele adlar ya da var olmayan çok sayıda ad |
| Dışarıya büyük veri | 60 sn | En az 8 MiB gönderim, alınanın 20 katı |
| Tek kaynaktan yoğun paket | 10 sn | En az 2.000 paket ve ACK'siz 100 SYN |
| Yoğun UDP veya ICMP | 10 sn | Yüksek hızda istenmemiş, neredeyse yanıtsız paket |
| Çok kaynaktan yoğun paket | 10 sn | En az 20 kaynaktan 3.000 istenmemiş paket |

Birlikte 13 tehdit sınıfının 8'ine bakarlar: **1** sınıf doğrudan aranır (hızlı TCP port taraması), **7** sınıfın kısmi göstergesi vardır. **2** sınıf araştırmadadır, **3** sınıf desteklenmez (botnet, ARP sahteciliği, ortadaki adam). Uygulama aynı tabloyu gösterir.

## Yapay zekâ modelleri

| Model | Neden öğrendi? | Fikir |
|---|---|---|
| Isolation Forest | Bir ofis bilgisayarının normal trafiği | Sıra dışı nokta az sayıda rastgele kesikle ayrılır |
| LightGBM | Beş ofis bilgisayarı ve etiketli zararlı trafik | Birbirini düzelten çok sayıda küçük ağaç |
| Autoencoder | Aynı normal trafik | Yeniden kuramadığı şey sıra dışıdır |

Üçü de 10 saniyelik pencere başına aynı 22 sayıyı okur. **120 yapay karışımda** (temiz kayda eklenen zararlı kayıt) sekiz kural 72'sini, modeller modele ve tohuma göre 96–108'ini fark etti. Ama temiz trafiği de fazla sık işaretlediler. Deneyden önce yazılan kabul koşullarını hiçbiri karşılamadı; **hiçbiri onaylı değildir** ve uyarı üretemez. Bunlar geliştirme sonucudur, yakalama oranı değildir: [model kartları](docs/v2/MASTER_13_MODEL_KARTLARI.md), [bağımsız kayıtlar](docs/v2/MASTER_14D_MODEL_COMPARISON.md).

> **Bu üç modelin dosyaları ve örnek kayıtlar depoda ve yayım paketinde yoktur.** Onlar olmadan kayıtlı ve canlı model sayfaları bunu yazar; izleme ve sekiz kural normal çalışır. Pakette yalnız yüklenen bağlantı günlükleri için UNSW-NB15 ile eğitilmiş iki eski model vardır (akademik araştırmada serbest, ticari kullanım yazarların iznini ister). Canlı izlemeye karışmazlar.

## Deneysel canlı analiz

Ders için üç model, süren oturumu 15 veya 30 dakika puanlayabilir. Paket özetinin bir kopyası sınırlı bir kuyrukla ayrı sürece gider, kurallar beklemez. Kuyruk dolarsa pencere atlanır ve sayılır. İzin kodda sabittir, 7 Ocak 2027'de biter; uygulama kendiliğinden uzatmaz.

## Cihazlar ve ağ haritası

Cihaz bilgisi üç edilgen kaynaktan gelir: bu bilgisayarın trafiği, Windows'un zaten tuttuğu komşu önbelleği ve isterseniz modeminizden aldığınız istemci listesi. Hiçbir adres yoklanmaz. "17 cihaz gözlemlendi" ile "toplam bilinmiyor" aynı anda doğru olabilir; toplam yalnız güncel ve tam bir listeyle yazılır. İsteğe bağlı cihaz hafızası adres saklamaz ve her ağı ayrı tutar.

## Windows uygulaması

- Python ve Node.js içindedir; sisteme bir şey kurulmaz. Npcap'i siz kurarsınız.
- Kendi süreçleri 1.152 MB ortak bellek sınırı kullanır. Bellek azalınca önce deneysel modeller kapanır, izleme sürer; daha da azalırsa uygulama güvenli biçimde kapanır ve nedenini yazar.
- Yönetici ve analist rolleri, scrypt ile saklanan parolalar, CSRF ve kaynak denetimi, işlem kaydı.

## Android tablet

Tablet uygulaması (2.0.0-rc.15, hâlâ geçerli) bilgisayardaki sayfaları açar. Bir kez kodla eklenir. Bilgisayara kendi Tailscale ağınız üzerinden HTTPS ile ulaşır; yalnız aynı hesabın tableti yanıt alır. Kendisi analiz yapmaz.

## Teknolojiler

Python 3.12 · TypeScript · Next.js 16 · React 19 · Npcap ve dumpcap · Suricata · Zeek (WSL 2) · scikit-learn · LightGBM · NumPy · Java (Android) · Tailscale · PostgreSQL 17, Redis 8, FastAPI ve Docker (sunucu sürümü) · pytest, Vitest, Playwright, Ruff, mypy, ESLint, GitHub Actions

## Veri setleri ve araştırma

Eğitim ve testte **CICIDS2017** (normal ofis trafiği) ve **IoT-23** (zararlı kayıtlar) bölümleri kullanıldı; **CTU-SME-11** bir kez bağımsız sınama için okundu. İki eski bağlantı günlüğü modeli UNSW-NB15 ile eğitildi. Veri setleri burada dağıtılmaz, kendi koşulları geçerlidir. Deney planları çalıştırmadan önce yazıldı, reddedilen modeller kayıtta durur. Başlangıç: [veri raporu](docs/v2/MASTER_14B_VERI_RAPORU.md), [kayıtlı analiz](docs/v2/MASTER_14D_REPLAY.md).

## Kurulum

**Gerekenler:** Windows 11 (64 bit) ve açılışta yaklaşık 3,5 GB boş bellek. Canlı izleme için ayrıca [Npcap](https://npcap.com), [Wireshark](https://www.wireshark.org) (`dumpcap` için) ve yönetici izni.

1. ZIP dosyasını ve `SHA256SUMS` dosyasını [Releases](https://github.com/ErdemYy/AgNobet-SOC/releases) sayfasından indirin.
2. Özeti karşılaştırın: `Get-FileHash .\Agnobet-2.0.0-rc.17-Windows.zip`
3. Kalıcı bir klasöre çıkarın ve `Agnobet-Professional-SOC.cmd` dosyasını açın. Paket imzasız olduğu için Windows bilinmeyen yayımcı uyarısı gösterir.
4. İlk açılışta pencere `admin` ve `analyst` parolalarını **bir kez** gösterir. Kaydedin.
5. Açılan sayfada giriş yapın. Kendi ağınıza izin verene kadar izleme kapalıdır. Önce denemek için yerleşik güvenli denemeyi kullanın; trafiği bilgisayardan çıkmaz.

Masaüstü simgesi: `.\Agnobet-Professional-SOC.cmd --install-shortcut`. Ayrıntı: [kullanım kılavuzu](docs/WINDOWS_KULLANIM_TR_EN.md). Eski sürüme dönmek için onun klasörünü silmeyin; ikisi aynı profili kullanır.

**Kaynaktan**

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm typecheck && pnpm lint && pnpm test
cd deploy/professional-live && python -m pytest . -o addopts="--import-mode=prepend"
```

Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24+ ve pnpm 12 gerekir. Docker sürümü: [`deploy/production-example`](deploy/production-example).

## Klasör yapısı

| Klasör | İçerik |
|---|---|
| `apps/web` | Sayfalar (Next.js, Türkçe ve İngilizce) |
| `deploy/professional-live` | Windows uygulaması: başlatıcı, yakalama, sekiz kural, uyarılar, cihazlar, tablet bağlantısı |
| `apps/tablet-android` | Tablet uygulaması (Java) |
| `apps/{api,ingest,detector,correlator,intel,ml}` | Docker sürümü |
| `research/{ai,detection,coverage,validation}` | Çevrimdışı deneyler |
| `docs/v2`, `docs/evidence` | Tasarım, raporlar ve sayıların dayandığı kayıtlar |

## Test ve doğrulama

| Ne | Sonuç |
|---|---|
| Windows sunucu testleri | 1.607 geçti, 24 atlandı (rc.16) |
| Web testleri | 1.344 geçti (rc.16) |
| Windows'ta tarayıcı denemeleri | 63/63 (rc.16) |
| Sekiz kural, 34 kayıtlı girdi | Önceki sürümle aynı kararlar: 2.119 sinyal, 207 uyarı |
| Hazır rc.17 paketinde kayıtlı modeller | Araştırma koduyla aynı sayılar |

rc.17 iki uyarı metnini, bir sürüm yazısını ve biçimi değiştirir; ilgili testler yeniden çalıştırıldı, [CI](https://github.com/ErdemYy/AgNobet-SOC/actions) her gönderimde çalışır. Bu denetimler yazılımın yazıldığı gibi çalıştığını gösterir. Kaç gerçek saldırıyı bulacağını **göstermez**.

## Bilinen sınırlar

- Yalnız çalıştığı bilgisayarın trafiğini görür; diğer cihazların kendi arasındaki trafiği görmez.
- Şifreli içerik görünmez; yalnız zaman, miktar ve bağlantı düzeni kullanılır.
- Kurallar bağımsız etiketle yalnız bir kayıtta sınandı (CTU-SME-11, tek sanal makine): 22 saldırı döneminin 2'sinde, saldırı sürerken ya da bir dakika sonrasına kadar uyarı çıktı. Genel bir precision veya recall iddiası yoktur.
- TCP 53'e giden yoğun bir trafik (B14) açıklanamadı ve *çözülmedi* olarak durur.
- Pencereler paket zamanıyla kapanır; sessiz ağda karar bir sonraki paketi bekler.
- Saatler süren çalışma ölçülmedi. Paket imzalı değildir.

## Yol haritası

1. Kuralları başkasının etiketlediği daha çok trafikle ölçmek.
2. Bir model yeniden düşünülmeden önce tek bilgisayarın normalini haftalarca öğrenmek.
3. Ağın daha fazlasını gören bir noktaya sensör koymak.

## Lisans ve atıflar

Bu, Erdem Yiğitsoy'un eğitim ve araştırma projesidir. Kodun, testlerin ve belgelerin çoğu yapay zekâ kod asistanlarıyla üretildi; commit'lerde yazar. Kod [MIT](LICENSE) lisanslıdır. Üçüncü taraf varlıklar kendi lisanslarını korur: [NOTICE](NOTICE). Windows paketindeki bileşenlerin lisans metinleri paketin içindedir. Veri setleri: CICIDS2017 (Canadian Institute for Cybersecurity), IoT-23 ve CTU-SME-11 (Stratosphere Laboratory, Prag Çek Teknik Üniversitesi).

Yalnız kendi ağınızda veya yazılı izinle kullanın. Güvenlik açığı bildirimi: [SECURITY.md](SECURITY.md). Katkı: [CONTRIBUTING.md](CONTRIBUTING.md). Değişiklikler: [CHANGELOG.md](CHANGELOG.md).
