# MASTER-08 · Yeni arayüz: sonuç

25 Aralık 2026 · Dal `master-08/akis` (yerel) · Başlangıç `4161c48` · Paketin kaynak commit'i `d8c3ff2` · Sürüm `2.0.0-rc.7`

[Hangi işlev nereye gitti?](MASTER_08_FUNCTION_MAP.md) · [API alanları](MASTER_08_API_READINESS.md) · [Tasarım sistemi](DESIGN_SYSTEM.md) · [Paketleme](MASTER_08_PACKAGING.md) · [Tarayıcı testleri](../../apps/web/WINDOWS_E2E.md)

## Kısa sonuç

Arayüz üç ana yere indi: **İzleme, Cihazlar, Tehditler**. Kalan her sayfa **Diğer** menüsünde. Hiçbir eski adres kaldırılmadı. Yeni arayüz yalnız yerel pakette var: kurulu sürüm ve masaüstü kısayolu **rc.6** olarak kaldı, hiçbir şey yayımlanmadı.

Görsel kabul kullanıcıdadır. Üretim onayı ve canlı model onayı verilmedi. Fiziksel ağda ve gerçek tablette hiçbir şey denenmedi.

## Sonuç satırları

| Satır | Sonuç | Kapsam ve kanıt |
|---|---|---|
| BACKEND_HOST | **PASS** | Web sunucusu yalnız `127.0.0.1:47631` adresine cevap verir, yabancı `Host` 421 alır. `web-host.test.ts` ve üretim derlemesinde tarayıcı testi. Son pakette üç istek de 421 aldı ([deneme kaydı](../evidence/master-08/package-checks.json)) |
| CI_RUFF | **PASS**, yerelde | `scripts/ruff_ratchet.py`: yeni bulgu 0. `apps` ve `packages`: 0 bulgu. CI bu dalda çalışmadı, çünkü dal gönderilmedi |
| SHADOW_LOAD | **PASS**, sınırı var | Kurmaca paketle sekiz koşu. Saniyede 8.000 pakete kadar kayıp yok; 20.000 yeni hedefte kuyruk doldu. [Kanıt](../evidence/master-08/shadow-layers.json) |
| V1_PARITY | **PASS** | 34 girdi, üçer tekrar: gölge ve envanter açık/kapalı kararlar aynı, 34 özet MASTER-07 ile de aynı. Doğruluk ölçüsü değildir. [Kanıt](../evidence/master-08/v1-parity-on-off.json) |
| INVENTORY | **PASS**, kurmaca kayıtla | Ekran yalnız okuma API'sini kullanır. Windows komşu belleği gerçek ağda **NOT_RUN** |
| AI_DIAGNOSIS | **PASS**, arayüzde | Kapalı, engelli, puan yok ve eski sunucu durumları ayrı anlatılır. Canlıda model yok |
| UI_COVERAGE | **PASS** | 20 sayfa, altı ekran boyutu; ayrıca giriş ve hata ekranları. İşlevlerin tamamı [haritada](MASTER_08_FUNCTION_MAP.md) |
| LANGUAGE | **PASS** | 20 sayfa TR ve EN; ham kod, boş değer ve kesin güvenlik vaadi aranır. Anadili İngilizce olan biri okumadı |
| ACCESSIBILITY | **PASS**, otomatik kapsamda | 25 renk çifti, %200 yakınlaştırma, dokunma alanı, tek ana başlık, hareket ayarı. Ekran okuyucuyla ve gerçek kullanıcıyla **NOT_RUN** |
| E2E | Windows **36 / 36** · sunucu sürümü **190 / 190** | Gerçek yerel API, kurmaca trafik kaydı, geçici profil |
| PACKAGE_BUILD | **PASS** | `Agnobet-2.0.0-rc.7-Windows.zip`, 107.757.752 bayt, SHA-256 `75e7693de3243be2e8904ea52dc6065c60eb1c0763fc761d104cdcfdc18eec64` |
| PACKAGE_SMOKE | **PASS**, 12 / 12 | Son ZIP'in açılmış hâli, her denemede yeni profil. `smoke` ve `synthetic` ilk denemede 10 GiB boş alan şartında durdu; yer açılınca şart değişmeden geçti. [Kanıt](../evidence/master-08/package-checks.json) |
| PHYSICAL | **NOT_RUN** | Ayrı izin ister |
| MODEL_APPROVAL | **Yok** | `PINNED_MODELS` boş, gölge varsayılan kapalı |
| USER_VISUAL_ACCEPTANCE | **Kullanıcı kararı bekleniyor** | İnceleme sayfası deponun dışında: `AgNobet-kits\MASTER-08\inceleme\MASTER_08_GORSEL_INCELEME.html` |
| PRODUCTION | **Onay yok** | Sürüm adayı, dijital imza yok |

