# UI-02B.1 Kabul Raporu · Yalnız Normal Trafik

22 Aralık 2026 · `integration/v2` · Başlangıç HEAD `b28e35d` · Veri kaynağı `lab_live` (TEST / LAB)

**Teknik kabul: PASS.** Paket izole loopback'te üç normal koşuyu yürüttü: ikisi tamamlandı, biri Durdur düğmesiyle iptal edildi. Alarm oluşmadı. Karşılaştırılan arayüz değerleri API ile eşleşti. Beş arayüz bulgusu açık; hiçbiri ölçülen değeri bozmuyor.

**Görsel kabul: verilmedi, karar kullanıcının.** Sonuç üretim onayı değildir. Tespit başarısı ölçülmedi; kayıtlar DETECT-02B örneklemine girmez.

[Ölçümler](UI_02B1_RUNTIME_METRICS.json) · [Görsel inceleme](UI_02B1_VISUAL_ACCEPTANCE.md) · Görüntüler *(görsel yerel arşivde)* · [Temizlik planı](RESOURCE_CLEANUP_PLAN.md) · [UI-02B.2 planı](UI_02B2_IMPLEMENTATION_PLAN.md)

## Ön kontroller

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, temiz çalışma dizini | ✓ |
| Paket `552b89d2…6386f3b56`, manifest (3.490 dosya) | ✓ |
| Önceki görevden kalan süreç | Takılı kalmış bir ölçüm komutum vardı; durduruldu. Kullanıcı uygulamasına dokunulmadı |
| Boş RAM (sınır 6 GiB) | ✓ Oturumlardan önce 7,35 ve 7,29 GiB. İlk bakışta 5,46 GiB'dı; kendiliğinden yükselene kadar beklendi |
| Boş disk (sınır 10 GiB) | ✓ 12,8 GiB |
| Npcap AdminOnly, loopback yalıtımı | ✓ |
| Yetki ayrımı, tek yönetici oturumu | ✓ Web sunucusu, test sürücüsü ve tarayıcı standart düzeyde |
| Arşiv bütçesi, `final-2`, fiziksel yakalama kapalı | ✓ |

Gözlem kodu önce kurgulanmış veriyle, yakalama yapmadan iki kez denendi. Bu denemeler koşu sayısına girmez.

## Koşular

| Oturum | Koşu | Durum | Web / DNS / aktarım | Paket | Alarm |
|---|---|---|---|---|---|
| A | 1 | `completed` | 20 / 10 / 200.000 bayt | 283 | 0 |
| B | 1 | `completed` | 20 / 10 / 200.000 bayt | 279 | 0 |
| B | 2 | `cancelled` | 7 / 4 / 0 bayt | 95 | 0 |

**Durdurma:** İstek 16:48:21.952 UTC'de ulaştı, trafik üreteci 240 ms sonra bitti. `startedAfterStop` boş, dosya aktarımı başlamadı. Paket sayısı altı saniye sonra da 95'ti.

## Arayüz doğrulaması

| Konu | Sonuç | Gözlem |
|---|---|---|
| Komuta Merkezi yerleşimi ve göstergeleri | ✓ | Dört okumada API ile aynı |
| 120 saniyelik eksen | ✓ | −120, −90, −60, −30 ve son ölçüm saati |
| Oturum başlangıç işareti | ✓ | Dört okumada doğru konumda |
| Eksik ölçüm aralıkları | ✓ | 1–2 eksik saniye boşluk olarak kaldı, sıfır çizilmedi |
| Grafik ve API eşliği | ✓ | Paket/sn dört okumada, bit/sn iki okumada aynı |
| Topoloji uç kodları | ✓ | Kısa kodlar kesilmeden okunuyor |
| Bağlantı kalınlığı ve paket payı | ✓ kısmen | Tek bağlantı, %100 pay, en kalın düzey. Farklı kalınlıklar gerçek koşuda oluşmadı |
| Dedektör sağlık tablosu | ✓ | Altı okuma, 48 satır, 0 uyuşmazlık |
| Ortak ve özel kapasite | ✓ | "Ortak havuz: 32 / 120.000"; beacon "Ayrı tablo" |
| Öncelikli inceleme | ✓ kısmen | "Kural tabanlı" etiketi ve boş durum. Sinyalli hali oluşmadı |
| Kaynak adı | ✓ | "İzole laboratuvar" iki sayfada da aynı |
| SSE | ✓ | Sekme başına en çok 1 akış |
| HTTP yedeği | ✓ | Üçüncü sekme 610 ms'de HTTP'ye geçti, değerler ilerledi. Akışa 15,1 sn sonra döndü; bu an koşunun bitişinden sonraydı |
| İzleme kapalı ve son oturum | ✓ | Kaynak, başlangıç, süre, paket ve uç sayısı API ile aynı |
| Uygulama kapanınca | ✓ | Beş gösterge ve dedektör tablosu "Bilinmiyor"; son başarılı okuma saati yazıyor |
| Sayfa hatası, dış istek | ✓ | 0 / 0 |

