# MASTER FINAL Raporu · 2.0.0-rc.5

24 Aralık 2026 · Başlangıç `ad014db` · Paket kaynağı `a440173803`

## Karar özeti

- **Çalışan sürüm:** `2.0.0-rc.5`, sürüm adayı, imzasız. Masaüstü simgesi veya `Agnobet-Professional-SOC.cmd` ile açılır; Docker gerekmez.
- **Testler:** 3.974 testin 3.946'i geçti, başarısız 0; 21 atlandı, 1 engelli, 6 koşmadı ([matris](TEST_MATRIX_FINAL.md)).
- **13 tehdit sınıfı:** 1 destekleniyor, 7 kısmi gösterge, 2 araştırma, 3 desteklenmiyor. Dağılım rc.4 ile aynı ([matris](DETECTION_COVERAGE_MATRIX_FINAL.md)).
- **Bağımsız etiketli veriyle ölçülmüş tespit başarısı yok.** Bu yüzden başarı yüzdesi verilmiyor.
- **Yapay zekâ:** üründe çalışan model yok; beş adayın beşi de elendi ([karar](MODEL_DECISION_FINAL.md)).
- **Üretim onayı yok.** rc.4 ve rc.5 için kişisel görsel kabul verilmedi.

## Bu görevde bulunan ve düzeltilen hatalar

| Hata | Etkisi | Düzeltme |
|---|---|---|
| Son etkin yönetici kendini kapatabiliyordu; parola ve rol değişikliği açık oturumları bitirmiyordu | Yönetimsiz kalma, eski oturumla erişim | `33af4d7`, 10 test |
| "Tespitler" sayfası yalnız kayıtlı çalışan yedi kuralı "Etkin" gösteriyordu | Yanlış güven | `978cdba` |
| Alarm üreten iki kural "yalnız gölge" yazıyordu | Yanlış bilgi | `87e1d41` |
| Windows sürümü bulunmayan istihbarat verisi için 0 yazıyordu | "Gösterge yok" sanılması | `32ba511` |
| Ağaçların dışını gösteren LightGBM dosyası kütüphaneye verilebiliyordu (CVE-2026-92786) | Bozuk model dosyasıyla bellek hatası | `5e2d52e` |
| `.gitignore` araştırma klasörünün bir bölümünü gizliyordu | Kod depoda görünmüyordu | `aff5447` |
| Uzak CI hiçbir zaman yeşil olmamıştı | Denetimler işe yaramıyordu | `0d14430` |
| 30 saniyede bir çalışan motor denetimi canlı yanıtı 0,7 saniyeye kadar bekletiyordu | Donan sayfa | `40f40f7` |
| Eşleşen tablet eski genel bakış sayfasını açıyordu | Yeni arayüz görünmüyordu | `0d4ae81` |
| Tablet köprüsü reddettiği isteğin gövdesini sonraki istek sanabiliyordu | Yanlış yanıt | `f249400` |
| Masaüstü simgesi pencereyi açar açmaz kapatıyordu | Uygulama açılmıyordu | `ac0a153` |
| Laboratuvar, disk yetmediğinde kaç GB gerektiğini söylemiyordu; kullanıcı denemesinde bulundu | Test neden başlamadı anlaşılmıyordu | `a440173` |
| Tip denetimi ve 26 test Linux'ta geçmiyordu | GitHub denetimi kırmızıydı | `25f9ff2` |
| Örnek Docker görüntülerinde bilinen açıklar vardı (Zeek'te 5'i kritik) | Örnek sunucu kurulumu eski paketlerle geliyordu; Windows uygulaması bunları kullanmaz. Taramada artık 0; eski `Dockerfile.zeek` yalnız karşılaştırma için duruyor | `25f9ff2`, `8d94fba` |

Kısa kimlikler yerel geliştirme geçmişine aittir. GitHub'a bu geçmiş yerine özet commit'ler gönderildi, çünkü eski commit'lerde geliştirme bilgisayarının yolları var.

## Bağımsız durumlar