## Ekranlar

| Ekran | Adres | Ne değişti? |
|---|---|---|
| İzleme | `/live` | Tek büyük düğme, durum, kapsam, süre; altında gelen ve giden trafik. Girişten sonra burası açılır |
| Trafik ayrıntıları | `/live/traffic` | Önce "ne kadar trafik var", sonra ölçümün güvenilirliği, sonra denetimler |
| Güvenli deneme | `/live/lab` | Canlı izlemeden ayrıldı |
| Cihazlar | `/devices` | Yeni. Harita, liste, kaynaklar. Toplam yalnız doğrulanınca sayı olur |
| Tehditler | `/threats` | Ne oldu, neden önemli, ne yapabilirim; ardından kanıt |
| Yapay zekâ | `/ml` | İlk cümle bugün canlıda ne çalıştığını söyler |
| Veri kaynakları | `/sensors` | Kurulu, bekliyor, okunamıyor ve durdu ayrı |
| Giriş, tanıtım, hata, tablet, yönetim | eski adresler | Aynı görünüm ve menü |

Sayfa sayfa eski ve yeni yer, rol ve test: [işlev haritası](MASTER_08_FUNCTION_MAP.md).

**Eski iç düzeni kalanlar:** `/orbital`, `/telemetry`, `/overview`, `/model-lab` ve `/demo` yeni renk, yazı ve menüyü aldı, ama içlerindeki yerleşim büyük ölçüde aynı. Uzman araçları oldukları için işlevlerini riske atmak yerine yalnız görünümleri uyarlandı. Açılış sayfası da kendi yerleşimini koruyor; görselleri yeni arayüzden, kurmaca kayıtla çekildi.

## Değişen dosyalar

`4161c48..d8c3ff2`: 209 dosya, 7.831 ekleme, 2.665 silme. Bu rapor ve durum belgeleri sayıda yok.

| Alan | Dosya | Ekleme / silme | İçerik |
|---|---:|---:|---|
| `apps/web/src` | 145 | 4.821 / 2.465 | Yeni görünüm (`akis.css`), izleme, cihazlar, menü, metinler, `Host` denetimi |
| `apps/web/e2e-windows` | 7 | 548 / 0 | Yeni: gerçek yerel API ile tarayıcı testleri |
| `apps/web/e2e` | 13 | 85 / 91 | Sunucu sürümünün testleri yeni menüye uyarlandı |
| `apps/web/public` | 10 | görsel | Açılış sayfası görselleri |
| `deploy/professional-live` | 10 | 81 / 19 | Saniyelik gelen ve giden bayt, geniş pencere sınırı, açılış sayfası |
| `research` | 2 | 158 / 1 | Gölge yük ölçümü |
| `scripts` | 14 | 158 / 78 | Kurmaca kayıtla API, kontrast ölçümü, paket denemelerinin yeni sayfalara uyarlanması |
| `docs` | 5 | 1.904 / 10 | Belgeler ve kanıt dosyaları |

Kalan üç dosya `apps/web` kökünde: sürüm numarası, Windows tarayıcı testlerinin ayarı ve belgesi.

## Sözleşmeler

- Arayüz yeni rota istemedi. `GET /api/v1/network/inventory` ve `GET /api/v1/ml/shadow` yalnız okur; alan alan karşılıkları [API belgesinde](MASTER_08_API_READINESS.md).
- Canlı akışın saniye satırlarına `inboundBytes` ve `outboundBytes` eklendi (`915be38`).
- Gölge, 200.000 açık kaydı aşan pencereyi bırakır ve `window_too_wide` olarak sayar (`de543a3`). Önceden süreç kapanıyordu.
- `AGNOBET_WEB_ALLOWED_HOSTS`, Windows dışındaki kurulumlarda kabul edilen adresleri listeler. Boşsa sorumluluk öndeki vekil sunucudadır.
- Alarm kuralları, eşikler ve önem düzeyleri değişmedi.

