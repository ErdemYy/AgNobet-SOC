# HANDOFF

## MASTER-FINAL · Teslim · 29 Aralık 2026

[Rapor](docs/v2/MASTER_FINAL_2027_REPORT.md).

- Yerel geliştirme geçmişi GitHub'a gönderilmez: eski commit'ler yerel yol ve kişisel e-posta içerir. Yayım dalı, aynı dosyaların özet commit'idir. `docs/v2/screenshots` yalnız yerelde durur.
- README ekranları kurgulanmış veriyle çekilir; `scripts/make_cover.cjs` kapağı bu ekranlardan yeniden çizer.
- Model dosyaları ve örnek kayıtlar yayımlanmaz.

## MASTER-18 · Bellek ve kararlılık · 29 Aralık 2026

[Rapor](docs/v2/MASTER_18_REPORT.md). Dal `integration/master-16-17`, yerel; push, birleştirme, yayın yok.

- Uygulamanın açtığı her süreç ortak bellek sınırındadır; tarayıcı hariç (`least_privilege.open_url`, `outside=True`). Yeni bir süreç eklerken bunu hesaba katın.
- Ağır işler `LabServer.reserve` ile izin ister; kritik durumda 128 MB ve üstü reddedilir. Yeni bir deneysel analiz `LabServer.shed` listesine eklenmeli.
- Kaynak durumu `/health/ready` yanıtındadır; ekran tarafı `src/lib/resource-state.ts`. Uyarı sorgularında `calmer` kullanılmaz.
- Yönetici olarak açılış ve gerçek varsayılan tarayıcı bu görevde denenmedi; kullanıcı açtığında görülecek.

## MASTER-16 ve 17 · Birleşme ve yeni görünüm · 29 Aralık 2026

[Rapor](docs/v2/MASTER_16_17_REPORT.md). Dal `integration/master-16-17`, yerel; push, `main` birleştirmesi, yayın yok.

- Sıradaki iş kullanıcınındır: gerçek ağda [kısa doğrulama](docs/v2/MASTER_15B_PROVA.md) (rc.15 ile) ve gerçek tablette deneme. Sonuçlar gelmeden "gerçek ağda çalışıyor" yazılmaz.
- Masaüstü kısayolu bilerek değişmedi; MASTER-FINAL'de yapılacak.
- `src/lib/clock-zone.ts`: Windows sürümü saatleri bilgisayarın saatiyle, sunucu sürümü UTC ile yazar. "(UTC)" sözünü Windows sürümünde `clockWords` kaldırır; saat yazan yeni bir metin `formatDateTime` kullanmalı.
- `surface.css` son sözü söyler. Yeni sayfa `.sf` ve `--r-*` değerlerini kullanmalı; panel içine panel konmaz.
- Tablet uygulamasının sürüm numarası artık `2.0.0-rc.15 → 20015`. Eski hesap iki haneli `rc` sayısında duruyordu.
- Haritadaki ışık `traffic.sentBytes` ile ölçülür. Görülmeyen bağlantı çizilmez.

## MASTER-15B · Üç modelin canlı puanı · 28 Aralık 2026

[Rapor](docs/v2/MASTER_15B_REPORT.md) · [Karar](docs/v2/MASTER_15B_KARAR.md). Dal `master-15/experimental-live`, yerel; push, birleştirme, yayın yok.

- Paket gelmeyince ölçümü saat kapatır (`ai_lesson.LessonSession.mark`); dedektörlere dokunmaz. Değişirse `python -m research.ai.lesson_offline clock` de `PASS` vermelidir.
- Sıradaki iş kullanıcınındır: [gerçek ağda kısa doğrulama](docs/v2/MASTER_15B_PROVA.md). Sonuçlar gelmeden "canlı çalışıyor" yazılmaz.
- İzin 7 Ocak 2027 23.59'da (`ai_lesson_models.DECISION`) kendiliğinden biter. Uzatma yeni bir yazılı karar ister. Kişisel model bu listeye girmez.
- Sürücünün paket kaybı `dumpcap`'in son sözünden okunur (`capture.loss_of`). Yalnız izleme kendi süresiyle bitince vardır; elle durdurulunca "ölçülemedi" doğru cevaptır.
- Kısa doğrulamanın sınırları (30 puan, 5 sn, 0 kayıp, 384 MB, 1,5 çekirdek) sonucu iyileştirmek için gevşetilmez.
- Tarayıcı ve paket denemeleri ürünün kendi izniyle çalışır. 7 Ocak'tan sonra üç puan testi bu yüzden kalır; `lesson-three` komutu teste özel izin verir.

## MASTER-15 · Deneysel canlı analiz · 28 Aralık 2026

[Rapor](docs/v2/MASTER_15_REPORT.md) · [Prova](docs/v2/MASTER_15_REHEARSAL.md). Dal `master-15/experimental-live`, yerel; push, birleştirme, yayın yok.

- *(Karar verildi, bkz. MASTER-15B.)* Bekleyen tek karar kullanıcınındır: üç genel model yalnız ders gösteriminde canlı puan gösterebilir mi? Evetse önce `MASTER_14C_AKADEMIK_GOLGE.md` içindeki kural değişir, sonra `ai_lesson_models.PERMITTED` içine `approval` ve `notAfter` (en geç 7 Ocak 2027 sonu) olan satırlar yazılır, paket yeniden üretilip denenir. Kişisel model bu listeye girmez.
- Puan değişirse `python -m research.ai.lesson_offline equal` ve `parity` yine `PASS` vermelidir. İzin yalnız o sürecin komut satırındadır.
- `ai_research.py` içindeki `CODE` dosyalarına dokunulmadı. `research-live\checks.json` rc.12'ye bağlıdır; rc.13'te altı koşul bu yüzden "bu sürümde sınanmadı" görünür. Gerekirse `research_permit tests` ve `make` yinelenir.
- Gösterim açılmak için sınırın üstünde 640 MB boş bellek ister (toplam yaklaşık 2,7 GB). Tarayıcı testleri bu yüzden bellek azken "Yeterli boş bellek yok" ile kalabilir; korumayı değiştirme.
- Dördüncü gün kaydı yapılmayacak (kullanıcı kararı).

## MASTER-14D · Yapay zekâ geliştirmeleri · 28 Aralık 2026

[Rapor](docs/v2/MASTER_14D_REPORT.md) · [Birleştirme notu](docs/v2/MASTER_14D_INTEGRATION_HANDOFF.md). Dal `master-14d/ai-improvements`, yerel; push, birleştirme, yayın yok.

- Sıradaki iş kullanıcınındır: `AgNobet-kits/MASTER-14D/1_DORDUNCU_GUN_KAYDI.cmd`, sonra `2_KAYITTAN_SONRA_SINA.cmd`. Sınama **bir kez** yapılır; sonuç ne olursa olsun saklanır.
- `docs/evidence/master-14d/*-plan.json` planları ölçümden önce kaydedildi; sonuçtan sonra değiştirilmez. Bu turdaki karşılaştırmaların verisi görülmüştür, kabul kanıtı sayılmaz.
- İki davranışlı açıklama ve modellerin birleşimi kabul koşulunun yerine geçmez; birleşim yalnız araştırma kodundadır.
- Oynatma puanı değişirse hız, duraklatma ve atlama yine tek seferlik hesapla aynı çıkmalıdır (`test_ai_replay.py`).
- Paket denemeleri aynı portları kullanır: tek tek, en az 3,3 GB boş bellekle ve yanında ağır iş olmadan çalıştır. Bellek korumasını değiştirme.
- `ai_research.py` içindeki `CODE` listesinden bir dosya değişirse `research_permit tests` ve `make` yinelenir.

## MASTER-14 · Sonuç ve devir · 27 Aralık 2026

[Nihai rapor](docs/v2/MASTER-14_FINAL_REPORT.md). Dal `master-14/bc-shadow`, yerel; push, birleştirme, yayın yok.

