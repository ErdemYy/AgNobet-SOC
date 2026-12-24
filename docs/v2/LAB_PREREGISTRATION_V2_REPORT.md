# Ön Kayıt final-2 Raporu (A1–A4)

> A2 gerçek koşusu ve gecikme izi toplama sonradan tamamlandı: [LAB_A2_LATENCY_REPORT.md](LAB_A2_LATENCY_REPORT.md). §5 ve §8 o günkü durumu anlatır.

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `338626f`

Ön kayıt `final-2` olarak mühürlendi, yeni Windows adayı hazır. Yakalama, laboratuvar koşusu ya da saldırı trafiği yok. DETECT-02B başlatılmadı.

| Karar | Durum |
|---|---|
| A1 Yetki ayrımı | **Kapandı.** Gerçek süreçlerde ölçüldü |
| A2 İşlem ortasında durdurma | **Çevrimdışı doğrulandı.** Gerçek koşu kullanıcı onayı bekliyor (§5) |
| A3 Sabit örneklem | **Kapandı.** `final-2` içinde |
| A4 Koşu sırası | **Kapandı.** `final-2` içinde |

## 1. Mühür

| Alan | Değer |
|---|---|
| Kimlik | `agnobet-lab-preregistration-v1/final-2` |
| SHA-256 | `dec47a5412abed3b9555cc206c65cf10855e01ac3eedcb19aa893e46f60df4a9` |
| Zaman | 2026-12-22T09:09:45Z (yerel saat) |
| Kaynak commit | `338626f8c492dabc367591214151e95da976ed04` |
| Kayıt | `research/validation/seals/lab-preregistration-final-2.json` |
| Kaydın SHA-256'sı | `aa6f60308c8e1ceed02daa5a9e530ed721807678e86f32fd68fc9c9db3734ed9` |

- **Kurallar aynı.** Test, `final-1`'in bütün hedef ve kurallarının değişmeden taşındığını doğrular. Eklenen tek bölüm çalışma protokolüdür (A3, A4).
- **`final-1` korunuyor.** Dosya değişmedi. Değişirse ya da silinirse `final-2`'nin mührü de bozulur.
- Mühür artık `study.py` dosyasını da kapsar. Çalışmanın hükmünü yalnız `study.assess_study()` verir.
- Mühür anında değerlendirilebilir lab sonucu yoktu.

## 2. A1: yetki ayrımı

**Bulgu:** Yetkili çalışan yalnız test sürücüsü değildi. Ürün, web sunucusunu, model işçisini ve varsayılan tarayıcıyı da yönetici yetkisiyle açıyordu.

**Düzeltme:** Yeni `least_privilege.py`, çocuk süreci aynı kullanıcının kısıtlı belirteciyle başlatır: yönetici grubu devre dışı, yönetici ayrıcalıkları yok, bütünlük düzeyi orta. Böyle bir belirteç üretilemezse süreç başlatılmaz.

Duman testinde ölçülen düzeyler ([kanıt](../evidence/detect-02a-3/seal-v2-smoke.json)):

| Süreç | Düzey |
|---|---|
| Ürün API'si ve yakalama (`python.exe`) | Yüksek: Npcap `AdminOnly` bunu gerektiriyor |
| Web sunucusu (`node.exe`) | Orta |
| Test sürücüsü ve tarayıcı | Orta |

- Test oturumu artık depodaki `scripts/lab_session/` ile yapılır. İki taraf da düzeyi denetler, uymazsa çalışmaz. Saldırı senaryosu modu yoktur.
- Windows, Npcap ve Firewall ayarları değişmedi.

**Kalan sınırlar:**

- `tshark` ve `dumpcap` yüksek yetkiyle çalışmayı sürdürür. Paket çözümlemesini ayırmak, Faz 1'de doğrulanan yakalama yolunu değiştirir; yapılmadı.
- Test başlatıcısı ürünü açtığı için yetkilidir.
- Model işçisi gerçek bir çocuk süreçle, tarayıcı açma ise yalnız komut düzeyinde test edildi. Duman testi ikisini de kullanmaz.