## Kurulum

ZIP'i yeni bir klasöre çıkarın ve `Agnobet-Professional-SOC.cmd` dosyasını açın. Canlı izleme için **Yönetici olarak çalıştır** gerekir. Adımlar: [kullanım kılavuzu](../WINDOWS_KULLANIM_TR_EN.md).

Kısayol siz istemedikçe değişmez. Yeni kopyayı eski verinizle karıştırmadan denemek için `--profile <yeni klasör>` ekleyin.

## Testler

Satırlar toplanmaz; bazıları aynı kodu farklı yoldan sınar.

| Takım | Geçti | Kaldı | Atlandı | Engelli | Kaynak |
|---|---:|---:|---:|---:|---|
| Web birim (Vitest, 86 dosya) | 1.054 | 0 | 0 | 0 | Son kaynak, `d8c3ff2` |
| Windows sunucusu ve paketleme | 1.154 | 0 | 19 | 0 | `deploy/professional-live` |
| Araştırma | 706 | 0 | 0 | 0 | İlk koşuda 704 geçti, 2 kaldı; aşağıya bakın |
| Betikler ve bütçe | 69 | 0 | 0 | 0 | 64 + 5 |
| Servisler, Docker'sız | 735 | 0 | 0 | 0 | Yedi takım |
| Servisler, geçici PostgreSQL ve Redis | 269 | 0 | 0 | 0 | Kapsayıcılar kaldırıldı, Docker kapatıldı |
| Güvenlik laboratuvarı | 20 | 0 | 0 | 11 | Kendi kilidi durdurdu; kilit aşılmadı |
| Tip denetimi, ESLint, mypy (185 dosya) | temiz | | | | |

- **Kalan iki araştırma testi:** test, bir saniyeyi eski dört alanlı biçimde yazıyordu; yakalama artık yönleri de tutuyor. Yalnız test verisi düzeltildi (`6583c73`) ve dosya yeniden geçti.
- **Engelli 11 test:** laboratuvar, incelenmiş dosyanın özetini ve eski bir commit'i arıyor; ikisi de bu kopyada farklı. MASTER-07 raporu bunları Docker kapalı olduğu için koşulmadı diye yazmıştı. Docker açıkken de engelli kaldılar.
- **Tarayıcı testleri:** Windows **36 / 36**, sunucu sürümü **190 / 190**.
- **Ekran incelemesi:** 50 görüntü, uyarı akışı ve kısa kullanım videosu. Bulunan 13 kusur düzeltildi. Görüntüler son kaynaktan yeniden çekildi.

### Komutlar

```text
npx vitest run · npx tsc --noEmit · npx eslint --max-warnings=0 .      # apps/web içinde
node node_modules/@playwright/test/cli.js test -c playwright.windows.config.ts
pnpm --filter web e2e                                                  # sunucu sürümü
python -m pytest deploy/professional-live | research | apps/<servis>/tests
PYTHONPATH=scripts python -m pytest scripts
python -m mypy · python scripts/ruff_ratchet.py · node scripts/v2_contrast.mjs
```

Python komutları `.venv-agnobet` ile koşar. Windows tarayıcı testlerinin hazırlığı [ayrı belgede](../../apps/web/WINDOWS_E2E.md).

## Performans

Aynı bilgisayar, aynı kurmaca oturum, 1440×900, 7 saniyelik üç tekrarın ortancası. İki sürüm de pille, yaklaşık 64 kare/sn'de ölçüldü. [Bütün satırlar](../evidence/master-08/performance.json).

| Sayfa | Hareket | Ana iş parçacığı | Bellek | İstek / dk |
|---|---|---:|---:|---:|
| rc.6 `/live` | açık | %4,62 | 14,8 MB | 171 |
| Yeni `/live` | açık | **%5,69** | 21,4 MB | **34** |
| Yeni `/live/traffic` | açık | %3,74 | 21,0 MB | 120 |
| rc.6 `/live` | azaltılmış | %4,20 | 14,8 MB | 171 |
| Yeni `/live` | azaltılmış | **%2,45** | 16,8 MB | **34** |
| Yeni `/live/traffic` | azaltılmış | %4,03 | 22,3 MB | 120 |

