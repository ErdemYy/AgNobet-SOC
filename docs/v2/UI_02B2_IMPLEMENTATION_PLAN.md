# UI-02B.2 Uygulama Planı

22 Aralık 2026 · **Yalnız plan; kod yazılmadı.** Uygulama kullanıcı onayı ister.

Sıra önemli: önce arayüz, sonra motor alanı, en son sürüm. Böylece tek paket ve tek kabul koşusu yeter.

## 1. Kabulde çıkan bulgular

| # | İş | Yer | Kabul ölçütü |
|---|---|---|---|
| R1 | Bitiş nedeni için TR/EN sözlük; bilinmeyen kod "Diğer" ve ayrıntıda ham değer | Arayüz | Ekranda ham kod yok |
| R1b | Durdurulan koşu ile biten koşuyu ayırmak. Sunucu iki durumda da `attack_lab_done` yazıyor | `server.py`, ayrı onay | İptal edilen koşuda "Kullanıcı durdurdu" |
| R2 | "Kaynak → hedef": kod her zaman tam, rol ikinci satırda | Canlı trafik | 390–1920 arasında kesilme 0 |
| R3 | Topolojide de "bu bilgisayar" rolü | Topoloji | Aynı uç iki sayfada aynı adla |
| R4 | Kayıt var, pencere yoksa "İlk pencere bekleniyor"; kayıt yoksa "Trafik bekliyor" | Dedektör tablosu | İki durum ayrı test edilir |
| R5 | Laboratuvar metni: normal senaryo saldırı üretmez | Metin | TR ve EN |
| — | Yerleşim denetimi iç içe öğelerdeki kesilmeyi de ölçsün | `scripts/lab_session/` | Mevcut R2 hatasını yakalar |

R1b yapılmazsa R1 iki durumu ayıramaz ve metin "Laboratuvar koşusu sona erdi" olmalı.

## 2. Beacon kapasitesi

[API önerisi](UI_02B2_API_PROPOSAL.md) geçerli: `ownTable {kind, items, limit}`, salt okunur.

1. Motorda yalnız okuma eklenir; eşik, sınır ve karar yolu değişmez.
2. Aynı kayıtlarla eski ve yeni motorun sinyalleri birebir karşılaştırılır.
3. Arayüz `812 / 4.096` yazar. Alan yoksa bugünkü "Ayrı tablo" kalır.
4. Dolu tablo ile kayıp ayrı gösterilir.

## 3. Sayfa uzunluğu (G16, G17)

| Sayfa | Bugün | Hedef | Nasıl |
|---|---:|---:|---|
| Canlı trafik, etkin, masaüstü | 5.389 px | ≤ 3.600 px | Laboratuvar ve gelişmiş araçlar kapalı bölüm; sekiz dedektörde yalnız sorunlu satırın açıklaması açık |
| Komuta Merkezi, telefon | 2.235 px | ≤ 1.700 px | Topolojide ilk 3 uç ve "Tümünü göster"; Son olaylar 3 satır |

Hedefler tasarım hedefidir, ölçülmüş sonuç değil. Gizlenen bölümde sorun varsa başlıkta sayı görünür. Çalışan laboratuvar koşusunda bölüm kendiliğinden açılır; Durdur düğmesi hiçbir zaman gizlenmez.

## 4. Sürüm: 2.0.0-rc.1

[Geçiş planı](VERSION_2_RC1_PLAN.md) geçerli. Tek kaynak `apps/web/package.json`.

- **Eşlik testi:** alt bilgi, `/health/ready`, `RELEASE.json`, manifest ve arşiv adı aynı pakette karşılaştırılır. Uyuşmazlıkta paket üretilmez.
- **`RELEASE.json` ve manifest:** elle yazılmaz, `build.py` üretir. Kaynak commit temiz ağaçtan alınır.
- **Eski paketler** `1.6.0` olarak kalır.
- Git etiketi ayrı onay ister. `rc` üretim onayı değildir.

## 5. Motor kimliği

- Yeni pakete ait ayrı bir motor manifesti yazılır; biçim [DETECT-03A manifesti](DETECT_03A_ENGINE_MANIFEST.json) ile aynı. Eski manifest değişmez.
- `live_ids.py` özeti `9ff185a6…` değerinden yeni değere geçer; ikisi de kaydedilir. R1b yapılırsa `server.py` için de aynısı geçerli.
- Dedektör, yapılandırma ve alarm politikası sürümleri aynı kalır. Fark varsa iş durur.
- Ürün sürümü ile motor kimliği ayrı alanlardır; `2.0.0-rc.1` motorun değiştiği anlamına gelmez.

## 6. `final-2` uyumluluğu

| Soru | Ön değerlendirme |
|---|---|
| Mühürlü dosya değişir mi? | Hayır |
| Mühür belirli bir pakete bağlı mı? | Hayır; ilk koşudan önce paket özetinin ilanını ister |
| Hedef, sıra, eşik, çekimserlik değişir mi? | Hayır |
| Sonuç görülmeden mi değişiyor? | Evet, 180 koşunun hiçbiri yapılmadı |
| Yeni ön kayıt gerekir mi? | Öngörülmüyor; sinyal eşliği testi başarısız olursa yeniden değerlendirilir |

Uygulama bitince [mühür etkisi incelemesi](DETECT_02B_SEAL_IMPACT_REPORT.md) yeni özetlerle güncellenir. Mühürlü koşulardan biri yapıldıktan sonra motor değiştirilmez.

## Aşamalar

1. Arayüz bulguları ve denetim aracı.
2. Sayfa uzunluğu.
3. `ownTable`, onaylıysa R1b; sinyal eşliği.
4. Sürüm geçişi.
5. Tam testler, yeni paket, yeni motor manifesti, `final-2` incelemesi.
6. Ayrı onayla en fazla üç normal loopback koşusu.

Paket için yaklaşık 1,5 GiB, deneme paketleriyle 3 GiB boş alan ayrılmalı.

## Gereken kararlar

1. `ownTable` eklensin mi?
2. R1b için `server.py` değişsin mi?
3. Sürüm geçişi bu işin sonunda mı yapılsın? Önerim evet.