## 3. A3: sabit örneklem

**180 birim:** 6 oturum × 30 koşu. Her oturumda 7 `dos`, 7 `ddos`, 16 `normal`. Toplam 21 `syn_flood`, 21 `udp_flood`, 42 `ddos`, 96 `normal`. Ek koşu yok, sonuca bakarak durma yok, sürüm başına tek çalışma.

| Durum | Ölçüt | İşlem |
|---|---|---|
| **Hiç başlamadı** | Referans kaydında üreteç başlamamış; trafik ve gözlem yok | Aynı sıra yeniden denenir, en çok 3 deneme; hepsi kayıtta |
| **Teknik olarak geçersiz** | Üreteç yarıda kesildi, paket yakalanmadı, referans eksik ya da kimlik uyuşmuyor. Karar dedektör çıktısına bakmaz | Geçersiz kalır; yinelenmez, yerine koşu eklenmez |
| **Dedektör başarısızlığı** | Tamamlanmış trafikte kaçırma, yanlış sınıf, çekimserlik, yanlış alarm ya da okunamayan çıktı | Sayılır; yinelenmez, çıkarılmaz |
| **Listede olmayan neden** | – | Dedektör başarısızlığı sayılır |

Hüküm:

- **`TARGETS_NOT_MET`:** 180 birim tamam ve hedef karşılanmadı. Çalışma yarım kalsa bile, kalan bütün birimler doğru olsaydı dahi hedefe ulaşılamıyorsa sonuç yine budur. Yarım bırakmak başarısızlığı gizleyemez.
- **`NOT_EVALUABLE`:** Eksik, geçersiz ya da sıra dışı birim var ve başarısızlık kesinleşmedi. Oran üretilmez, sayılar raporlanır.
- **`TARGETS_MET`:** Yalnız 180 geçerli birim ve bütün hedeflerle.

**Sonucu:** Tek bir kaçırma ya da yanlış alarm çalışmayı `TARGETS_NOT_MET` yapar. Başlamış tek bir geçersiz koşu ise çalışmayı en iyi durumda `NOT_EVALUABLE` bırakır.

**Bulunan ve kapatılan açık:** Okuyucu, listesinde olmayan bir dedektörün alarmını geçersiz kayıt sayıp düşürüyordu. Bu, gerçek bir yanlış alarmı gizleyebilirdi. Çalışma hükmünde artık yanlış alarm sayılır.

**Ajanın eklediği ayrıntılar:** 3 deneme sınırı, eksik çalışmanın hükmü ve listede olmayan nedenin başarısızlık sayılması. A3 kararını uygulamak için gerekliydi. Değiştirmek istersen `final-3` gerekir; henüz sonuç olmadığı için bu şimdi güvenlidir.

## 4. A4: koşu sırası

- Sıra, sabit bir metnin SHA-256 sıralamasıyla üretildi. Metin yalnız ön kayıt kimliğini, oturum, senaryo ve kopya numarasını içerir; sonuç ya da rastgele durum içermez.
- 180 koşunun tam sırası mühürlü kayıtta ve paketin içinde yazılı.
- Değerlendirici, arşivin zincirli sırasını bu listeyle karşılaştırır. Fazla, yer değiştirmiş ya da başka oturuma ait koşu çalışmayı `NOT_EVALUABLE` yapar; bu koşulardaki hatalar da raporda görünür.
- İlk koşudan önce ön kayıt özeti, paket özeti ve yeni, boş profil commit ile ilan edilir. Bu adımı kod denetleyemez.

## 5. A2: işlem ortasında durdurma

**Çevrimdışı:** 36 yeni test. Durdurma; 20 web isteğinin, 10 DNS sorgusunun ve 4 aktarım parçasının her birinin ortasına denk getirildi. İki testte de gerçek bir `127.0.0.1` soketi aktarım sırasında tıkandı. Hiçbirinde sonradan işlem başlamadı; süren işlem `inFlightAtStop` olarak kaydedildi ve koşu soketin 2 sn sınırı içinde kapandı.