- **Animasyon bedava değil:** hareket açıkken yeni İzleme ekranı rc.6'dan fazla işlemci ve bellek kullanıyor. Hareket kapatılınca işlemci payı rc.6'nın altına iniyor.
- İstek sayısı İzleme ekranında beşte bire indi. Her ölçümde tek canlı bağlantı vardı; yavaş kare ve uzun görev görülmedi.
- Ölçüm, paketteki son küçük düzeltmelerden (`70a27e5`, `f632f21`) önceki derlemeyle yapıldı; onlar çizimi ve istekleri değiştirmez.
- **Ölçülmedi:** açık cihaz yan paneli (kurmaca oturumda cihaz yok), telefon ve tablet, saatler süren kullanım.

### Gölge yükü

14 saniyelik kurmaca akışlar; yakalama ve model doğruluğu ölçülmedi.

| Akış | Paket/sn | Özellik çıkarma, paket başına | En yüksek kuyruk | Değerlendirilmeyen paket | En çok bellek |
|---|---:|---:|---:|---:|---:|
| Az sayıda uç | 19.977 | 10,4 µs | 3.088 / 20.000 | 0 | 70,7 MiB |
| Hep yeni hedef | 2.000 | 42,8 µs | 280 | 0 | 76,0 MiB |
| Hep yeni hedef | 8.000 | 45,3 µs | 7.168 | 0; bir pencere fazla geniş | 227,0 MiB |
| Hep yeni hedef | 19.979 | 50,4 µs | 20.000 (dolu) | 24.865 | 223,4 MiB |

Darboğaz özellik çıkarmadır. Sekiz koşu da `finished` ile bitti; süreç sınırı 384 MiB. MASTER-07'de gölgeyi kapatan `connection_spray` girdisi artık sonuna kadar koşuyor.

## B9–B18

"Tarayıcı" sütunu bilgisayardaki tarayıcı öykünmesidir, gerçek telefon veya tablet değildir.

| # | Konu | Durum | Kanıt |
|---|---|---|---|
| B9 | Deneme başlayınca senaryolar kapanır | PASS | `attack-lab.test.tsx`, `session-bar.test.tsx`. Başlatma düğmesi artık katlanan bölümün dışında |
| B10 | Onay gelmeden "durdu" denmez | PASS | `stop-paths.test.tsx`; tarayıcı `monitor`: geç cevap, ret, başka sayfadan durdurma |
| B11 | Uç nokta cihaz sayılmaz, "256+" | PASS | `live-network-studio.test.tsx`; tarayıcı `screens` |
| B12 | Grafik, tablo ve API aynı saniyede aynı değeri verir | PASS | `chart-table.test.tsx`; tarayıcı `screens` |
| B13 | Okuma hatası sensör arızası sayılmaz | Kaynakta PASS, fiziksel **NOT_STARTED** | `test_live04a.py`, kurgulanmış saat |
| B14 | TCP 53 yoğunluk alarmı | **UNRESOLVED** | Yeni kanıt yok. Ekran, meşru yoğun trafiğin de bu uyarıyı doğurabileceğini söyler |
| B15 | Ekranda ham kod yok | PASS | `raw-codes.test.tsx`; tarayıcı `pages` |
| B16 | Tablette sayfa uzunluğu | PASS, dikkat | 820 px'te `/live` 1.180 px. Ayrıntı sayfası `/live/traffic` bütün bölümler açıkken 5.520 px (paket denemesinde, bölümler kapalıyken 3.850 px); rc.4'teki 4.861–4.923 px ile veri ve açık bölümler farklı olduğu için karşılaştırılmaz |
| B17 | Dokunma alanı en az 44 px | PASS | 390 ve 820 px'te 40 sayfa görünümü: küçük hedef 0 |
| B18 | Kaybolan Zeek günlüğü bildirilir | Kaynakta PASS, canlı Zeek **NOT_RUN** | `test_zeek_source_health.py`, `test_sensor_source_health.py`, `sensors-view.test.tsx` |

## Paket

