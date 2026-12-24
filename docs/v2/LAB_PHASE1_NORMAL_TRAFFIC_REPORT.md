# Faz 1 Normal Trafik Kabul Raporu

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `961bbcb` · Veri kaynağı `lab_live`

> Bu rapor ilk koşuyu anlatır. Açık kalan ölçüt 1.4 [yeniden testte](LAB_PHASE1_RETEST_REPORT.md) kapandı; Faz 1'in güncel durumu PASS.

**Sonuç: KISMİ.** Sekiz ölçütün yedisi karşılandı. Ölçüt 1.4 kısmen karşılandı: Windows adayı koşu kayıtlarına ön kayıt özetini yazmıyor. Planın 6. adımı aynen uygulanınca okuyucu beş kaydın beşini de reddediyor. Bu, DETECT-02B için engeldir.

Bu rapor altyapıyı değerlendirir. Tespit başarısı ölçülmedi; precision, recall, F1 ya da yanlış alarm oranı üretilmedi.

[Kanıt](LAB_PHASE1_EVIDENCE.json) · [Kaynak raporu](LAB_PHASE1_RESOURCE_REPORT.md) · [Plan](LAB_NORMAL_TRAFFIC_ACCEPTANCE_PLAN.md) · [Kabul kartı](DETECT_02B_ACCEPTANCE_CARD.md)

## 1. Ön kontrol

Kullanıcı O1-N, O2-N, O7-N ve O4'ü yalnız Faz 1 için onayladı.

| Kontrol | Sonuç |
|---|---|
| Paket | ZIP `6b2072d4…` ve manifest `c80d9941…` teslim belgeleriyle aynı. 3.485 dosya ZIP'te ve çıkarılmış klasörde manifestle eşleşti. |
| RAM ve disk | 7,2 GiB ve 22,9 GiB boş |
| Yalıtım | Lab adresleri yalnız loopback sahte arayüzünde, ağ geçidi ve yönlendirme yok |
| Npcap | Çalışıyor, `AdminOnly = 1`, loopback aygıtı var |
| Fiziksel yakalama | Ürün ayarı kapalı, ağ yetkilendirmesi 0, `autoStart = false` |

**Yetki:** Npcap `AdminOnly` olduğu için ürün yönetici yetkisi ister. Aracı oturumunun kabuğu zaten yükseltilmişti ve ürün bu yetkiyi devraldı. Ek yetki istenmedi, ama test sürücüsü ve tarayıcısı da yükseltilmiş çalıştı. Sonraki koşuda yalnız ürünün yükseltilmesi daha doğru olur.

## 2. Gerçekleşen koşular

| Oturum | Koşu | Durum | Süre | Paket | Web / DNS | Sinyal |
|---|---|---|---|---|---|---|
| A · `proc/e60889d6…` | 1 | `completed` | 38,5 sn | 274 | 20 / 10 | 0 |
| A | 2 | `completed` | 31,4 sn | 277 | 20 / 10 | 0 |
| A | 3 | `completed` | 30,9 sn | 279 | 20 / 10 | 0 |
| B · `proc/0dd9b37d…` | 1 | `completed` | 30,3 sn | 280 | 20 / 10 | 0 |
| B | 2 | `cancelled` | 18,5 sn | 106 | 7 / 4 | 0 |
| B | 3 | Başlamadı, kayıt yok | — | — | — | — |

- Oturumlar arasında uygulama kapatılıp yeniden başlatıldı.
- B'nin ikinci koşusu arayüzdeki **Durdur** düğmesiyle durduruldu. Üreteç yaklaşık 0,7 sn sonra bitti ve kuyruk boşaldı.
- Diğer sekiz senaryonun hiçbiri çalışmadı.

## 3. Kabul ölçütleri

| # | Sonuç | Kanıt |
|---|---|---|
| 1.1 Yalıtım ve yakalama | ✓ | Beş koşuda yalıtım geçti. Beş yakalama da `attack_lab_done` ile durdu, `captureStopReason` boş. |
| 1.2 Referans günlüğü | ✓ | 4 `completed`, 1 `cancelled`. Zincir geçerli, 2 `runGroup`, 2 `processSession`, saat `perf_counter`, sensör alanı yok. |
| 1.3 Arşiv | ✓ | 5 ayrı dosya, zincir geçerli, 5 referans özeti birebir eşleşti. Adres ya da ham paket yok. |
| 1.4 Araştırma okuyucusu | **Kısmi** | Ön kayıt özeti istenmeden: 4 kabul, 1 ret (`run_cancelled`), 2 grup, `NOT_EVALUABLE`. Taslak 4 özetiyle: 0 kabul, 5 ret (`preregistration_mismatch`). |
| 1.5 Beklenmeyen alarm | ✓ | Sinyal ve alarm yok |
| 1.6 Alarm sayfası damgası | ✓ | `alert_served`, `perf_counter`; saat alanı A ve B'de farklı. Alarm olmadığından uçtan uca gecikme ölçülmedi. |
| 1.7 Saat | ✓ | UTC ile monotonik fark: A 1,4 ms, B 2,8 ms (sınır 50 ms) |
| 1.8 Kaynak | ✓ | En düşük boş RAM 6,66 GiB, disk azalması toplam 2,4 MiB |

