# RC2 İş Listesi

23 Aralık 2026 · **B1–B4 ve B8 `2.0.0-rc.2` ile tamamlandı** ([rapor](RC2_RELEASE_REPORT.md)). B5 [ölçüldü](RC2_PERFORMANCE_COMPARISON.md): ürün gerilemesi görülmedi. **B9–B13 [düzeltildi](LIVE_04A_REPORT.md) ve rc.3 ile paketlendi**; [kabulde](RC3_ACCEPTANCE_REPORT.md) B9 telefonda, B11 ve B12 gerçek koşuda, B10 kurgulanmış veriyle doğrulandı, B13 fiziksel ağda doğrulanmadı. B14 [çözülmedi](DNS_ALARM_INVESTIGATION.md). B6 ve B7 açık. İlk iki tablo 22 Aralık tarihli plandır.

## rc.2 kabulünde bulunanlar

| # | Bulgu | Neden | Önerilen düzeltme |
|---|---|---|---|
| B9 | Telefonda test sürerken sayfa 6.600–7.000 px | Testi başlatmak için açılan Senaryolar bölümü açık kalıyor (`attack-lab.tsx`, `fold.tsx`) | Telefon ve tablette test başlayınca bölüm kapansın; kullanıcı yeniden açabilsin |
| B10 | Durdurma onayından sonra çubuk 270 ms "İzleme sürüyor" gösteriyor | Laboratuvar ve yakalama durumu ayrı isteklerle geliyor (`session-bar.tsx`) | Yakalama durumu da gelene kadar "Durduruluyor" kalsın |

İkisi de LIVE-03'ü engellemez; fiziksel gözlemde Senaryolar bölümü kullanılmaz.

## LIVE-03'te bulunanlar

| # | Bulgu | Neden | Önerilen düzeltme |
|---|---|---|---|
| B11 | İnternet uçları "Gözlemlenen cihaz" ve "Ağdaki cihazlar" olarak sayılıyor; 256'da takılıyor | Etiket (`command-center.ts`, `live-network.ts`); uç tablosu sınırı 256 (`capture.py`) | "Gözlemlenen uç nokta"; tablo dolunca "256+" |
| B12 | Eksik saniye yokken "Boşluk" notu | Henüz gelmeyen son saniye eksik sayılıyor (`traffic-window.ts`) | Pencerenin ucundaki saniyeyi boşluk sayma |
| B13 | Yoğun trafikte sensör 2–4 saniye "Kullanılamıyor" oluyor, kapsama oturum boyu "belirsiz" kalıyor | Olası: paket zamanı ölçüm anından milisaniyeler ileride (`capture_quality.py`); doğrulanmadı | Önce hata nedenini sayaçla kaydet, sonra küçük bir zaman payı değerlendir |
| B14 | Normal kullanımda yoğun TCP 53 trafiği tek kaynak flood alarmı üretti | Kural yalnız paket ve SYN sayısına bakıyor | Eşik değiştirmeden önce bağımsız etiketli veriyle incele |

## rc.3 kabulünde bulunanlar

| # | Bulgu | Neden | Önerilen düzeltme |
|---|---|---|---|
| B15 | AI Analisti'nde "Operasyonel çıkarım" kartı `research_shadow_only` yazıyor | API kodu çevrilmeden gösteriliyor | Kodun iki dilde karşılığını yaz |
| B16 | 820 px genişlikte canlı trafik sayfası test sürerken 6.158–6.239 px | Senaryolar kapanınca yaklaşık 650 px kazanıldı; kalan uzunluğun kaynağı incelenmedi | Önce bölüm yüksekliklerini ölç |

**B15 ve B16 rc.4 ile kapandı** ([rapor](MASTER_04_05_REPORT.md)).

## rc.4'te bulunanlar

| # | Bulgu | Neden | Önerilen düzeltme |
|---|---|---|---|
| B17 | 390 px genişlikte yedi sayfada 44 pikselden küçük dokunma hedefi (onay kutuları, "İncele" bağlantıları) | rc.3'te de aynı; paket denetimi listeliyordu ama raporlanmamıştı | **Kaynakta düzeltildi** (`695414e`): dar ekran ve tablette küçük hedef 0. rc.4 paketinde açık |
| B18 | Ana sistemde kaybolan Zeek `conn.log` bildirilmiyor | Normalleştirici eksik dosyayı boş sayıyor | **Kaynakta düzeltildi** (`62acb8a`): kayıp, okunamayan ve eksik günlük ayrı bildirilir. rc.4 paketinde açık |

## Görsel bulgular

| # | Bulgu | Neden | Önerilen düzeltme | Kabul ölçütü |
|---|---|---|---|---|
| B1 | Dedektör özeti canlı sayfadan 10 saniyeye kadar geride | Özet 10 saniyede bir okuyor (`detector-health.tsx`, `SUMMARY_MS`) | İzleme sürerken daha sık okuma; kapalıyken 10 saniye | İki sayfa en çok 2 saniye farkla aynı durumu gösterir; istek sınırı aşılmaz |
| B2 | 1 / 4.096 doluluk "%0" | Yüzde tek ondalığa yuvarlanıyor | Sıfırdan büyük, %0,1'den küçük değere "<%0,1" | 0 kayıt "%0", 1 kayıt "<%0,1"; iki dilde |
| B3 | Telefonda koşu sürerken canlı sayfa 7.006 piksel | Senaryo tablosu koşu sırasında kendiliğinden açılıyor (`attack-lab.tsx`) | Telefonda yalnız süren koşu ve Durdur görünsün | Durdur her zaman görünür; sayfa boştaki uzunluğa yakın |
| B4 | Durdur'dan sonra "Normal test trafiği oluşturuluyor" kısa süre kalıyor | Durum 1,5 saniyede bir okunuyor; ara durum yok | Tıklanınca "Durduruluyor", sonuç sunucudan gelince değişsin | Metin hemen değişir; sunucu onaylamadan "Durduruldu" yazmaz |

## Teknik işler

| # | İş | Neden |
|---|---|---|
| B5 | Eşit koşullu CPU ölçümü (rc.1 ve UI-02B.1) | Artışın kaynağı ayrılamadı |
| B6 | `phase5b_database.py` geri yükleme adının konteyner kuralıyla uyumu | Komut izole testte reddediliyor. Güvenlik kuralı olduğundan ayrı inceleme ister |
| B7 | Şifreli geri yükleme için desteklenen, motorsuz bir yürütme yolu | Test korumada kalıyor |
| B8 | Geliştirme Python'unun başka projeden ayrılması | [Risk 7](RC1_REMAINING_RISKS.md) |

Öneri: B1–B4 tek küçük sürümde (`2.0.0-rc.2`). Yalnız arayüz değişir; yeni paket, tam regresyon ve kısa bir normal koşu gerekir.
