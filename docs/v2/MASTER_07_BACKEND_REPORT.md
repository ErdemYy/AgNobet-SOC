# MASTER-07 Raporu · Gerçek model puanı ve yerel cihaz envanteri

24 Aralık 2026 · Dal `master-07/backend`, başlangıç `eacf371` (rc.6) · Son SHA teslim mesajında

Belgeler: [model kartı](MASTER_07_MODEL_CARD.md) · [envanter API'si](MASTER_07_INVENTORY_API.md) · [deney planı](MASTER_07_EXPERIMENT_PLAN.md) · [kanıtlar](../evidence/master-07/)

## Beş soru

1. **Bugün hangi model hangi girdide gerçek puan verdi?** 11 bilgisayar için eğitilmiş birer Isolation Forest ve birer medyan/sapma tablosu. Tek komutla görülebilen örnekte, bir ofis bilgisayarının modelin görmediği günündeki 45 dakikada 239 pencerenin 226'sı puanlandı. Kayıt CICIDS2017'den, geliştirme verisi.
2. **Bu puan canlı alarmı etkiliyor mu?** Hayır. Üründe onaylı model yok, gölge kapalı. Açık/kapalı karşılaştırmada 34 girdinin 34'ünde V1 aynı.
3. **Hangi cihazları hangi kanıtla gösterebiliyoruz?** Bu bilgisayarla konuşanları (paket), Windows'un hatırladıklarını (komşu önbelleği, varsayılan kapalı) ve yöneticinin verdiği listedekileri. Kod hazır; **gerçek ağda denenmedi**.
4. **İnternet uçları yanlışlıkla cihaz sayılıyor mu?** Hayır, ayrı bölümdeler ve cihaz sayısına girmezler.
5. **Yeni arayüz hangi API'lere güvenebilir?** `GET /api/v1/network/inventory` ve `GET /api/v1/ml/shadow` içindeki yeni `diagnosis` alanı. İkisi de salt okunur.

## Durumlar

| Durum | Değer | Veri türü | Kanıt ve sınır |
|---|---|---|---|
| AI_TRAINING | **DONE** | Kayıtlı, geliştirme | 22 model, 22,2 sn; `deviation-results.json` |
| REAL_MODEL_REPLAY | **PASS** | Kayıtlı ve yapay, ayrı | `check-recorded.json`, `check-synthetic.json` (`SYNTHETIC_PIPELINE_ONLY`) |
| FEATURE_PARITY | **PASS** | Kayıtlı | Eğitim ve ürün aynı işlevi kullanır; ayrı süreçteki puan doğrudan hesapla aynı |
| MODEL_VS_BASELINE | Isolation Forest **REJECTED_LOAD** | Kayıtlı, geliştirme | Ayırması daha iyi (11'de 9), ama işaret yükü sınırın üstünde |
| INDEPENDENT_VALIDATION | **NOT_DONE** | – | Bağımsız etiketli veri yok; oranlar `null` |
| AI03_SHADOW_ELIGIBLE | **BLOCKED** | – | Başka bilgisayarlarda eğitildi, doğrulama yok, onay yok |
| AI03_PHYSICAL | **NOT_RUN** | – | Fiziksel ağ izni kullanılmadı |
| OPERATIONAL_ML | **BLOCKED** | – | `PINNED_MODELS` boş |
| V1_PARITY | **PASS** | Kayıtlı ve kurma | 34/34 girdi, kapalı ve açık üçer tekrar; `v1-parity-on-off.json` |
| INVENTORY_API | **PASS** (kaynak ve paket) | Sahte sağlayıcı | 90 test; pakette yalnız oturumsuz durum denendi |
| WINDOWS_PROVIDER | Kod **PASS**, gerçek ağ **NOT_RUN** | Sahte Windows kitaplığı | Önbellek bu bilgisayarda hiç okunmadı |
| ROUTER_PROVIDER | **NOT_AVAILABLE** | – | Hiçbir modeme bağlanılmaz; yalnız elle verilen dosya |
| CONFIRMED_CLIENT_LIST | Kod **PASS**, gerçek liste **NOT_RUN** | DEMO | Tam ve güncel liste yoksa toplam `null` |
| PRIVACY | **PASS** | Sahte ve yapay | Cevapta IP, MAC, ad yok; analist yalnız sayı görür |
| PERFORMANCE | **PASS**, çevrimdışı | Kayıtlı ve kurma | Fiziksel ağ hızı değildir |
| PACKAGE_SMOKE | **KISMİ** | Geçici kit | Aşağıda |
| B13 | Regresyon **PASS**, fiziksel **NOT_STARTED** | Kurma | `test_live04a.py`, 24 test |
| B14 | **UNRESOLVED** | – | Port 53 ayrıcalığı yok; bağımsız referans yok |
| PRODUCTION | **NOT_APPROVED** | – | Yeni paket yapılmadı |

## Ne değişti

| Konu | Değişiklik | Yer |
|---|---|---|
| Model okuyucu | İki katı JSON biçimi; boyut, derinlik, döngü, NaN denetimi | `ai_deviation.py` |
| Gölge yolu | Sapma görevi, taramadan ayrı sayılır; durum cevabına katmanlı `diagnosis` | `ai_shadow*.py` |
| Envanter | Üç kaynak, ayrı izin ve sağlık; kendi iş parçacığı | `network_inventory.py`, `server.py` |
| Araştırma | Hazırla, eğit, tek komutla doğrula, kendi kaydından hazırla | `research/ai/deviation*.py` |

Kurallar, eşikler, alarm politikası, arayüz ve servisler değişmedi.

### Kararlar

- **Orman elendi, sınır gevşetilmedi.** Sınırlar sonuçtan önce commit'lendi. Bir ayrıntı: pencere çıkarımı, plan commit'inden hemen önce başlamıştı (ilk commit, eksik Git kimliği yüzünden reddedildi). O ana kadar hiçbir değer veya puana bakılmadı; eğitim, commit'li plan olmadan zaten başlamıyor.
- **Envanter isteği hiçbir şey başlatmaz.** Okumayı ayrı bir iş parçacığı yapar; yakalama kilidi beklemez.
- **`null` ile 0 ayrı.** Kaynak yoksa bölüm `null` gelir, boş liste gelmez.

## Hız

Bu bilgisayarda, tam hızda, 60.000 paketlik üç girdi; kapalı ve açık üçer çift.

| Ölçü | Olağan gün | mirai | spoofed_udp |
|---|---|---|---|
| Paket başına işlemci, önce → sonra (µs) | 182,8 → 174,7 | 155,7 → 166,9 | 220,8 → 226,3 |
| 256 paketlik parti p50, önce → sonra (ms) | 51,2 → 45,5 | 37,6 → 41,6 | 42,6 → 55,0 |
| Aynısı p95 (ms) | 60,9 → 55,1 | 59,0 → 57,8 | 69,4 → 79,0 |
| Sunucu belleği (MiB) | 63 → 65 | 68 → 71 | 117 → 118 |
| Gölge sürecinin tepe belleği (MiB) | 47 | 47 | 126 |
| Puanlama p50 / p95 (ms) | 0,24 / 0,44 | 0,20 / 0,35 | puan yok |
| Envanter adımı p50 / p95 (ms) | 2,3 / 4,5 | 2,0 / 2,8 | 6,5 / 22,0 |
| Kuyruk kaybı | 0 | 0 | 0 |

- Fark %−4 ile %+7 arasında. "Olağan gün"deki hızlanma ölçüm gürültüsüdür.
- İptal: kuyrukta 5.800–14.000 paket varken 0,002 sn. Olağan kapanış en çok 0,06 sn.
- `spoofed_udp`'de tek partide 0,5 sn'lik duraklama var; model ve envanter kapalıyken de aynı.

**İki sınır, eşlik koşusundan:**

- `connection_spray` (390.000 farklı hedef) gölge sürecini 384 MiB bellek sınırına ulaştırdı ve süreç kapandı. Bu bilinen tasarım; V1 aynı kaldı, ama o oturumda puan yoktur.
- `torii` tam hızda oynatılınca gölge kuyruğu 6.400–7.900 paket düşürdü. Kayıp sayıldı, etkilenen pencereler puanlanmadı.

## Testler

| Takım | Geçti | Atlandı / koşmadı |
|---|---:|---|
| Windows sunucusu ve paketleme | 1.152 | 19: 17'si gerçek motor izni ister |
| Araştırma | 706 | 0 |
| Servisler, Docker'sız | 735 | – |
| Servisler, geçici PostgreSQL ve Redis | 269 | 10: motorlar, canlı sağlayıcı, şifreli geri yükleme |
| Web arayüzü (Vitest) | 1.000 | 0 |
| Betikler ve bütçe | 69 | – |
| Durdurma zaman çizelgesi (Node) | 5 | 0 |
| **Toplam** | **3.936** | **29** |

- TypeScript ve mypy 0 hata; `apps` ve `packages` Ruff 0 bulgu; gizli bilgi taraması temiz.
- Ruff sınırı bir yeni bulgu gösteriyor: `tablet_bridge.py`, üç uzun satır. Bu dalda değil, daha önceki `3ffc56a` commit'inde eklendi. CI'da kalır; düzeltilmesi gerekir.
- `deploy/security-lab`: 20 geçti, 11'i Docker kapalı olduğu için koşmadı. Önceki matriste de yoktu.
- Playwright gerçek API testi koşulmadı: `apps` rc.6'dan beri değişmedi.

## Paket denemesi

Yeni sürüm yapılmadı. rc.6 kitinin geçici kopyasında yalnız çalışma zamanı kodu, derlemenin kendi adımıyla (`build.stage_runtime`) değiştirildi. Yayımlanmış paket okundu, değiştirilmedi.

| Deneme | Sonuç |
|---|---|
| Paketteki Python ile iki modelin puanı | **PASS**: 226 pencere, kaynakla birebir aynı |
| Roller, CSRF, oturumsuz erişim, model rotası yokluğu, kontrollü kapanış | **PASS**: 9/9; `backend-package.json` |
| Tarayıcıda gölge paneli ve sayfa kodları | **PASS**: rc.6 arayüzü yeni backend'le; gölge paneli 11 adım, 0 hata, 0 dış istek; bütün sayfalarda ham kod yok (`states.py shadow`, `codes`; kurma kayıtlar) |
| Tam duman denemesi (`session.py smoke`) | **BLOCKED**: laboratuvar 10 GB boş disk ister, kit kopyasıyla 9,76 GB kaldı. Şart düşürülmedi |
| Tam `build.py` derlemesi | **NOT_RUN**. Düzeltme (25 Aralık 2026): burada arşivin bu bilgisayarda olmadığı yazıyordu; yanlıştı, yerel paketleme önbelleğindeydi. Paket [MASTER-08'de](MASTER_08_PACKAGING.md) derlendi |

### Bulgu: `Host` denetimi web kapısında etkisiz (düşük)

API kapısı yabancı `Host` başlığını 403 ile reddediyor. Paketteki web sunucusu ise başlığı kendi adresiyle değiştirip iletiyor; bu yol rc.6'da da aynı. Yabancı ad altındaki bir sayfa çerez alamadığı için okuyamıyor (401), değişiklik de yapamıyor (403). Savunmanın bir katmanı eksik. Düzeltme `apps/web/src/proxy.ts` içinde olur ve yeni web derlemesi ister; bu görevde yapılmadı.

## Yeniden üretim

```powershell
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_check            # tek komut, 47 sn sürdü
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_matrix parity    # 34 girdi, 15 dk 41 sn
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_matrix cost      # 3 dk 42 sn, boş makinede
.\.venv-agnobet\Scripts\python.exe scripts\inventory_examples.py             # iki DEMO cevabı
```

`parity` ve `cost`, `%LOCALAPPDATA%\AgNobet\ai-research` içindeki kayıtları ister.

## Geri dönüş

- Kurulu uygulama değişmedi; geri alınacak bir şey yok.
- Kodda geri dönüş: `eacf371`. Dal birleştirilmedi ve gönderilmedi.
- Yeni özellikler zaten kapalı: gölge ve iki envanter kaynağı ayrı ayrı açılır, çıkışta kapanır.
- Araştırma dosyaları `%LOCALAPPDATA%\AgNobet\ai-research\master-07` (20 MB) silinebilir; silinirse tek komut yapay veriye geçer.

## Kalan gerçek engeller

1. **Bağımsız etiketli veri** olmadan model gölgeye alınamaz.
2. **Fiziksel ağ izni** olmadan Windows komşu önbelleği ve B13 doğrulanamaz.
3. **Kendi kaydınız** olmadan bu bilgisayara özel model eğitilemez; araç hazır.
4. Yeni paket. Düzeltme (25 Aralık 2026): arşiv bilgisayardaydı ve derleme 10 GB istemez; o şart yalnız laboratuvar denemeleri içindir. Paket [MASTER-08'de](MASTER_08_PACKAGING.md) derlendi.