| | |
|---|---|
| Dosya | `AgNobet-kits\MASTER-08\2.0.0-rc.7\delivery\Agnobet-2.0.0-rc.7-Windows.zip` |
| Boyut, SHA-256 | 107.757.752 bayt, `75e7693de3243be2e8904ea52dc6065c60eb1c0763fc761d104cdcfdc18eec64` |
| Kaynak commit'i | `d8c3ff2` |
| Paket denemeleri | 12 / 12 PASS; aşağıda |
| Boş alan | 11,9 GB (11,1 GiB); laboratuvar en az 10 GiB ister ve bu şart düşürülmedi |

### Son paketteki denemeler

| Deneme | Sonuç | Ne sınandı? |
|---|---|---|
| `entry` | PASS | Giriş, ilk kullanım, iki rol, bütün sayfalar, hata ekranı, kapanış |
| `codes` | PASS | 148 sayfa görünümünde ham kod yok |
| `source` | PASS | Çevrimdışı kaynaklar ve veri kaynağı durumları |
| `touch` | PASS | Dokunma alanı, klavye, örtüşme; dış istek 0 |
| `tablet` | PASS | Dar ekranda oturum çubuğu ve sayfa sonu; TR ve EN |
| `shadow` | PASS | Gölge aç/kapat ve sonuçları; V1 uyarısı aynı |
| `bridge` | PASS | Tablet köprüsü, iki rol, salt okuma |
| `stops` | PASS | Durdurma: normal, geç, ret, cevapsız |
| `restart` | PASS | Yeniden açılış; eski alarm dosyası ve kararlar korunur |
| `backend` | PASS | 9 denetim: roller, CSRF, `Host`, model puanlarının kaynakla aynı olması |
| `smoke` | PASS | Yetki ayrımı, iki rol, canlı bağlantı, iki araştırma modelinin özeti; yakalama yok |
| `synthetic` | PASS | Bellekte kurmaca kayıt: karar, kayıt ve ekrana geliş zinciri; ağa paket gönderilmez |

Bu denemeler paketteki eski bir eksiği ve iki yeni kusuru gösterdi; üçü de düzeltildi ve son paket baştan denendi:

- Kılavuzun anlattığı kapatma düğmesi rc.6'da da hiçbir sayfada görünmüyordu.
- Dar ekranda oturum çubuğu alt bilgiyi 121 px'e kadar örtüyordu.
- Yapay zekâ sayfasındaki bir bağlantı 19 px yüksekliğindeydi.

Gömülü Python arşivinin MD5 özeti ve boyutu python.org sürüm sayfasıyla aynı. Ayrıntı ve yeniden paketleme: [paketleme belgesi](MASTER_08_PACKAGING.md).

## Geri dönüş

- **Uygulama:** yapılacak bir şey yok. Kısayol rc.6'yı açıyor; eski paketlere ve profillere dokunulmadı. Denenen kopya, klasörü silinerek kaldırılır.
- **Kod:** `master-07/backend` dalı `4161c48` üzerinde duruyor. Tek bir değişiklik `git revert` ile geri alınır.

## Commit'ler

| Konu | Commit'ler |
|---|---|
| Sunucu ve gölge | `bc1c223` `de543a3` `915be38` `a4cef9e` `c6dab8f` |
| `Host` denetimi | `b1a3e57` |
| Yeni arayüz | `4809406` `de21047` `21e8d55` `d7eaea1` `e9b3350` `fab0aa9` `94fd7d2` |
| Düzeltmeler | `1575cd0` `6ebacda` `a63358f` `330fb8b` `1e25065` `1df6822` |
| Test ve ölçüm | `3213efc` `c3d19ef` `4e3c8f7` `a5c0683` `32275fc` `92d2a35` `6583c73` `1a7a6e8` |
| Belge ve sürüm | `d71b86e` `e5f31b7` |
| Paket denemelerinden çıkanlar | `70a27e5` (uygulama Diğer menüsünden, soruyla kapatılır), `f632f21` (alt bilgi ve dokunma alanı), `d8c3ff2` (deneme betikleri) |

Hiçbiri gönderilmedi; PR, etiket veya yayın yok.

## Kalanlar

1. Yeni arayüzün görsel kabulü (kullanıcı).
2. Fiziksel ağ: Windows komşu belleği ve B13 gözlemi (ayrı izin).
3. Gerçek tablet, ekran okuyucu ve başka bir kullanıcıyla deneme.
4. Bağımsız etiketli veri. Canlı model buna bağlı.
5. B14 için kanıt.