**Gerçek koşu için istenen onay (verilmedi):**

- [ ] **A2-N.** `SEAL-V2` adayıyla, yeni `SEAL-V2\stop-profile` klasöründe, yalnız `normal` senaryosu; en çok 6 kısa koşu ve bunların Npcap loopback yakalaması. Her koşu yaklaşık 3. saniyesinde durdurulur; süren işlem yakalanınca test biter.

Geçme ölçütü: bütün koşular `cancelled`, `startedAfterStop` boş, dosya aktarımı yok, temiz kapanış.

**Sınır:** Yerelde bir web isteği ortanca 1,2 ms sürüyor. Durdurma zamanlanarak gönderilir, ama 6 denemede işleme denk gelmesi garanti değildir. Denk gelmezse bu dal çevrimdışı doğrulanmış sınırlılık olarak kalır. Kayıtlar Faz 2 örneklemine girmez, çünkü Faz 2 yeni ve boş profil ister.

## 6. Windows adayı

`%USERPROFILE%\Documents\AgNobet-kits\SEAL-V2\delivery\`

| Dosya | SHA-256 |
|---|---|
| `Agnobet-SEAL-V2-Windows.zip` · 106.935.947 bayt | `57d5f59399c0a0f4ed50843c28b3ec1119f20c7bfce333742e820b06a111b2f5` |
| `WINDOWS_LIVE_MANIFEST.json` | `b19950fdfe8a4dbcb2389191066c38c8279e325db6ae2b8140eef1f950f5b5fa` |

- 3.487 dosya; ZIP ve çıkarılmış klasör manifestle eşleşti.
- Önceki adaydan farkı: `lab_preregistration.py`, `launch.py`, `model_runtime.py` ve yeni `least_privilege.py`. Yakalama, dedektör, eşik ve üreteç dosyaları aynı.
- Paket aracı adında "final" geçen arşivi reddettiği için ad `SEAL-V2`.
- **Duman testi (yalnız HTTP ve tarayıcı):** `final-2`, `sealed = true`, yakalama boşta, koşu kaydı yok, dış istek yok, kapanış 204, çıkış kodu 0.
- Kurulmadı, yayımlanmadı; gerçek koşuda kullanılmadı.

## 7. Kontroller

| Kontrol | Sonuç |
|---|---|
| Windows arka ucu | 839 geçti, 19 atlandı |
| Araştırma | 239 geçti (123 + 110 + 6) |
| Vitest | 802 geçti |
| TypeScript, ESLint; araştırma ruff ve mypy; `git diff --check` | Temiz |

- İlk turda `test_startup_discovery.py` içindeki bir test, her şey aynı anda çalışırken yerel HTTP zaman aşımına uğradı. O parçanın tamamı ayrı koşuda geçti (158/158).
- Atlanan testler gerçek IDS motoru ya da yerelde olmayan veri ister.
- Web kaynakları değişmediği için production build yeniden alınmadı.
- Faz 1 kanıtları, önceki paketler ve ProfessionalLive profili değişmedi.

## 8. Kalan somut engeller

1. **A2-N onayı** ya da A2'nin sınırlılık olarak kabulü.
2. **Faz 2 sürücüsü yok.** 180 koşuyu mühürlü sırayla, her çağrıda tek senaryo başlatarak yürütmeli ve hiç başlamayan koşuyu aynı sırada yeniden denemeli. Mevcut sürücü yalnız `normal` çalıştırır.
3. **Gecikme izi toplama yok.** Geçerli gecikme izi olmadan hedefler karşılanmış sayılmaz. Sürücü, arayüzdeki görünme damgalarını K5 koşullarıyla kaydetmeli.
4. **O1, O2, O4, O7** Faz 2 izinleri verilmedi.