## Bulgular

Ürün kodu bu görevde değiştirilmedi. Düzeltmeler [UI-02B.2 planında](UI_02B2_IMPLEMENTATION_PLAN.md).

| # | Bulgu | Önem |
|---|---|---|
| R1 | "Bitiş nedeni" ham kod gösteriyor: `attack_lab_done`. Kullanıcının durdurduğu koşuda da aynı kod var | Orta |
| R2 | Canlı trafikteki "Kaynak → hedef" sütununda ad kesiliyor ("82d55f14 · bu bil…") | Orta |
| R3 | Aynı uç canlı sayfada "bu bilgisayar", topolojide "En yoğun uç" | Düşük |
| R4 | DNS ve Dışa veri yükleme, havuzda kaydı varken "Trafik bekliyor" diyor. Gerçek neden, tamamlanmış pencerenin henüz olmaması | Orta |
| R5 | Laboratuvar metni her düğmenin saldırı paketi ürettiğini söylüyor; normal senaryo üretmiyor | Düşük |

**Düzeltme:** UI-02B.1 belgelerindeki "kesilen metin 0" sonucu eksikti. Denetim, içinde başka öğe bulunan alanlardaki kesilmeyi görmüyordu; R2 bu yüzden kaçtı. İlgili üç belgeye not eklendi.

## Kayıt bütünlüğü

- Referans ve arşiv zincirleri geçerli; üç koşunun kayıtları mühürlü `final-2` özetini taşıyor.
- Araştırma okuyucusu 2 koşuyu kabul etti, 1 koşuyu `run_cancelled` ile reddetti. Yanlış özetle 0 kabul.
- Mühürlü değerlendirme `NOT_EVALUABLE`; değerlendirilen birim 0, 180 sıra yeri boş.
- İki oturum da 204 ve çıkış kodu 0 ile kapandı; kalan ürün süreci ve ham PCAP yok.
- Önceki paketler ve kanıtlar (53/53), eski kabul profilleri (23/23) ve ProfessionalLive (39/39) aynı. Güvenlik duvarı kural sayısı önce ve sonra 580.

## Kaynak kullanımı

| | Oturum A | Oturum B |
|---|---|---|
| Bellek, ortanca / tepe | 176 / 306 MiB | 159 / 305 MiB |
| CPU, ortanca / tepe (tek çekirdek yüzdesi) | %3 / %134 | %3 / %142 |
| En düşük boş RAM | 6,77 GiB | 6,62 GiB |
| Disk | 1,0 MiB | 2,0 MiB |

## Doğrulanamayanlar

- **Isınmanın tamamlanması.** Trafik en çok 19,3 saniye gözlendi, 30 saniye gerekiyor. Süre uzatılmadı.
- **Alarm satırı ve sinyalli Öncelikli inceleme.** Alarm oluşmadı.
- **Kapasite kaybı ve farklı bağlantı kalınlıkları.** Bu trafikte oluşmuyor.
- **Süren işlem ortasında durdurma.** `NOT_OBSERVED`; daha önce A2'de gözlenmişti.
- **Koşu sürerken akışa dönüş.**
- **Fiziksel ağ, gerçek telefon ve tablet.** Küçük ekranlar masaüstü tarayıcısında taklit edildi.