- Üçüncü gün ve iki bağımsız kaynak **birer kez** ölçüldü, yinelenmez. Sonuç dosyaları (`docs/evidence/master-14/independent-*-result.json`) değiştirilmez. Görülmüş veride yeni eşik veya model ayarı aranmaz.
- Araştırma izni açılamaz: 6. koşul kaldı (`explanation`, %34,7 < %40). Sınırı, adı verilen ölçüm sayısını veya deneme kayıtlarını bu model için değiştirme. Nedeni: `python -m research.ai.research_permit why`.
- Koşulların kanıtı `%LOCALAPPDATA%\AgNobet\research-live` içindedir, hiçbir şey açmaz. `CODE` listesindeki bir dosya değişirse yeniden toplanır; `remove` siler.
- Kuralların saldırı dönemi sayımı uyarının **kanıt aralığını** kullanır; konuştuğu ana göre sayım `independent_after` ile yapılır. İkisini birlikte söyle.
- Kalan dört CTU-SME-11 dosyası (47,6 GB) onaylı değil. Altı bilgisayar kararı onlar olmadan verilemez.
- Ham kişisel kayıtlar ve indirilen arşivler kullanıcı söyleyene kadar durur (`%LOCALAPPDATA%\AgNobet`).

## MASTER-14C süreli araştırma izni · 27 Aralık 2026

Altyapı tamam, izin kapalı; model onaylanmadı, `PINNED_MODELS` boş. Belge: `docs/v2/MASTER_14C_ARASTIRMA_IZNI.md`. Bekleyen: pakette ve gerçek tarayıcıda
deneme, 7. koşulun ölçümü (iznini kullanıcı açar), üçüncü gün geçilirse `python -m research.ai.research_permit make`. `CODE` listesindeki bir dosya değişirse
kanıtlar yeniden toplanır. Kayıt sonrası sıra: `docs/v2/MASTER_14_KAYIT_SONRASI.md`; kullanıcı "kayıt tamamlandı" yazmadan başlanmaz.

## MASTER-14B ve 14C · Bağımsız doğrulama ve canlı gölge altyapısı · 27 Aralık 2026

Durum · [Altyapı](docs/v2/MASTER_14C_SHADOW_RUNTIME.md) · [Ekran](docs/v2/MASTER_14C_UI_REPORT.md) · [Veri kümeleri](docs/v2/MASTER_14B_DATASET_REVIEW.md) · [Doğrulama planı](docs/v2/MASTER_14B_VALIDATION_PLAN.md). Dal `master-14/bc-shadow` (`master-14/recording-day` üstünde, yerel).

- `PINNED_MODELS` boş kalır. Dosya yolundan model yükleme ekleme. `research/ai/shadow_offline.py` modelleri yalnız kendi denemesinde, elle verir.
- Açıklama `ai_explain.py` içindedir ve **modeli** anlatır, trafiğin nedenini değil. Bir fark ancak `clear` ise cümle olur. Yöntemi değiştirirsen `python -m research.ai.shadow_offline explain` ile yeniden sına.
- Puan veya işaret değişirse `python -m research.ai.shadow_offline run` `PASS` vermelidir: canlı yol ile kayıtlı analiz bire bir aynı.
- Bağımsız kaynakta her kaynağa bir kez bakılır (`independent_eval`). Şablon ve plan Git'e girmeden ölçüm başlamaz; `ai_trial*.py`, `ai_shadow_models.py` veya özellik kodu değişirse o kaynağın planı yeniden yazılır, sonuç görüldükten sonra yazılmaz.
- Kullanıcı "kayıt tamamlandı" yazana kadar indirme, model ölçümü, Docker, ağır test ve paket yok. Sonrası: kayıt sonrası sıra.
- İndirme onayı yalnız `Windows7AD-1` ve `Windows7full-1` içindir; `independent_fetch.SOURCES` içinde başka dosyayı onaylı yapma. Altılı kararın şablonu (`independent_set`) veri gelmeden kaydedildi, sonuçtan sonra değiştirilmez: [altı bilgisayar](docs/v2/MASTER_14B_ALTI_BILGISAYAR.md).
- Sunumda canlı araştırma gösteriminin [koşulları](docs/v2/MASTER_14C_AKADEMIK_GOLGE.md).

## MASTER-14A · Üçüncü gün kaydına hazırlık · 27 Aralık 2026

Hazırlık ve doğrulama · [MASTER-14B veri raporu](docs/v2/MASTER_14B_VERI_RAPORU.md). Dal `master-14/recording-day` (`master-13/ai` üstünde, yerel).

- Kaydı yalnız kullanıcı başlatır: `AgNobet-kits/MASTER-14/UCUNCU_GUN_KAYDI.cmd`. `prova` ile çağrılırsa yalnız bakar.
- Kayıt sürerken test, derleme, indirme veya AğNöbet çalıştırma. Canlı izleme de `dumpcap` kullanır.
- Kayıt bitince sıra: `own_training prepare`, `own_three check`, `own_three evaluate` (bir kez). Son tarih **8 Ocak 2027 20.19**.
- Kayıt düşük bellekle çalışır (0,5 GB boş ve 0,3 GB ayrılabilir yeter); işlemci yüzdesi yerine `own_day rehearse` karar verir. Kaçan paket binde biri aşarsa veya sayısı yazılmamışsa parça sayılmaz (`own_training.LOST`); bu kuralı kayıttan sonra gevşetme.
- `research/ai/own_day.py` puan üretmez ve bekleyen modeli yüklemez (`watch`). Bu sınırı koru.

## MASTER-13 · Üç model adayı ve kayıt üzerinde deneme · 26 Aralık 2026

[Sonuç](docs/v2/MASTER_13_REPORT.md) · [Plan](docs/v2/MASTER_13_DENEY_PLANI.md) · [Model kartları](docs/v2/MASTER_13_MODEL_KARTLARI.md) · [Veri uygunluğu](docs/v2/MASTER_13_VERI_UYGUNLUGU.md). Dal `master-13/ai` (`master-11/tablet` üstünde, yerel).