| Durum | Sonuç | Not |
|---|---|---|
| SOURCE_AUDIT, BACKEND | PASS | Yukarıdaki hatalar |
| UI_ROUTES | PASS | Bütün rotalar, iki rol ([denetim](UI_AUDIT_FINAL.md)) |
| ACCESSIBILITY | PASS, otomatik | Klavye, odak, kontrast, 44 px. Ekran okuyucuyla insan denemesi yok |
| B17_PACKAGE, B18_PACKAGE | PASS | Taklit edilmiş ekranlar |
| V1_PARITY | PASS | 34 girdi, fark 0 |
| COVERAGE_13 | PASS | Destek artmadı |
| RULE_EXPERIMENT | **REJECTED** | İki eşikli kural; sınır 0, sonuç 1 olay |
| LABEL_QUALITY | Yetersiz | Etiketler yayıncıların |
| INDEPENDENT_VALIDATION | **BLOCKED** | Uygun veri yok |
| AI_SHADOW_OFFLINE | PASS | V1 sonucu değişmedi |
| PHYSICAL_SHADOW, OPERATIONAL_ML | **BLOCKED** | Onaylı model yok |
| B13_PHYSICAL | **NOT_STARTED** | Yalnız kullanıcı başlatabilir |
| B14 | **UNRESOLVED** | Alarm yeniden oluşabilir |
| RESTORE_REHEARSAL | PASS | Şifreli yedek, ayrı sunucu |
| RESTORE_PYTEST | **BLOCKED** | Test koruması Docker'ı yasaklıyor |
| REAL_ENGINE_OFFLINE | PASS | Altı motor pytest'i koşmadı |
| FINAL_2_INTEGRITY | PASS | Mühür sağlam, örneklem açılmadı |
| WINDOWS_BUILD, PACKAGE_SMOKE | PASS | |
| NORMAL_LOOPBACK | PASS, **önceki derlemede** | Yayımlanan ZIP ile koşulmadı; farklar: masaüstü simgesini yazan `shortcut.py` ve laboratuvarın disk uyarısı |
| SHORTCUT | PASS | Test profilinde açıldı; kişisel simgenin hedefi doğrulandı |
| ROLLBACK | PASS | rc.4 → rc.5 → rc.4 ve 1.6.0 → rc.5 → 1.6.0 |
| PRODUCTION | **Hazır değil** | |

GitHub durumları (gönderim, PR, CI, etiket, sürüm) depo sayfasından okunur; bu dosya onlardan önce yazıldı.

## Geri dönüş

1. Uygulamayı arayüzden veya `Ctrl+C` ile kapatın.
2. Önceki sürümü kendi klasöründen, aynı `--profile` ile açın. Hesaplar ve alarmlar okunur kalır.
3. Önceki masaüstü simgesi: `Agnobet-Professional-SOC.cmd --restore-shortcut`.

Ana sistem: rc.4'e göre yeni veritabanı geçişi yok; 1.6.0'a göre üç yeni geçiş var (`0010`–`0012`). Yükseltmeden önce yedek alın. Sensör kaydı oluştuktan sonra geri alma betikleri veri silmeyi reddeder; dönüş yedekten yapılır.

## Açık riskler, önem sırasıyla

1. **Tespit başarısı bilinmiyor.** Bağımsız etiketli veri gerekiyor.
2. **Fiziksel ağda denenmedi.** B13 düzeltmesi yalnız kurgulanmış saatle sınandı; B14 alarmı açıklanamadı.
3. **`lightgbm` açığı.** Düzeltilmiş sürüm yok; model dosyaları özet ve yapı denetiminden geçmeden yüklenmez.
4. **Gerçek tablet ve telefon denenmedi.** Android uygulaması derlendi, hiçbir cihazda çalıştırılmadı.
5. **UNSW-NB15 koşulları.** İki araştırma modeli bu veriyle eğitildi. Akademik kullanım serbest olarak biliniyor; yayıncının sayfası açılmadığı için koşul yeniden okunamadı. Ticari kullanım yazarların iznini gerektirir.
6. **Ruff borcu.** Eski Windows kodunda 9.288 bulgu var; CI yalnız yenisini engeller.
7. **Eski belgelerde yerel yollar.** `docs/reports/V1_*.md` ve `.claude/settings.json` önceki yayından beri depoda; bu görevde değiştirilmedi.
