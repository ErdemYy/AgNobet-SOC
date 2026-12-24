# Faz 1 Yeniden Test Raporu · Yalnız Normal Trafik

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `212b7b4` · Veri kaynağı `lab_live`

**Sonuç: PASS.** [Plandaki](LAB_PHASE1_RETEST_PLAN.md) sekiz ölçütün (R1–R8) hepsi karşılandı. İlk koşuda açık kalan ölçüt 1.4 kapandı ve Faz 1 geçti.

Bu rapor altyapıyı değerlendirir. Tespit başarısı ölçülmedi; precision, recall, F1 ya da yanlış alarm oranı üretilmedi. Ön kayıt mühürlenmedi, DETECT-02B başlatılmadı.

## Üç düzeltmenin gerçek koşudaki durumu

| Soru | Gözlem |
|---|---|
| Ön kayıt özeti eşleşiyor mu? | **Evet.** Üç referans ve üç arşiv kaydının hepsinde `35ed8e48…6e76c7de9`, `draft-4`, `sealed = false`. Okuyucu taslak 4 özetiyle hiçbir kaydı ön kayıt gerekçesiyle reddetmedi. |
| Durdur'dan sonra yeni işlem başlıyor mu? | **Hayır.** `startedAfterStop` boş. Dosya aktarımı başlamadı, alıcıya 0 bayt ulaştı. |
| Arayüz metni doğru mu? | **Evet.** Üç koşuda da "Normal test trafiği oluşturuluyor" göründü. Eski saldırı metni görünmedi. |

## Koşular

| Oturum | Koşu | Durum | Web / DNS / aktarım | Paket | Alarm |
|---|---|---|---|---|---|
| A | 1 | `completed` | 20 / 10 / 200.000 bayt | 283 | 0 |
| B | 1 | `completed` | 20 / 10 / 200.000 bayt | 282 | 0 |
| B | 2 | `cancelled` (Durdur düğmesi) | 7 / 4 / 0 bayt | 96 | 0 |
| B | 3 | Başlamadı, kaydı yok | – | – | – |

Durdurma isteği sunucuya 08:46:51.905 UTC'de ulaştı; trafik 172 ms sonra, 08:46:52.076'da bitti. O ana kadar 7 web isteği ve 4 DNS sorgusu tamamlanmıştı; süren işlem yoktu. Yakalama sayacı ilk okumadan (52.435) kapanışa kadar 96'da kaldı. Laboratuvar boşa düştükten 6 sn sonra kuyruk 0, kayıt sayısı 3'tü.

## Ölçütler

| # | Sonuç |
|---|---|
| R1 Kayıtlar | ✓ 2 `completed`, 1 `cancelled`; iki zincir geçerli |
| R2 Ön kayıt bağı | ✓ |
| R3 Araştırma okuyucusu | ✓ 2 kabul, 1 ret (`run_cancelled`), 2 süreç oturumu, `NOT_EVALUABLE` (beklenen: örneklem yok) |
| R4 Durdurma | ✓ |
| R5 Tamamlanan koşuların içeriği | ✓ |
| R6 Arayüz metni | ✓ |
| R7 Yakalama ve kapanış | ✓ Üç yakalama da yalnız `NPF_Loopback`; iki oturumda kapanış 204, çıkış kodu 0 |
| R8 Kaynak ve saat | ✓ Saat farkı en çok 1,0 ms (sınır 50 ms) |

## Ön koşullar ve kaynaklar

- Paket `04ecaad4…`: 3.486 dosya manifestle eşleşti.
- Başlangıçta boş RAM 7,4 GiB, boş disk 21,9 GiB. Lab adresleri yalnız loopback'e gidiyor; fiziksel yakalama kapalı, otomatik başlatma kapalı, yetkilendirme yok.

| | Oturum A | Oturum B |
|---|---|---|
| En düşük boş RAM | 7,00 GiB | 7,02 GiB |
| Uygulama belleği, medyan / tepe | 175 / 300 MiB | 175 / 302 MiB |
| CPU (tek çekirdek), medyan / tepe | %6 / %159 | %4,5 / %208 |
| Boş diskteki azalma | 0,39 MiB | 0,55 MiB |

## Korunanlar

- Önceki Faz 1 profili ile iki teslim klasörü bayt düzeyinde aynı. ProfessionalLive profili (39 dosya) aynı.
- Npcap `AdminOnly = 1`, Firewall profilleri açık, 574 kural: değişmedi. Artık süreç ya da dinleyici kalmadı.
- Profilde ham yakalama dosyası yok. JSON kayıtlarında IP, MAC, kullanıcı adı ya da yol bulunmadı.

## Notlar

- **Yetki:** Ürün yönetici yetkisiyle çalıştı. Sürücü ve tarayıcı, Administrators grubu devre dışı bırakılmış bir belirteçle çalıştı. Windows bu belirteçte yüksek bütünlük düzeyini korudu; yani ayrım tam bir standart kullanıcı oturumu değildir.
- **İlk başlatma denemesi:** Sürücü kendi yetki denetiminde yanlış `whoami` programını çağırdığı için ürün başlamadan durdu. Profil, yakalama ya da koşu oluşmadı. Yol düzeltilip test bir kez yapıldı.
- **Kanıtın sınırı:** İşlem listesini ürünün kendisi tutar. Alıcı bayt sayısı ve paket sayacı onu destekler, ama bağımsız bir ağ kaydı alınmadı.
- Durdurma, işlem sürerken gelmedi. `inFlightAtStop` dalı gerçek koşuda görülmedi; çevrimdışı testlerle doğrulandı.

## Kanıt

[LAB_PHASE1_RETEST_EVIDENCE.json](LAB_PHASE1_RETEST_EVIDENCE.json) · ekran görüntüleri `screenshots/lab-phase1-retest/` · profil `AgNobet-kits\PHASE1-FIX\retest-profile`

## Sonraki kararlar (kullanıcı)

1. O3-M: taslak 4'ün mühürlenmesi. Ardından mühürlü durum ve özet için yeni Windows adayı gerekir.
2. O1, O2, O4, O7: Faz 2.