- `m13-three-1` dondu: planı, `three.py`, `three_models.py`, `three_data.py`, sonucu ve sınırları değiştirilmez. Bir adayı yeniden üretmek için `python -m research.ai.three_again`; kanıt dosyasına yazmaz.
- Üç aday da kabul edilmedi. `PINNED_MODELS` boştur ve boş kalır. Ofis verisinin tamamı görüldü; aynı veride yeni ayar aranmaz.
- Deneme dosyaları pakette yoktur, bu bilgisayardadır: `%LOCALAPPDATA%\AgNobet\model-trials`. Eksikse `python -m research.ai.trials prepare`. Liste ve özetler `ai_trial_catalog.py` içinde sabittir.
- Ürün araştırmadan doğrudan yalnız `fast` ve `features2` modüllerini (ikisi `features`'ı da yükler), yalnız iki yan süreçte kullanır; sunucu hiçbirini yüklemez (`test_ai_features.py`).
- Kişisel aday `m13-own-1` yeni bir günü bekler; **8 Ocak 2027'den** sonra araç ilk çalıştığında silinir. Kaydı yalnız kullanıcı başlatır. Adımlar: kılavuz. Geçerli süre dolmadan sonuç gösterilmez; bir kez ölçülür.
- Bağımsız kaynak için `python -m research.ai.independent layout` ve `check`. İndirme ve lisans kararı kullanıcınındır; hiçbir şey indirilmedi.
- Kilit sırası: `signed_out` içinde `alive`, nesnenin kendi kilidi tutulmadan sorulur. Çıkış önce sunucunun kilidini alır; tersi sunucuyu kilitler (MASTER-13'te düzeltildi).
- Paket denemelerine `trial` eklendi: paketteki deneme ile komut satırının sayılarını karşılaştırır.
- Ham kayıtları **kullanıcı söyleyene kadar silme** (`purge raw` yok).

## MASTER-11 · Tablet Tailscale ile bağlanır · 26 Aralık 2026

[Karar, sözleşme ve testler](docs/v2/MASTER_11_TABLET.md). Dal `master-11/tablet` (`master-10/menu` üstünde, yerel). rc.9 paketi `f77bb46` kaynağından üretildi ve 12 / 12 denendi: `AgNobet-kits/MASTER-11` (`AGNOBETI_AC.cmd`, `tablet/`).

**Kalan:**
1. Tailscale bu bilgisayarda açılınca (ad ve adres yazdırmadan): `whois` cevabı, adres ve güvenlik duvarı. Kapalıyken yalnız `Tailscale-Process` kuralı var; rc.9'un kendi Python'ı için kural yok, Windows ilk açılışta sorabilir.
2. Kullanıcının gerçek tablette ilk denemesi. Android ekranları hiçbir cihazda çalıştırılmadı.

**Bilinenler:** Tailscale kurulu, ama tepsi programı kapalıyken durum `NoState`. Yeni bir ağ kaydı alınırken kapalı olmalı (günlerin koşulu aynı kalsın). `build_apk.py` Pillow ister; `.venv-agnobet` içinde yoktur, bilgisayarın kendi Python'ı ile çalışır. Uygulama eski anahtarla imzalıdır, eskisinin üzerine kurulur. Sunucu testleri yan yana en çok iki parça koşulmalı; üç parça ve dolu bilgisayar zamana bağlı testleri takar.

## 2.0.0-rc.8 · Üst çubukta altı bölüm · 25 Aralık 2026

- Bölümler `apps/web/src/lib/navigation.ts` içinde: `daily` olanlar her genişlikte, ötekiler 1.200 pikselden itibaren çubukta. Menü aynı bölümleri yalnız dar pencerede gösterir (`data-in-bar`).
- Sunucu sürümünün tarayıcı testlerinden önce test veritabanında `agnobet_ml.cli infer` de koşmalı; yoksa `ml.spec.ts` içindeki iki test atlanır. Bilgisayar doluyken testler yanıt beklerken takılabilir: `PW_WORKERS=1` ve `TOUCH_WINDOWS=2` kullan, sınırları gevşetme.
- Kullanıcı açılışı: `AgNobet-kits/MASTER-10/YENI_TASARIMI_AC.cmd`; rc.7 ile aynı deneme profilini kullanır.

## MASTER-09 · İkinci model denemesi · 25 Aralık 2026

[Sonuç](docs/v2/MASTER_09_MODEL_SONUCU.md) · [Plan](docs/v2/MASTER_09_DENEY_PLANI.md)

- `m09-deviation-2` planı, kodu ve sonucu dondu; yeniden çalıştırılmaz, sınırları değiştirilmez. Koşan kod `4b6fc75` içindedir; `deviation2.py` sonradan yalnız biçimlendirildi (sözdizimi ağacı aynı), bu yüzden planın kod özeti o commit'teki dosyayı gösterir.
- Aynı 11 bilgisayarda yeni ayar arama: temiz onay grubu kalmadı. Sıradaki deneme kullanıcının kendi kayıtlarını ister.
- Yeni yöntem kısa oturumlarla da öğrenebildi (ikincil ölçüm). Ürünün model okuyucusu bu girdileri ve bir dakikalık ortalamayı bilmez.
- Kullanıcı kendi trafiğiyle eğitimi seçti. Kaydı yalnız kullanıcı başlatır (`scripts/kendi_kaydim.ps1`); sonra `python -m research.ai.own_training prepare` ve `train`. Kılavuz ve kurallar.
- İki günün özeti hazır, model sınandı ve kabul edilmedi. Özetler 8 ve 9 Ocak 2027'de kendiliğinden silinir. Bekleyen karar: başka bir gün en az 10 geçerli yarım saatle (yaklaşık 6 saat) son bir sınama veya model çalışmasını bitirmek.
- Ham kaydı **kullanıcı söyleyene kadar silme** (`purge raw` yok).

## MASTER-08 · Yeni arayüz · 25 Aralık 2026

[Sonuç](docs/v2/MASTER_08_REPORT.md) · [Hangi işlev nereye gitti?](docs/v2/MASTER_08_FUNCTION_MAP.md) · [API alanları](docs/v2/MASTER_08_API_READINESS.md) · [Tasarım sistemi](docs/v2/DESIGN_SYSTEM.md) · [Paketleme](docs/v2/MASTER_08_PACKAGING.md)

**Durum:** Arayüz, testler ve yerel rc.7 paketi hazır (`d8c3ff2`); sıradaki adım kullanıcıda.

- Görünümün son katmanı `apps/web/src/app/akis.css`; en son yüklenir. Renkler `v2.css` içinde. Renk değişirse `node scripts/v2_contrast.mjs` koş.
- Windows tarayıcı testleri gerçek yerel API ve kurmaca kayıtla koşar: [komutlar](apps/web/WINDOWS_E2E.md). Kurulu uygulama kapalı olmalı.
- Pakete, içinden sunucu çalıştırılmamış yeni bir web derlemesi ver. Test için `static` ve `public` kopyalanmış klasörde `build.py` `FileExistsError` ile durur.
- Yönetici girişi süren oturumu bitirir. Performans ölçerken önce giriş yap, sonra oturum başlat.
- Envanterde `null` hiçbir ekranda 0 olmaz; uç nokta sayısı cihaz sayısı diye yazılmaz.
- Güvenlik laboratuvarının 11 testi kendi kilidiyle duruyor (dosya özeti ve eski commit). Kilidi testler geçsin diye gevşetme.
- `AgNobet_MASTER_*` dosyaları ve tasarım referansları Git'e eklenmez. Yerel CICIDS2017 veri klasörü silinmez.

Bekleyen kararlar:

1. Yeni arayüzün görsel kabulü ve kısayolun rc.7'ye geçirilmesi.
2. Gerçek ağda envanter ve B13 gözlemi (ayrı izin).
3. Gerçek tablette deneme.
4. Bağımsız etiketli veri.

## MASTER-07 · Backend · 24 Aralık 2026

[Sonuç](docs/v2/MASTER_07_BACKEND_REPORT.md) · [Model kartı](docs/v2/MASTER_07_MODEL_CARD.md) · [Envanter API'si](docs/v2/MASTER_07_INVENTORY_API.md) · [Deney planı](docs/v2/MASTER_07_EXPERIMENT_PLAN.md)

**Durum:** Kod, eğitim, test ve belgeler bitti; sıradaki adım kullanıcıda.

- Tek komut: `.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_check` (yaklaşık 45 sn, yakalama yok).
- `m07-deviation-1` planı ve sınırları sonuçtan sonra değiştirilmez. Yeni deneme yeni kimlik ister.
- Gölge süreci yönetici haksız çalışır. Model klasörünü `tempfile` veya `tmp_path` ile açma; yönetici kabukta süreç dosyayı okuyamaz (`deviation_check.scratch`).
- Yeni arayüz envanterde `null` değerini 0 diye göstermemeli; metin önerileri API belgesinde.
- Paket denetimi: `scripts/lab_session/backend_check.py <bitmiş kit> <yeni klasör> <yeni çıktı>`. Geçici kopya yapar ve siler.

Bekleyen kararlar:

1. Gerçek ağda envanter ve B13 gözlemi (ayrı izin).
2. Kendi kaydından model (`research.ai.deviation_own`); kaydı kullanıcı verir.
3. ~~`Host` denetiminin web kapısına da eklenmesi.~~ MASTER-08'de yapıldı (`b1a3e57`).
4. ~~`tablet_bridge.py` içindeki üç uzun satır.~~ MASTER-08'de düzeltildi (`bc1c223`).

## MASTER FINAL ve 2.0.0-rc.5 · 24 Aralık 2026

[Sonuç](docs/v2/MASTER_FINAL_REPORT.md) · [Test matrisi](docs/v2/TEST_MATRIX_FINAL.md) · [Sürüm notları](docs/v2/RC5_RELEASE_NOTES.md) · [13 sınıf](docs/v2/DETECTION_COVERAGE_MATRIX_FINAL.md) · [Model kararı](docs/v2/MODEL_DECISION_FINAL.md) · [Arayüz](docs/v2/UI_AUDIT_FINAL.md) · [İlerleme](docs/v2/MASTER_FINAL_PROGRESS.md)

**Durum:** Uygulanabilir bölümler bitti; sıradaki adım kullanıcıda.

- Ürün kodu değişirse yeni paket ve yeni sürüm numarası gerekir; rc.5 ZIP'ini aynı adla değiştirme. Loopback hakkı yeni pakete aktarılmaz.
- `integration/v2` bu bilgisayarda kalır, gönderilmez: eski commit'lerde kişisel e-posta ve yerel yollar var. Yayın dalı `release/2.0.0-rc.5`, `origin/main` üstünde tek temiz commit'le başlar.
- `docs/v2/screenshots` (79 MB) yayın dalında yoktur; ona giden bağlantılar metne çevrildi.
- Paket denemeleri `scripts/lab_session` içinde. Masaüstü simgesini değiştirirsen `shortcut_trial.py` ile gerçekten açarak dene.
- Ruff: `apps` ve `packages` 0 bulgu; geri kalanı `scripts/ruff_baseline.json` ile sınırlı, yeni bulgu CI'da kalır.

Bekleyen kararlar:

1. rc.5 görsel kabulü.
2. B13 için 24 saatlik fiziksel gözlem ([kart](docs/v2/B13_PHYSICAL_OBSERVATION_CARD.md)).
3. Bağımsız etiketli veri ailesi.

## MASTER-06 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_06_REPORT.md) · [Modeller](docs/v2/AI_06_MODEL_COMPARISON.md) · [Veri ve özellikler](docs/v2/AI_06_DATA_AND_FEATURES.md) · [Deney planı](docs/v2/MASTER_06_EXPERIMENT_PLAN.md) · [AI-02C](docs/v2/AI_02C_READINESS_M06.md) · [İlerleme](docs/v2/MASTER_06_PROGRESS.md)

**Durum:** Uygulanabilir bölümler bitti; sıradaki adım kullanıcıda. MASTER-07 başlatılmadı.

- `m06-flow-1` kayıtlı deneydir; `run` yeniden çalışmaz, sonucu değiştirme. AIT dosyaları inik, yeniden indirme: `%LOCALAPPDATA%\AgNobet\ai-research\ait-netflow-v2`.
- Altı AIT ortamını (harrison, santos, shaw, wardbeck, wheeler, wilson) ve IoT-23 21-1, 42-1, 7-1'i açma.
- `research.ai` ile `research.validation` birbirini içe aktarmaz; testle korunur.
- Playwright için boş veritabanı yetmez: gözlemler, dedektör kaydı ve ML çıkarımı gerekir.
- Geçici dosyalar silinmedi (yaklaşık 2,7 GB); boş disk 18 GB.

Bekleyen kararlar:

1. rc.4 görsel kabulü.
2. B17/B18 için yeni paket (RC5).
3. Önerilen küçük deney ya da AI hattını bekletme ([gerekçe](docs/v2/MASTER_06_REPORT.md)).

## MASTER-04 + MASTER-05 ve 2.0.0-rc.4 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_04_05_REPORT.md) · [Kabul](docs/v2/RC4_ACCEPTANCE_REPORT.md) · [Test matrisi](docs/v2/RC4_TEST_MATRIX.md) · [Sürüm notları](docs/v2/RC4_RELEASE_NOTES.md) · [Tespit doğrulaması](docs/v2/DETECTION_VALIDATION_RC4.md) · [13 sınıf](docs/v2/DETECTION_COVERAGE_MATRIX_RC4.md) · [İlerleme](docs/v2/MASTER_04_05_PROGRESS.md)

**Durum:** Bütün bölümler bitti; sıradaki adım kullanıcıda. Tam test, paketleme, motor denetimi ve geri yükleme provası tamam; ürün kodu değişmedikçe tekrarlama.

- Ürün kodu değişirse yeni paket gerekir; loopback hakkı ona aktarılmaz.
- `session.py stop` kipini kullanma. Ayrılmış IoT-23 kayıtlarını (21-1, 42-1, 7-1) açma.
- Kanıtlar: `docs/evidence/master-04-05/`. Paket profilleri `AgNobet-kits\RC4\checks` içinde; `user-profile` oluşturulmadı.

Bekleyen kararlar:

1. rc.4 görsel kabulü: toplu inceleme (yalnız yerelde).
2. Bağımsız veri: önce AIT V2.0 belgelerinin incelenmesi ([öneri](docs/v2/DETECTION_VALIDATION_RC4.md)). İndirme ayrı izin ister.
3. B13 için tek fiziksel gözlem ([kart](docs/v2/B13_PHYSICAL_OBSERVATION_CARD.md)). Ayrı izin ister.

## MASTER AI-03 ve 2.0.0-rc.3 · 23 Aralık 2026

[Sonuç](docs/v2/MASTER_AI03_REPORT.md) · [Kabul](docs/v2/RC3_ACCEPTANCE_REPORT.md) · [Test matrisi](docs/v2/RC3_TEST_MATRIX.md) · [Sürüm notları](docs/v2/RC3_RELEASE_NOTES.md) · [İlerleme](docs/v2/MASTER_AI03_PROGRESS.md)

**Durum:** Ana görevin uygulanabilir aşamaları bitti. rc.3 loopback kabulü geçti; `LAB_NORMAL_3` bütçesi 3 / 3 doldu, yeni koşu yeni izin ister. Sıradaki adım kullanıcının görsel kabulü: toplu inceleme (yalnız yerelde). Eğitim, geri yükleme provası, tam test ve paketleme tamamlandı; tekrarlama.

- `session.py stop` kipini kullanma: altı koşuya kadar başlatır ve bütçeyi aşar.
- Ayrılmış IoT-23 kayıtları (21-1, 42-1, 7-1) açılmadı; açma.
- AI-02B tabloları Git dışında: `%LOCALAPPDATA%\AgNobet\ai-research\ai-02b\models`.

Bekleyen kararlar:

1. ~~Giriş, tanıtım ve gölge panelinin görsel kabulü.~~ Verildi.
2. B14 ve AI-02C için bağımsız etiketli veri.
3. rc.3 ile yeni fiziksel gözlem (B13, gölge). Ayrı onay ister.
4. ~~B15 ve B16 düzeltmesi.~~ rc.4 ile tamam.

## LIVE-04A · 23 Aralık 2026

[Rapor](docs/v2/LIVE_04A_REPORT.md) · [Sensör](docs/v2/SENSOR_RELIABILITY_REPORT.md) · [Uç noktalar](docs/v2/ENDPOINT_VISIBILITY_REPORT.md) · [TCP 53 alarmı](docs/v2/DNS_ALARM_INVESTIGATION.md) · [DETECT-03B önerisi](docs/v2/DETECT_03B_POLICY_PROPOSAL.md) · [Regresyon](docs/v2/LIVE_04A_REGRESSION_REPORT.md) · [Kapsam matrisi](docs/v2/DETECTION_COVERAGE_MATRIX_LIVE_04A.md)

Bekleyen kararlar:

1. Paketleme ve yeniden kabul aşaması ([liste](docs/v2/LIVE_04A_REPORT.md)). Docker ister.
2. DETECT-03B'nin yalnız gölge ölçüm aşaması.
3. Şifreli geri yükleme (B6, B7); DETECT-02B P19, sonra O1, O2, O4, O7.

Sonraki yetkili gözlemde API'deki `qualityDiagnostics` okunmalı; B13'ün nedenini o doğrular. Ekran denetimi: `scripts/lab_session/states.py <kit> <yeni profil> <yeni klasör>`.

## LIVE-03 · 23 Aralık 2026

[Rapor](docs/v2/LIVE_03_REPORT.md) · [Dedektörler](docs/v2/LIVE_03_DETECTOR_HEALTH.md) · [Performans](docs/v2/LIVE_03_PERFORMANCE.md) · [Gizlilik](docs/v2/LIVE_03_PRIVACY_REPORT.md) · [Arayüz](docs/v2/LIVE_03_UI_VALIDATION.md)

Bekleyen kararlar:

1. ~~rc.2 görsel kabulü.~~ Verildi.
2. B9–B14 için bir sonraki paket ([liste](docs/v2/RC2_BACKLOG.md)). B14 eşik değişikliği değil, inceleme ister.
3. Şifreli geri yükleme; DETECT-02B P19, sonra O1, O2, O4, O7.

LIVE-03 onayı tek oturumluktu ve kullanıldı. Yeni fiziksel gözlem yeni onay ister.

## RC2 kabulü · 23 Aralık 2026

[Kabul](docs/v2/RC2_ACCEPTANCE_REPORT.md) · [Performans](docs/v2/RC2_PERFORMANCE_COMPARISON.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

Bekleyen kararlar:

1. LIVE-03 kartındaki "Sizden gereken onaylar". Bağlı Wi-Fi parolasız görünüyor; doğru ağ olduğu teyit edilmeli.
2. ~~rc.2 görsel kabulü.~~ Verildi.
3. B9 ve B10; küçük, yeni paket gerektirir, LIVE-03'ü engellemez.
4. Şifreli geri yükleme; DETECT-02B P19, sonra O1, O2, O4, O7.

Üç koşuluk onay kullanıldı. `RC2\acceptance-profile` kanıttır, üzerine yazılmaz.

## 2.0.0-rc.2 · 23 Aralık 2026

[Rapor](docs/v2/RC2_RELEASE_REPORT.md) · [Regresyon](docs/v2/RC2_REGRESSION_REPORT.md) · [Görseller](docs/v2/RC2_VISUAL_COMPARISON.md) · [Python ortamı](docs/v2/RC2_ENVIRONMENT_AUDIT.md) · [Sürüm notları](docs/v2/RC2_WINDOWS_RELEASE_NOTES.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

Bekleyen kararlar:

1. ~~rc.2 görsel kabulü.~~ Verildi.
2. ~~rc.2 ile kısa normal loopback kabulü.~~ Tamam (yukarıda).
3. LIVE-03 kartındaki kullanıcı satırları.
4. Şifreli geri yükleme; DETECT-02B P19, sonra O1, O2, O4, O7.
5. Eski `.venv` kaldırılsın mı?

Python komutları için `.venv-agnobet\Scripts\python.exe`; `uv run` için `UV_PROJECT_ENVIRONMENT=.venv-agnobet`. Dört düzeltmeyi pakette yeniden denetlemek için `scripts/lab_session/states.py <kit> <yeni profil> <yeni klasör> fixes`. `RC2\user-profile` kullanıcınındır.

## RC1 entegrasyonu · 22 Aralık 2026

[Rapor](docs/v2/RC1_INTEGRATION_REPORT.md) · [Test matrisi](docs/v2/RC1_FULL_TEST_MATRIX.md) · [Güvenlik](docs/v2/RC1_SECURITY_VALIDATION.md) · [Riskler](docs/v2/RC1_REMAINING_RISKS.md) · [RC2](docs/v2/RC2_BACKLOG.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md)

Bekleyen kararlar:

1. LIVE-03 kartındaki kullanıcı satırları. Süre önerisi 5 dakika; başlamadan önce Docker Desktop kapatılmalı.
2. RC2: B1–B4 arayüz düzeltmeleri.
3. Şifreli geri yükleme: `v1_local_rehearsal.py` gerçek Suricata/Zeek de çalıştırır, ayrı onay ister.
4. rc.1 görsel kabulü; DETECT-02B P19, sonra O1, O2, O4, O7.

ML API testleri giriş yaptığından API Redis hesabını kullanmalı; `svc` hesabı yetmez. `test_v2_fixture_tools` için `-o pythonpath=scripts` gerekir.

## RC1 kabulü · 22 Aralık 2026

[Kabul](docs/v2/RC1_ACCEPTANCE_REPORT.md) · [Görsel inceleme](docs/v2/RC1_VISUAL_REVIEW.md) · [Kalan testler](docs/v2/RC1_REMAINING_TESTS.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md) · [Kullanıcı rehberi](docs/v2/KULLANICI_BASLANGIC_REHBERI.md)

Bekleyen kararlar:

1. rc.1 görsel kabulü; K1–K4 düzeltilsin mi?
2. ~~Docker'ın açılması ve D1–D7 testleri.~~ Tamam (yukarıda).
3. LIVE-03 L1–L5 ve L10. DETECT-02B P19, sonra O1, O2, O4, O7.

Üç koşuluk onay kullanıldı. `RC1\acceptance-profile` kanıttır, üzerine yazılmaz. `RC1\user-profile` kullanıcınındır; testlerde kullanmayın.

## UI-02B.2 ve 2.0.0-rc.1 · 22 Aralık 2026

[Rapor](docs/v2/UI_02B2_REPORT.md) · [Sürüm](docs/v2/VERSION_2_RC1_REPORT.md) · [Motor eşliği](docs/v2/ENGINE_DECISION_PARITY_REPORT.md) · [Sürüm notları](docs/v2/WINDOWS_RC1_RELEASE_NOTES.md) · [LIVE-03 kartı](docs/v2/LIVE_03_ACCEPTANCE_CARD.md) · [Mühür uyumluluğu](docs/v2/DETECT_02B_COMPATIBILITY_REVIEW.md)

Bekleyen kararlar:

1. rc.1 ile en fazla üç normal loopback koşusu (ayrı onay).
2. ~~Docker açılınca E2E ve veritabanı testleri.~~ Tamam.
3. LIVE-03 L1–L6, L10. DETECT-02B P19, sonra O1, O2, O4, O7.
4. Git etiketi; temizlik adımları 3 ve 4; periyodik bağlantı politikası.

Motoru yeniden karşılaştırmak için: `python -m research.detection.engine_parity`. Mühürlü koşular başlayınca motor değişmez.

## UI-02B.1-R kabul ve kaynak denetimi · 22 Aralık 2026

[Kabul](docs/v2/UI_02B1_ACCEPTANCE_REPORT.md) · [Görsel inceleme](docs/v2/UI_02B1_VISUAL_ACCEPTANCE.md) · [Temizlik planı](docs/v2/RESOURCE_CLEANUP_PLAN.md) · [UI-02B.2 planı](docs/v2/UI_02B2_IMPLEMENTATION_PLAN.md)

Bekleyen kararlar:

1. UI-02B.1 görsel kabulü.
2. Kalan temizlik adımları (3, 4) ayrı onay ister. 1 ve 2 yapıldı; `stage` klasörleri artık yok, gerekirse arşivden açılır.
3. UI-02B.2: `ownTable`, R1b (`server.py`), sürüm geçişi.
4. LIVE-03 L1–L6. DETECT-02B P19, sonra O1, O2, O4, O7.

Üç koşuluk onay kullanıldı; yeni koşu yeni onay ister. `windows-claude-full-soc-20261208\extracted` ve `replay-inputs` klasörlerini silmeyin, testler okuyor.

## UI-02B.1 SOC arayüzü · 22 Aralık 2026

[Rapor](docs/v2/UI_02B1_REPORT.md) · [Önce/sonra](docs/v2/UI_02B1_VISUAL_COMPARISON.md) · [Testler](docs/v2/UI_02B1_TEST_REPORT.md) · [Ekranlar](docs/v2/UI_02B1_RESPONSIVE_REPORT.md) · [API önerisi](docs/v2/UI_02B2_API_PROPOSAL.md) · [Sürüm planı](docs/v2/VERSION_2_RC1_PLAN.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md)

Bekleyen kararlar:

1. Yeni arayüzün görsel kabulü.
2. UI-02B.1 paketiyle kısa normal loopback kabulü (ayrı onay).
3. Beacon `ownTable` alanı; `live_ids.py` özetini değiştirir.
4. `2.0.0-rc.1` geçişinin zamanı.

Görüntüleri yenilemek için: `scripts/lab_session/states.py <paket> <yeni profil> <yeni klasör>`. Ağır testlerle aynı anda çalıştırmayın; ürün 60 saniyede açılmayabilir.

## UI-02A.1 çalışma zamanı kabulü · 22 Aralık 2026

[Kabul](docs/v2/UI_02A_ACCEPTANCE_REPORT.md) · [Ölçümler](docs/v2/UI_02A_RUNTIME_METRICS.json) · [Görsel inceleme](docs/v2/UI_02A_VISUAL_REVIEW.md) · [UI-02B planı](docs/v2/UI_02B_DESIGN_PLAN.md) · [LIVE-03](docs/v2/LIVE_03_READINESS.md). Kullanıcı kararı bekleyenler:

1. UI-02B planı, sürümün `2.0.0-rc.1` olması, AI kartının adı, beacon doluluğu alanı.
2. LIVE-03: L1–L6.
3. DETECT-02B: P19, sonra O1, O2, O4, O7. Periyodiklik politikası. Nihai görsel kabul.

Profil `AgNobet-kits\UI-02A\acceptance-profile` kanıttır; üzerine yazılmaz. Üç koşuluk onay kullanıldı.

## UI-02A dedektör ve sensör sağlığı · 22 Aralık 2026

[Rapor](docs/v2/UI_02A_REPORT.md) · [Testler](docs/v2/UI_02A_TEST_REPORT.md) · [API](docs/v2/UI_02A_API_CHANGES.md) · [Paket](docs/v2/WINDOWS_UI_02A_RELEASE_CANDIDATE.md) · Görüntüler (yalnız yerelde). Kullanıcı kararı bekleyenler:

1. Görsel kabul.
2. UI-02A paketiyle kısa normal trafik kabulü: yapıldı (yukarıda).
3. DETECT-02B: P19, sonra O1, O2, O4, O7. Periyodiklik politikası.

Canlı veri gösteren bileşen `useLiveFeed` kullanır, kendi `EventSource`'unu açmaz. Durum görüntüleri: `scripts/lab_session/states.py`.

## DETECT-03A.1 normal trafik kabulü · 22 Aralık 2026

[Kabul](docs/v2/DETECT_03A_ACCEPTANCE_REPORT.md) · [Ölçümler](docs/v2/DETECT_03A_RUNTIME_METRICS.json) · [Motor manifesti](docs/v2/DETECT_03A_ENGINE_MANIFEST.json) · [Riskler](docs/v2/DETECT_03A_REMAINING_RISKS.md) · [Arayüz planı](docs/v2/DETECT_03A_UI_INTEGRATION_PLAN.md). Kullanıcı kararı bekleyenler:

1. Arayüz planının uygulanması; 2. adımı motor dosyasını değiştirir ve yeni paket ister.
2. DETECT-02B: yürütme yolu (P19), sonra O1, O2, O4, O7.
3. Normal cihazların düzenli bağlantıları için periyodiklik politikası.

Profil `AgNobet-kits\DETECT-03A\acceptance-profile` kanıttır; üzerine yeni koşu yazılmaz. Üç koşuluk onay kullanıldı.

## DETECT-03A V1 güvenilirlik ve kapasite · 22 Aralık 2026

[Rapor](docs/v2/DETECT_03A_REPORT.md) · [Yalıtım](docs/v2/V1_CAPACITY_ISOLATION_REPORT.md) · [Alarm](docs/v2/V1_ALARM_RELIABILITY_REPORT.md) · [Karşılaştırma](docs/v2/V1_BEFORE_AFTER_COMPARISON.md) · [Performans](docs/v2/V1_MEMORY_PERFORMANCE_REPORT.md) · [Mühür](docs/v2/DETECT_02B_SEAL_IMPACT_REPORT.md) · [Paket](docs/v2/WINDOWS_DETECT_03A_RELEASE_CANDIDATE.md). Kullanıcı kararı bekleyenler:

1. DETECT-03A paketiyle kısa normal trafik kabulü: yapıldı (yukarıda).
2. `final-2` ile devam ya da motor sürümünü içeren yeni ön kayıt.
3. DETECT-02B: yürütme yolu, sonra O1, O2, O4, O7.
4. Normal cihazların saat başı bağlantıları için periyodiklik politikası.

Karşılaştırma: `python -m research.detection.capacity_compare decisions`, `cost`, `summary`; satırlar `%LOCALAPPDATA%\AgNobet\ai-research\detect-03a`. Yeni bir tablo eklenirse `reserve(self)` ile ayrılır, kayıp `lose` ile yazılır; kararı etkilemeyen ayrıntı sınırı `capped` içinde sayılır. Paket yeniden başlatma denetimi: `scripts/lab_session/restart.py`.

## AI-02A özellik, hız ve tarama araştırması · 22 Aralık 2026

[Rapor](docs/v2/AI_02A_RESEARCH_REPORT.md) · [V1 incelemesi](docs/v2/V1_DETECTION_RELIABILITY_REVIEW.md) · [Karşılaştırma](docs/v2/AI_02A_DETECTION_COMPARISON.md) · [Performans](docs/v2/AI_02A_PERFORMANCE_REPORT.md) · [Özellikler](docs/v2/AI_02A_FEATURE_SCHEMA_V2.md) · [Veri](docs/v2/AI_02A_DATA_INTEGRITY_REPORT.md) · [AI-02B taslağı](docs/v2/AI_02B_TRAINING_PLAN.md) · [Gölge](docs/v2/AI_SHADOW_READINESS.md). Kullanıcı kararı bekleyenler:

1. V1 kapasite düzeltmesi: yapıldı (DETECT-03A, yukarıda).
2. AI-02B eğitimi: taslak hazır, mühürlenmedi; önce daha fazla normal cihaz verisi önerildi.
3. DETECT-02B: yürütme yolu, sonra O1, O2, O4, O7.

Veri `%LOCALAPPDATA%\AgNobet\ai-research\ai-02a`. `extract2.PROTOCOL` sonuçlara göre değiştirilmez. Eski modeller v2 değeriyle çalıştırılmaz. `fast.py` değişirse `extract2 build` bütün eski vektörleri yeniden karşılaştırmalı. 21-1, 42-1 ve 7-1 hâlâ açılmaz.

## AI-01B dış veriyle değerlendirme · 22 Aralık 2026

[Rapor](docs/v2/AI_01B_EXTERNAL_VALIDATION_REPORT.md) · [Veri](docs/v2/AI_01B_DATASET_AUDIT.md) · [Genelleme](docs/v2/AI_01B_GENERALIZATION_REPORT.md) · [Özellikler](docs/v2/AI_01B_FEATURE_STABILITY_REPORT.md) · [Modeller](docs/v2/AI_01B_MODEL_COMPARISON.md) · [AI-02](docs/v2/AI_02_READINESS.md). Kullanıcı kararı bekleyenler:

1. AI-02A: yapıldı (yukarıda). Yeniden eğitim ve ayrılan senaryoların indirilmesi ayrı onay ister.
2. DETECT-02B: yürütme yolu, sonra O1, O2, O4, O7.

Veri `%LOCALAPPDATA%\AgNobet\ai-research\ai-01b`. `freeze.json` ve orada özetlenen altı kod dosyası (`iot23`, `external`, `features`, `models`, `artefacts`, `sensor`) değişirse `external run` çalışmaz; yeni deney yeni kayıt ister. 21-1, 42-1 ve 7-1 senaryoları açılmaz; sonda bir kez kullanılacak. İncelenen 7 senaryo artık bağımsız test sayılmaz.

## AI-01A yerel eğitim · 22 Aralık 2026

[Eğitim](docs/v2/AI_01A_TRAINING_REPORT.md) · [Karşılaştırma](docs/v2/AI_01A_MODEL_COMPARISON.md) · [Sızıntı](docs/v2/AI_01A_DATA_LEAKAGE_REPORT.md) · [Kaynak](docs/v2/AI_01A_RESOURCE_BENCHMARK.md) · [Bağımsız veri](docs/v2/INDEPENDENT_DATASET_RESEARCH.md). Kullanıcı kararı bekleyenler:

1. Bağımsız veri (IoT-23 bölümü AI-01B ile yapıldı): önce IoT-23'ten seçilmiş senaryolar, sonra CICDDoS2019'dan bir bölüm. Dosya açılmadan önce ölçütler kaydedilir; veri bir kez, sonda kullanılır.
2. DETECT-02B: yürütme yolu, sonra O1, O2, O4, O7.

Modeller `%LOCALAPPDATA%\AgNobet\ai-research\ai-01a`, kayıt `docs/v2/AI_01A_MODEL_REGISTRY.json`. `experiment.py` içindeki DESIGN bölümü bu sonuçlara göre değiştirilmez; yeni deney yeni sürüm ister. Oran üretmek için etiket kaynağı bağımsız olmalıdır.

## Güncel aday ve AI-01 temeli · 22 Aralık 2026

[Paket](docs/v2/WINDOWS_UPDATED_CANDIDATE_REPORT.md) · [Gecikme](docs/v2/LATENCY_VALIDATION_REPORT.md) · [Özellikler](docs/v2/AI_01_FEATURE_PIPELINE_REPORT.md) · [Veri](docs/v2/AI_01_DATA_REQUIREMENTS.md). Kullanıcı kararı bekleyenler:

1. AI-01 ilk geliştirme eğitimi: yapıldı (yukarıda). Lab kayıtları kullanılamaz.
2. Bağımsız veri için kaynak incelemesi ve indirme.
3. DETECT-02B: mühürlü sıranın yürütülme yolu, sonra O1, O2, O4, O7. Aday `AgNobet-kits\LATENCY-RC1`.

Gecikme sonucu yalnız `latency_check` `usable: true` verirse ve kapsam yüzdesiyle raporlanır. Paket denetimi: `session.py smoke` ve `session.py synthetic` (yeni profil ister, trafik üretmez). Özellik eklemek ya da değiştirmek `features.SCHEMA` sürümünü artırır.

## A2 kapandı, gecikme altyapısı hazır · 22 Aralık 2026

[Rapor](docs/v2/LAB_A2_LATENCY_REPORT.md). O günkü sıra (1. adım kapandı, güncel sıra yukarıda):

1. Yeni Windows adayı: gecikme damgaları SEAL-V2 paketinde yok. Web derlemesi `.next-phase5c-a20000000501`.
2. Mühürlü sıranın nasıl yürütüleceği: kullanıcı kararı. Saldırı senaryosu çalıştıran araç istek olmadan yazılmaz.
3. O1, O2, O4, O7 ile Faz 2. İlk koşudan önce ön kayıt özeti, paket özeti ve yeni boş profil commit ile ilan edilir.

Her oturumda lab kaynağı ilk koşudan önce seçilir, sekme görünür kalır; kapanmadan önce `latency-export.cjs` çalıştırılır. İzler yalnız `latency_traces.build()` ile üretilir. A2-N kullanıldı, yeni koşu için geçerli değil.

## Ön kayıt final-2 · 22 Aralık 2026

[Rapor](docs/v2/LAB_PREREGISTRATION_V2_REPORT.md). O günkü sıra (güncel sıra yukarıda):

1. A2-N onayıyla `scripts/lab_session/session.py stop` (en çok 6 `normal` koşusu) ya da A2'nin sınırlılık olarak kabulü.
2. Faz 2 sürücüsü ve gecikme izi toplama: mühürlü sıra, her `run` çağrısında tek senaryo, hiç başlamayan koşuda aynı sıra. Kullanıcı istemeden başlama.
3. O1, O2, O4, O7 ile Faz 2. İlk koşudan önce ön kayıt özeti, paket özeti ve yeni boş profil commit ile ilan edilir.

Hüküm yalnız `research.validation.study.assess_study()` ile verilir; özet `dec47a54…`. Mühürlü dosyalara `study.py` de eklendi. Yetkisiz çocuk süreç için `least_privilege.Popen` kullanılır. Aday: `AgNobet-kits\SEAL-V2`.

## Ön kayıt mühürlü · 22 Aralık 2026

[Mühür raporu](docs/v2/LAB_PREREGISTRATION_SEAL_REPORT.md). O günkü sıra (güncel sıra yukarıda):

1. A3 ve A4: örneklem uzatma kuralı ve koşu sırası. Bağlayıcı olması için `final-2` ve yeni aday gerekir.
2. A1 ve A2: yetki ayrımı ve işlem ortasında durdurma; kapat ya da sınırlılık olarak kabul et.
3. O1, O2, O4, O7 ile Faz 2. Aday: `AgNobet-kits\O3M-SEALED`.

**Dikkat:** `research/validation` altındaki `preregistration.py`, `lab.py`, `latency.py`, `attack_lab_adapter.py` ve `reference_log.py` mühürlü. Açıklama ya da biçim değişikliği bile mührü bozar. Değişiklik için `VERSION` artırılır, `python -m research.validation.seal_preregistration <commit>` çalıştırılır, `lab_preregistration.py` ve `test_o3m_seal.py` güncellenir. Eski mühür kaydı düzenlenmez.

`final-1` özeti `48df6556…` artık yalnız tarihsel kanıttır.

## Faz 1 PASS · 22 Aralık 2026

[Yeniden test raporu](docs/v2/LAB_PHASE1_RETEST_REPORT.md). T1–T3 kullanıldı; yeni koşu için geçerli değil. O günkü sıra (güncel sıra yukarıda):

1. ~~O3-M ile mühür, ardından mühürlü durumu taşıyan yeni aday.~~ Tamam.
2. O1, O2, O4, O7 ile Faz 2.

`PHASE1-FIX\retest-profile` ve `DETECT-02A3\phase1-profile` kanıt olarak duruyor.

## PHASE1-FIX · 22 Aralık 2026

[Rapor](docs/v2/LAB_PHASE1_FIX_REPORT.md). Sıra:

1. ~~[Kısa yeniden test](docs/v2/LAB_PHASE1_RETEST_PLAN.md).~~ PASS.
2. O3-M ile mühür. Mühürlü özet ve `final` durumu `preregistration.py` ile `lab_preregistration.py` dosyalarına birlikte işlenir; yeni aday gerekir.
3. O1, O2, O4, O7 ile Faz 2.

Okuyucu her zaman beklenen özetle çağrılmalı; aksi hâlde çıktı `preregistrationVerified: false` olur.

## DETECT-02A.3 Faz 1 · 22 Aralık 2026

[Faz 1 raporu](docs/v2/LAB_PHASE1_NORMAL_TRAFFIC_REPORT.md): ilk koşu KISMİ; yeniden testte PASS. O günkü sıra (güncel sıra yukarıda):

1. Ön kayıt özetinin ürüne verilmesi (`server.py` içinde `AttackLab(preregistration=...)`). Yeni paket ve ölçüt 1.4'ün yeniden doğrulanması gerekir; bunun için yeni lab izni alınmalı.
2. O3-M ile mühür. Ürüne yalnız mühürlü özet verilmeli.
3. O1, O2, O4, O7 ile Faz 2.

Faz 1 onayları kullanıldı; yeni koşu için geçerli değil. Sonraki koşuda yalnız ürün yükseltilmiş çalışmalı. `DETECT-02A3\phase1-profile` kanıt olarak duruyor.

## DETECT-02A.3 kararları (K1–K5, Ü1–Ü2) · 22 Aralık 2026

[Uygulama raporu](docs/v2/DETECT_02A_3_IMPLEMENTATION_REPORT.md) · [Kabul kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) · [Faz 1 planı](docs/v2/LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md).

Sıra:

1. ~~K1–K5, Ü1–Ü2, Faz 0~~ tamam. Ön kayıt taslak 4 (`35ed8e48…`).
2. O1-N, O2-N, O7-N ile Faz 1: DETECT-02A3 adayı, ayrı Faz 1 profili, yalnız `normal`, 2 oturum (arada yeniden başlatma).
3. O3-M ile mühür.
4. O1, O2, O4, O7 ile Faz 2 (6 oturum, hatasız 180 koşu).

Bu bölüm Faz 1 öncesine aittir. Ü3 (ayrı süreçte referans yazıcısı) karara bağlanmadı.

## DETECT-02A.3 · 22 Aralık 2026

[Tek kabul kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) · [İnceleme](docs/v2/PREREGISTRATION_SEAL_REVIEW.md) · [Normal trafik kabul planı](docs/v2/LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md).

Sıra:

1. Kullanıcı kararları K1–K5. Öneri: K1-(b) operatör oturumu, K2 6 grup ve ρ = 0,02 (180 koşu), K3 evet, K4 hükme girmez, K5 geçerlilik ölçütü.
2. Gerekiyorsa Ü1 ve Ü2 ürün değişiklikleri, ardından Faz 0'ın yeniden koşulması.
3. O1-N ve O2-N ile Faz 1 (yalnız `normal`, yaklaşık 10 dk).
4. O3-M ile mühür.
5. Faz 2.

Hiçbir lab izni verilmedi.

## DETECT-02A.2 · 21 Aralık 2026

[Rapor](docs/v2/DETECT_02A_2_REPORT.md) · [Güncel DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md). P6, P8, P9, P10 ve P11 çevrimdışı tamam. Lab koşusu için açık olanlar:

- P2: boş RAM 5,2 GB, en az 6 GiB gerekiyor (O4).
- P5: ön kayıt taslak 2, O3 onayı bekliyor.
- Kullanıcı onayları: O1, O2, O3, O4, O7; isteğe bağlı O5, O6, O8.

Seçenek B yaklaşık 178 koşu (2,5–3 saat) ister. Bu, O1'deki 2 saatlik sınırı aşar: ya O1 süresi genişletilir ya da koşu iki onaylı oturuma bölünür.

Koşu sırasında aynı hesapla başka yerden giriş yapılmamalı.

Gerçek koşuda ilk kontrol edilecekler:

- referans ve arşiv dosyaları,
- `captureStopReason`,
- saat eşitleme belirsizliği.

## DETECT-02A.1 · 21 Aralık 2026

[Rapor](docs/v2/DETECT_02A_1_REPORT.md) · [Güncel DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md). Lab koşusu açık ön koşulları bekliyor:

- P2: boş RAM.
- P6: referans günlüğü Attack Lab üretecine bağlanmadı.
- P8: koşu başına ham sonuç arşivi yok.
- P9: alarm ve arayüz zaman damgaları yok.
- P10: son yakalama hatası incelenmedi.
- P11: meşru yük negatif kontrolleri yok.

P6, P8 ve P9 ürün koduna dokunur; ayrı onayla DETECT-02A.2 olarak yapılır. O1–O6 verilmedi. O3'te karar kuralı seçilecek: nokta tahmini ya da %95 aralık sınırı (35 ve 73 birim gerektirir).

## DETECT-02A · 21 Aralık 2026

[Rapor](docs/v2/DETECT_02A_REPORT.md) · [DETECT-02B kartı](docs/v2/DETECT_02B_ACCEPTANCE_CARD.md) · [Kaynak bütçesi](docs/v2/RESOURCE_BUDGET_REPORT.md). Sıradaki iş onay gerektirmeyen üç çevrimdışı geliştirme: Attack Lab raporundan deftere adaptör, saldırgan tarafı günlüğü ve canlı gecikme saati. Lab koşusu O1–O4 onaylarını ve ≥ 6 GiB boş RAM'i bekliyor. Yer açma adayları silinmedi.

## DETECT-01B · 21 Aralık 2026

[Rapor](docs/v2/DETECT_01B_REPORT.md) · [AI-01 planı](docs/v2/AI_01_TRAINING_PLAN.md). Kalan engel bağımsız etiketli veri. Saldırgan ya da uygulama günlüğü olan ikinci bir yakalama veya izole lab üretimi ayrı onay gerektirir. HOIC ve düşük hızlı DoS için uygulama telemetrisi gerekir. V1 motorundaki sınıf adı ve eşikler alarm politikası kararıdır. `.deflate` kayıtları `research.detection.deflate_pcap` ile diske açmadan okunur.

## DETECT-01A · 21 Aralık 2026

[DETECT-01B devri](docs/v2/DETECT_01B_HANDOFF.md). İlk iş yerelde bulunan CSE-CIC-IDS2018 DDoS kayıtlarının biçimini ve etiket kökenini doğrulamak, sonra `research.detection.flood_benchmark` ile V1 ve gölgeyi aynı kapıda karşılaştırmak. Yedi politika kararı kullanıcıda. Yeni veri indirme, lab ve fiziksel yakalama ayrı onay gerektirir.

## LIVE-02 · 21 Aralık 2026

[Aday ve testler](docs/v2/LIVE_02_REPORT.md) · [DETECT-01 planı](docs/v2/DETECT_01_TEST_PLAN.md). Önce PAR-009A etiketli kesitleri ve negatif kontrolleri inceleyin. Önceki fiziksel izin geçerli değil. Yeni lab veya fiziksel çalışma ayrı onay gerektirir.

## LIVE-01R2 · Fiziksel gözlem · 21 Aralık 2026

[İki denemenin sonuçları](docs/v2/LIVE_01R2_CAPTURE_REPORT.md) kaydedildi. İzinler iptal edildi, profiller silindi. Yeni yakalama için yeni onay gerekir. Grafik zaman ekseni ve ölçülemeyen kayıplar açık. Model ve üretim kararları değişmedi.

## LIVE-01R2 · 21 Aralık 2026

[Ön kontrol ve boşta kapanış](docs/v2/LIVE_01R2_REPORT.md) tamamlandı. Geçici profil silindi. Ağ beyanlarını ve kayıt planını doğrulayın. Yeni oturumda güvenlik kapılarını yeniden kontrol edin ve yakalamadan önce son manuel onayı alın.

## LIVE-01R · 21 Aralık 2026

[Yeni denemede](docs/v2/LIVE_01R_REPORT.md) yönetici engeli kalktı. Windows Wi-Fi kategorisi Public. Güvenlik gereksinimleri §2 nedeniyle ürün başlatılmadı. Ayarları değiştirmeden özel ağ koşulunu yeniden doğrulayın. Son başlatma onayı alınmadı.

## LIVE-01 · 21 Aralık 2026

[Son deneme](docs/v2/LIVE_01_REPORT.md) Windows yönetici yetkisi kontrolünde durdu. Kullanıcı tek fiziksel Wi-Fi üzerinde en fazla 60 saniye pasif gözlem kapsamını onayladı. Son manuel başlatma aşamasına gelinmedi. Yükseltilmiş yetkili ürün sürecinde [ön kontrolleri](docs/v2/PHYSICAL_CAPTURE_VALIDATION.md) tekrarlayın. AdminOnly açık kalmalı. Uygulama ve yakalama başlatılmadı.

## INTEG-02 · 21 Aralık 2026

Son durum [INTEG-02 raporunda](docs/v2/INTEG_02_REPORT.md). Yeni paket `AgNobet-kits\INTEG-02` dizininde. Bir sonraki fiziksel adım için [LIVE-01 kartı](docs/v2/LIVE_01_ACCEPTANCE_CARD.md) kullanıcı tarafından ayrıca doldurulup onaylanmalı. Kart tek başına izin sağlamaz.

API tekrarında [izole Redis seçicilerini](docs/v2/API_TEST_RECOVERY_REPORT.md) kullanın. Paylaşılan geliştirme hesabını genişletmeyin. Kök pytest koruması Docker'ı engelliyor. Desteklenen izole geri yükleme yolu, ikinci Windows cihazı ve kullanıcı görsel kararı hâlâ açık. PAR-009A politikaları, model ve üretim kararları değişmedi.

## INTEG-01 · 21 Aralık 2026

`integration/v2` yerel çalışma alanı `AgNobet-INTEG-01`. [Sonraki aşamaya devir](docs/v2/NEXT_PHASE_HANDOFF.md) ve [API sözleşmeleri](docs/v2/INTEGRATED_API_CONTRACTS.md) günceldir. Windows paketi çalıştı. İlk iş API'deki Redis yetki sorunlarını ve korumalı geri yükleme testini izole ortamda yeniden sınamaktır. Kaynak dallar korundu. Gerçek ağ ve PAR-009A kararları ayrı kullanıcı izni bekliyor.

## Önceki Foundation devri

Son oturum: 2026-12-20 · Dal: `v2/foundation` · Taban: `3812390aba5477d2a141934734f3ed0956d1367a`

## Bu oturumda yapılan
* V2-01C: yarım kalan modül sayfası çalışması kurtarıldı ve tamamlandı (Tehditler, Dedektör kataloğu, Olaylar, Olay detayı, veri dürüstlüğü, fixture yalıtımı). Ayrıntı: `docs/v2/V2-01C_REPORT.md`.
* Önceki: V2-01B (`69bea9a`), V2-01 (`840c913`).

## Durum
`TECHNICAL_STATUS: PARTIAL` · `VISUAL_STATUS: REVIEW_REQUIRED` · `PRODUCTION_STATUS: NOT_APPROVED`
V2-01C başlangıç: `5ca9108`; commit: `git log -1 -- docs/v2/V2-01C_REPORT.md`. Push yok; main'e merge yok.

## Sonraki adım
1. Kullanıcı görsel incelemesi: `docs/v2/screenshots/v2-01c/`.
2. Docker açıkken E2E (`auth`, `soc`, `detections`, `incidents`) ve ana API pytest.
3. V2-02.

## DEMO profilini yeniden üretmek (yalnız yerel)
1. Depo kökünde: `.venv/Scripts/python.exe scripts/v2_fixture_api.py` → `READY <profil>` satırını bekleyin. Geçici profildir, durunca silinir. Parolalar `<profil>/ui-credentials.json` içindedir.
2. `node scripts/v2_fixture_proxy.mjs --profile <profil>` (→ `127.0.0.1:47633`). Profili kanıtlanamayan API reddedilir.
3. `apps/web` içinde: `AGNOBET_WEB_DIST_DIR=.next-phase5c-f1a7d3e00b01 NEXT_PUBLIC_AGNOBET_DATA_PROFILE=fixture NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE=1 AGNOBET_API_INTERNAL_URL=http://127.0.0.1:47633 next build`, sonra aynı ortamla `next start --hostname 127.0.0.1 --port 47631`.
4. API kullanıcı başına tek oturum tutar: aynı hesapla ikinci giriş ilkini kapatır.

## Dikkat
* `.claude/launch.json` izlenmeyen yerel dosyadır, commit edilmedi.
* Codex `AgNobet-SOC-Codex` / `v2/detection-research` üzerinde çalışıyor; o çalışma alanına dokunulmadı.
* Windows pytest'i `deploy/professional-live` içinden `-o addopts="--import-mode=prepend"` ile çalıştırın.