**Zincir başları:**

- `archiveHead`: `d562a6fcca007d95e8769e822f76c0d3c0fce653788a41bca411cf99002adb12`
- `referenceHead`: `62a9db0875fbfd8daa98b61262bc1d42ed967b694e9fe0743287691de2d48b85`

**Kapanış:** İki oturumda da kapatma isteği 204, çıkış kodu 0. Port, uygulama ve yakalama süreci kalmadı.

**Korunanlar:** Mevcut ProfessionalLive profilindeki 39 dosya önce ve sonra aynı. Npcap ayarı, Firewall profilleri ve kural sayısı (574) değişmedi.

## 4. Bulgular

Ürün kodu ve eşikler değiştirilmedi.

1. **Ön kayıt özeti kayıtlara yazılmıyor (DETECT-02B engeli).** `server.py` `AttackLab`'ı `preregistration` vermeden kuruyor. Arşivde alan `null`, referansta 64 sıfır. Özeti dışarıdan vermenin bir yolu da yok. Birim testleri değeri doğrudan verdiği için açık daha önce görünmedi. Bu hâliyle Faz 2'nin bütün koşuları mühürlü özete karşı reddedilir. Çözüm küçük bir ürün değişikliği, yeni paket ve Faz 1'in bu kısmının yeniden doğrulanmasıdır.
2. **Durdur, `normal` üretecinin son adımını atlamıyor.** İstek döngüsü kesildikten sonra 200 KB'lık yerel aktarım yine yapıldı. Sınırlı ve yalnız loopback'te; kayıt doğru biçimde `cancelled`.
3. **Arayüz metni yanıltıcı.** `normal` koşusunda da "Saldırı trafiği gönderiliyor" yazıyor.
4. **Süre farkı.** Referansta `plannedSeconds = 25`, üretecin gerçek süresi yaklaşık 19,7 sn. Kabulü etkilemez.

## 5. Sınırlılıklar

- **Fiziksel adaptörler:** Hiçbir fiziksel adaptörde yakalama başlatılmadı; beş yakalama süreci de yalnız `NPF_Loopback` kullandı. Ancak ürün her koşudan önce adaptör listesini yeniliyor (`tshark -D`, `dumpcap -L`). Bu, etkin fiziksel adaptörün bağlantı türünü de sorgular; paket okumaz.
- Tarayıcı başsız Chromium idi ve sekme `visible` bildirdi. Kullanıcının kendi tarayıcısı sınanmadı.
- Üçlü `normal` kuyruğu arayüzden seçilemiyor. Bu yüzden oturum açmış sayfanın API'siyle başlatıldı; durdurma gerçek düğmeyle yapıldı.
- Gizlilik taraması referans günlüğünü, koşu kayıtlarını ve `attack-lab.json` dosyasını kapsar.
- Faz 1 koşuları Faz 2 örneklemine sayılmaz. Sinyal olmaması tespit başarısı kanıtı değildir.

## 6. Görsel kanıt

Yalnız laboratuvar paneli; hesap ya da ağ bilgisi içermez.

| Oturum | Çalışırken | Sonuç |
|---|---|---|
| A | Görüntü *(görsel yerel arşivde)* | Alarm yok *(görsel yerel arşivde)* |
| B | Görüntü *(görsel yerel arşivde)* | Durduruldu *(görsel yerel arşivde)* |

## 7. DETECT-02B hazırlığı

**Hazır değil.** Sırasıyla gerekenler:

1. Bulgu 1 için ürün değişikliği kararı ve yeniden doğrulama.
2. O3-M ile ön kaydın mühürlenmesi. Özet ürüne mühürden sonra verilmelidir.
3. Faz 2 için ayrı O1, O2, O4 ve O7 onayları.

Faz 1 profili (`DETECT-02A3\phase1-profile`) silinmedi. Yönetici parolası hiçbir yere kaydedilmedi; gerekirse uygulamanın `--reset-password` seçeneği kullanılır.

`USER_VISUAL_ACCEPTED` ve `PRODUCTION_READY` yalnız kullanıcı kararıdır.
