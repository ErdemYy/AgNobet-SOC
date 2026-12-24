<p align="center"><img src="docs/assets/cover-tr.png" alt="AğNöbet: uyarının nedenini gösteren yerel ağ gözlemcisi" width="100%"></p>

<p align="center"><b>Türkçe</b> · <a href="README.en.md">English</a></p>

AğNöbet, izinli bir ağın **paket başlıklarına** bakar, şüpheli davranışı bulur ve **nedenini** gösterir: hangi koşul, hangi sınır, hangi ölçüm, neyi bilmiyoruz. Bilgisayarında çalışır, buluta veri göndermez ve hiçbir şeyi kendiliğinden engellemez. Kararı insan verir.

> **2.0.0-rc.5 bir sürüm adayıdır.** Üretim kullanımı için onaylı değildir ve paket imzalı değildir. Tespit başarısı bağımsız etiketli veriyle ölçülmedi; bu yüzden burada başarı yüzdesi yoktur.

## İçindekiler

[Ekranlar](#ekranlar) · [Neyi görür, neyi göremez?](#neyi-görür-neyi-göremez) · [Hızlı başlangıç](#hızlı-başlangıç) · [Nasıl çalışır?](#nasıl-çalışır) · [Yapay zekâ](#yapay-zekâ-denendi-ve-elendi) · [Gizlilik ve güvenlik](#gizlilik-ve-güvenlik) · [Geliştirme](#geliştirme) · [Sınırlar](#sınırlar)

## Ekranlar

Görüntülerdeki veri kurgulanmıştır; gerçek bir ağdan alınmadı.

| | |
|---|---|
| ![Komuta Merkezi](docs/assets/gallery/03-komuta-tr.png) **Komuta Merkezi.** Çalışıyor mu, bakmam gereken bir şey var mı, kurallar sağlıklı mı? | ![Canlı trafik](docs/assets/gallery/04-canli-tr.png) **Canlı trafik.** Ölçülmeyen saniye boş kalır, sıfır çizilmez. |
| ![Alarm ayrıntısı](docs/assets/gallery/07-alarm-tr.png) **Alarm ayrıntısı.** Koşul, sınır ve ölçülen değer yan yana. | ![13 tehdit sınıfı](docs/assets/gallery/10-kapsam-tr.png) **13 tehdit sınıfı.** Hangisi doğrudan aranır, hangisinde yalnız gösterge var, hangisi desteklenmez. |
| ![Kayıtlı sensörler](docs/assets/gallery/08-sensorler-tr.png) **Sensörler.** Suricata ve Zeek yalnız kayıtlı dosyada; canlı kapısı kapalı. | ![AI Analisti](docs/assets/gallery/09-ai-tr.png) **AI Analisti.** Hangi modeller denendi, neden elendi? |

<details><summary>Giriş, tanıtım, telefon ve tablet ölçüsü</summary>

| | |
|---|---|
| ![Giriş](docs/assets/gallery/01-giris-tr.png) Giriş | ![Tanıtım](docs/assets/gallery/02-tanitim-tr.png) İlk giriş tanıtımı |
| ![Telefon](docs/assets/gallery/11-mobil-tr.png) Telefon ölçüsü (taklit edildi) | ![Tablet](docs/assets/gallery/12-tablet-tr.png) Tablet ölçüsü (taklit edildi) |

</details>

## Neyi görür, neyi göremez?

13 tehdit sınıfının **1'i** doğrudan aranır, **7'sinde** kısmi gösterge vardır, **2'si** araştırmadadır, **3'ü** desteklenmez. Aynı tablo uygulamanın içinde de yazar.

| Durum | Sınıflar | Ne demek? |
|---|---|---|
| Destekleniyor | Hızlı TCP port taraması | Kural bu davranışı doğrudan arar. Yakalama oranı bildirmez |
| Kısmi gösterge | DoS, DDoS, kimlik doğrulama suistimali, DNS tünelleme, DGA, C2 beaconing, veri sızdırma | Davranışın bir izi görülür, adı kesin konamaz |
| Araştırma | Yanal hareket, olağandışı davranış | Yalnız çevrimdışı deney |
| Desteklenmiyor | Botnet, ARP sahteciliği, şüpheli MITM | Gereken ölçüm yok |

Ayrıntı ve kanıt: [tespit kapsam matrisi](docs/v2/DETECTION_COVERAGE_MATRIX_FINAL.md). Uygulama yalnız **bu bilgisayarın gördüğü** trafiği görür; aynı modemdeki diğer cihazları görmez.

## Hızlı başlangıç

### Windows uygulaması

Gerekenler: Windows 11 (64 bit), başlangıçta en az 3,5 GB boş bellek. Canlı izleme için ayrıca [Npcap](https://npcap.com) ve [Wireshark](https://www.wireshark.org) gerekir; bunlar pakette yoktur. Docker ve internet gerekmez.

1. [Sürümler](https://github.com/ErdemYy/AgNobet-SOC/releases) sayfasından ZIP dosyasını ve `SHA256SUMS` dosyasını indir.
2. Özeti karşılaştır: `Get-FileHash .\Agnobet-2.0.0-rc.5-Windows.zip`
3. ZIP'i kalıcı bir klasöre çıkar ve `Agnobet-Professional-SOC.cmd` dosyasını aç. Paket imzasız olduğu için Windows yayımcıyı "bilinmiyor" diye gösterir.
4. İlk açılışta `admin` ve `analyst` parolaları pencerede **bir kez** yazar. Kaydet.
5. Tarayıcıda açılan sayfadan gir. İzleme kapalı gelir; kendi ağın için izni sen verip başlatırsın.

Masaüstü simgesi istersen: `.\Agnobet-Professional-SOC.cmd --install-shortcut`. Ayrıntı: [kullanım kılavuzu](docs/WINDOWS_KULLANIM_TR_EN.md).

**Tabletten izlemek istersen** sürüm sayfasındaki `AgNobet-Tablet-v2.0.0-rc.5.apk` dosyasını kur. Tablet, bilgisayardaki sayfaları kendi özel ağın üzerinden **salt okunur** gösterir. [Adımlar](docs/WINDOWS_KULLANIM_TR_EN.md#tablet-ile-takip-isteğe-bağlı).

### Docker ana sistemi

Ayrı bir kurulumdur; Windows uygulamasına **bağlı değildir**. PostgreSQL ve Redis kullanır, Suricata ile Zeek'in çözümlediği yetkili kayıtları işler. Yapılandırma örnektir, üretim onaylı değildir: [`deploy/production-example`](deploy/production-example). Farklar: [yetenek tablosu](docs/v2/EDITIONS_CAPABILITY_TABLE.md).

### 1.6.0'dan geçiş

- **Windows uygulaması:** yeni bir klasöre çıkar, eskisini silme. İlk açılıştan önce eski sürümü kapat ve profil klasörünü (`%LOCALAPPDATA%\AgNobet\ProfessionalLive`) kopyala. `.cmd` dosyası aynı profili kullanır; hesaplar ve alarmlar taşınır, 1.6.0'a dönünce de okunur.
- **Docker ana sistemi:** önce yedek al. Üç yeni geçiş (`0010`–`0012`) `alembic -c apps/api/alembic.ini upgrade head` ile kurulur; yalnız tablo, sütun ve bir dizin ekler.

## Nasıl çalışır?

```mermaid
flowchart LR
  A["Yakalama<br/>ilk 128 bayt"] --> B["Maskeleme<br/>adres → etiket"] --> C["Pencere<br/>10 veya 60 sn"] --> D{"Ölçüm<br/>sağlam mı?"}
  D -- hayır --> X["Çekimser<br/>nedeni yazılır"]
  D -- evet --> E["8 kural"] --> F["Alarm<br/>300 sn içinde birleşir"] --> G["Olay"] --> H["Analist kararı"]
```

- **Sinyal, saldırı demek değildir.** Kural bir belirti bulur; doğrulamayı insan yapar.
- **Ölçülmeyen saklanmaz.** Sıfır, boş ve bilinmeyen ekranda ayrı görünür.
- **Veri kaynakları karışmaz.** Canlı ağ, laboratuvar, kayıt ve araştırma ayrı etiketlenir.

| Bölüm | İçerik |
|---|---|
| `apps/web` | Next.js arayüzü (Türkçe ve İngilizce) |
| `deploy/professional-live` | Windows uygulaması: başlatıcı, yakalama, sekiz kural, alarmlar |
| `apps/{api,ingest,detector,correlator,intel,ml}` | Docker ana sistemi |
| `research/{ai,detection,coverage,validation}` | Çevrimdışı deneyler; pakete girmez |
| `docs/v2`, `docs/evidence` | Tasarım, raporlar ve sayıların okunduğu kayıtlar |

## Yapay zekâ: denendi ve elendi

Üründe çalışan bir model yoktur; bütün canlı uyarıları açık kurallar üretir. Random Forest ve LightGBM, yayımlanmış kayıtlarla eğitildi. Yavaş taramada yalın sayımdan **daha çok** pencere buldular, ama normal cihazları da işaretlediler: 933 ve 114 olay. Eğitimden önce yazılan sınır 0'dı, bu yüzden ikisi de elendi. Kişisel trafik kullanılmadı. Bunlar geliştirme verisi sonucudur, başarı oranı değildir: [model kararı](docs/v2/MODEL_DECISION_FINAL.md).

## Gizlilik ve güvenlik

- Paketin en çok ilk 128 baytı okunur; ham paket diske yazılmaz.
- Adresler maskeli etikete çevrilir. Etiketin anahtarı her açılışta değişir.
- Sunucu yalnız `127.0.0.1` adresini dinler. İsteğe bağlı tablet köprüsü salt okunurdur, her açılışta kapalı gelir ve yalnız özel ağda, HTTPS ve eşleştirme koduyla açılır.
- Yönetici ve analist rolleri, CSRF ve kaynak denetimi vardır.
- Otomatik engelleme yoktur.

Yalnız kendi ağında veya yazılı izin aldığın ağda kullan. Açık bildirmek için: [SECURITY.md](SECURITY.md).

## Geliştirme

Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24+ ve pnpm 12 gerekir.

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile

pnpm typecheck && pnpm lint && pnpm test                         # web
cd deploy/professional-live && python -m pytest . -o addopts="--import-mode=prepend"   # Windows uygulaması
uv run pytest -m "not engines"                                   # ana sistem (PostgreSQL ve Redis ister)
```

Koşulan, atlanan ve engellenen testler ayrı yazılır: [test matrisi](docs/v2/TEST_MATRIX_FINAL.md). Katkı kuralları: [CONTRIBUTING.md](CONTRIBUTING.md). Değişiklikler: [CHANGELOG.md](CHANGELOG.md).

## Sınırlar

- Bağımsız etiketli doğrulama yok; kesinlik ve duyarlılık bildirilmez.
- 53 numaralı porta giden yoğun TCP trafiği için bir yanlış alarm adayı açık (B14).
- 24 saatlik fiziksel gözlem yapılmadı. Telefon ve tablet ölçüleri yalnız taklit edildi.
- Şifreli trafiğin içeriği görülmez; yalnız zamanlama, hacim ve bağlantı düzeni kullanılır.

## Katkı ve lisans

Bu bir eğitim ve araştırma projesidir. Kodun, testlerin ve belgelerin büyük bölümü yapay zekâ kod asistanlarıyla üretildi; commit kayıtlarında belirtilir. Kod [MIT](LICENSE) lisanslıdır. Üçüncü taraf varlıklar kendi lisanslarındadır: [NOTICE](NOTICE). Windows paketindeki bileşenlerin lisans metinleri paketin içindedir.
