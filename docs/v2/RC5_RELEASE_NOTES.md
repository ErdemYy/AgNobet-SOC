# AğNöbet 2.0.0-rc.5 · Sürüm Notları

24 Aralık 2026. **Sürüm adayı; üretim kullanımına hazır değil.** Paket dijital olarak imzalı değildir.

## Dosyalar

| Dosya | SHA-256 |
|---|---|
| `Agnobet-2.0.0-rc.5-Windows.zip` (107,2 MB, 3.533 dosya) | `b2b2a8f8ab998041920475426e6e480a7a0f26cd6ca74db31f56b6115c091d4b` |
| `AgNobet-Tablet-v2.0.0-rc.5.apk` (isteğe bağlı) | `23911f604ca928e5505104dbfc8667a552dbe1d7738670473a3fe1f4a90a2aef` |

Paketin ürün dosyaları bu sürümün kaynağıyla aynıdır (yerel derleme commit'i `a4401738035e02b0c1517f42f6871cb1a21f80fa`). İndirdikten sonra karşılaştırın: `Get-FileHash .\Agnobet-2.0.0-rc.5-Windows.zip`

## İlk açılış

1. ZIP'i kalıcı bir klasöre çıkarın ve `Agnobet-Professional-SOC.cmd` dosyasına çift tıklayın. Docker gerekmez.
2. Siyah pencerede `admin` ve `analyst` parolaları **bir kez** yazılır; kaydedin.
3. Tarayıcıda giriş sayfası açılır. İzleme kapalı gelir.
4. İsterseniz masaüstü simgesi: `.\Agnobet-Professional-SOC.cmd --install-shortcut`

Ayrıntı: [kullanım kılavuzu](../WINDOWS_KULLANIM_TR_EN.md).

## Yenilikler

- **13 tehdit sınıfı açıkça yazıyor:** hangisi aranır, hangisinde yalnız gösterge var, hangisi desteklenmez ([matris](DETECTION_COVERAGE_MATRIX_FINAL.md)).
- **"Canlı model neden yok?"** Denenen modeller ve elenme nedenleri arayüzde ([karar](MODEL_DECISION_FINAL.md)).
- **Masaüstü simgesi.** Uygulama açıkken ikinci çift tık yeni kopya başlatmaz, sayfayı gösterir.
- **Komuta Merkezi ve canlı trafik** daha kısa; grafikte ölçülmeyen süre boş, oturum öncesi ayrı görünür.
- **Tablet:** eşleşen tablet Komuta Merkezi ile açılır ve "salt okunur" notu gösterir. Yeni Android uygulaması v1.4.0'ın üzerine kurulur.
- **Dokunmatik ekranda** bütün hedefler en az 44 piksel.
- **Saldırı laboratuvarı**, disk yetmezse en az 10 GB gerektiğini söyler.
- Yönetici kendi son etkin hesabını kapatamaz; parola ve rol değişikliği açık oturumları bitirir.

Sekiz canlı kuralın eşikleri ve önem düzeyleri değişmedi: rc.4 kaynağıyla 34 girdide bütün sinyal ve alarmlar aynı ([kanıt](../evidence/master-final/release-parity.json)).

## Geri dönüş

Uygulamayı kapatın ve önceki sürümü kendi klasöründen, aynı `--profile` ile açın. 1.6.0 → rc.5 → 1.6.0 ve rc.4 → rc.5 → rc.4 geçişleri denendi; hesaplar ve alarmlar okunur kaldı. İlk açılıştan önce profil klasörünün kopyasını almak yine de iyi olur. Önceki masaüstü simgesi için `--restore-shortcut`.

## Bilinen sınırlar

- Tespit başarısı bağımsız etiketli veriyle ölçülmedi; bu yüzden başarı yüzdesi verilmez.
- Uygulama yalnız bu bilgisayarın gördüğü trafiği görür.
- Uygulama bilgisayarı korumak için kendini kapatır: boş bellek 2 GB'ın veya boş disk 512 MB'ın altına inerse ya da işlemci yaklaşık 6 saniye %95'in üstünde kalırsa. Nedeni siyah pencerede yazar.
- Fiziksel ağda bu sürümle gözlem yapılmadı. B13 düzeltmesi gerçek ağda doğrulanmadı, B14 alarmı çözülmedi.
- Telefon ve tablet ölçüleri tarayıcıda taklit edildi; gerçek tablette denenmedi.
- Aynı hesap iki yerde açık kalmaz. Tablette `analyst` ile girin; `admin` ile girilirse bilgisayardaki oturum kapanır ve izleme durur.
- Suricata ve Zeek yalnız kayıtlı dosyada; canlı kapıları kapalı. Makine öğrenmesi alarmı kapalı.
- `lightgbm` için bilinen bir açık (CVE-2026-92786) var. Model dosyaları özet ve yapı denetiminden geçmeden yüklenmez.
- AI laboratuvarındaki iki araştırma modeli UNSW-NB15 verisiyle eğitildi. Veri akademik araştırma için serbesttir; ticari kullanım yazarların iznini gerektirir.

Testler: [test matrisi](TEST_MATRIX_FINAL.md) · Bütün değişiklikler: [CHANGELOG](../../CHANGELOG.md)
