# MASTER-08 · Hangi işlev nereye gitti?

24 Aralık 2026 · [Rapor](MASTER_08_REPORT.md)

Hiçbir eski adres kaldırılmadı; yer imleri ve olay bağlantıları çalışır. Yeni adresler: `/live/traffic`, `/live/lab`, `/devices`, `/threats`. Üst çubukta altı bölüm var: **İzleme, Cihazlar, Tehditler, Durum ve kayıtlar, Ölçüm ve analiz, Yönetim**. Son üçü 25 Aralık'ta kullanıcının isteğiyle Diğer menüsünden çubuğa taşındı; sayfaları çubuğun altında sekmedir. Kalanlar **Diğer** menüsündedir. 1.200 pikselden dar pencerede ve telefonda bu üç bölüm yine Diğer'de listelenir. Bütün sayfalar Ctrl K ile aranır.

Roller: **Y** yönetici, **A** analist. Yetkiyi her zaman sunucu denetler. Testler: **B** bileşen testi (Vitest), **E** üretim derlemesi ve gerçek yerel API ile tarayıcı testi (`apps/web/e2e-windows`), **S** sunucu sürümünün tarayıcı testi (`apps/web/e2e`).

## İzleme

| İşlev | Eski yer | Yeni yer | Rol | Test |
|---|---|---|---|---|
| İzlemeyi başlatma (beyan, ağ seçimi, süre, onay) | `/live`, "Oturum ve kaynak" | `/live` → "İzlemeyi başlat" | Y | B `live-network-studio`, E `monitor` |
| Durdurma | `/live`, üst şerit | `/live` düğmesi ve her sayfadaki oturum şeridi | Y | B `monitor-view`, E `monitor` |
| Durdurma reddedildi, bağlantı koptu | `/live` | Aynı yerde, tekrar deneme düğmesiyle | Y, A | E `monitor` |
| Paket ve bayt hızı, giden ve gelen | `/live` | `/live` (özet), `/live/traffic` (grafik, saniye saniye) | Y, A | E `screens` |
| Bağlantılar, protokoller, adresler, oturum olayları | `/live` | `/live/traffic` sekmeleri | Y; adresler yalnız Y | B `live-network-studio` |
| Ölçüm kalitesi, kayıp, işlem süresi | `/live` | `/live/traffic` → "Ölçüm güvenilir mi?" | Y, A | B `live-network-studio`, `reply-facts` |
| Hangi denetimler çalışıyor | `/live#detectors` | `/live/traffic` → "Hangi denetimler çalışıyor?" | Y, A | B `detector-health` |
| Araştırma, ölçüm geçmişi, motor süreleri | `/live` | `/live/traffic` → "Araştırma ve ölçüm araçları" | Y, A | B `live-network-studio` |
| Güvenli deneme | `/live#lab` | `/live/lab`; eski bağlantı oraya götürür | Y | B `attack-lab`, E `monitor` |

## Tehditler

| İşlev | Eski yer | Yeni yer | Rol | Test |
|---|---|---|---|---|
| Canlı uyarılar ve inceleme kararı | `/live#alerts` | `/threats` | Y, A | B `live-alerts`, E `screens` |
| Kural işaretleri ve ayrıntısı | `/detections` | Aynı adres, "Sinyaller" sekmesi | Y, A | B, S `detections` |
| Olaylar ve inceleme kayıtları | `/incidents` | Aynı adres, "Olaylar" sekmesi | Y, A | B, S `incidents`, `investigation` |
| Tehdit istihbaratı | `/intelligence` | Aynı adres, "Bilinen tehditler" sekmesi | Y, A | B, S `intelligence` |

## Cihazlar

| İşlev | Eski yer | Yeni yer | Rol | Test |
|---|---|---|---|---|
| Görülen cihazlar, harita ve liste | Yoktu | `/devices` | Y liste, A sayılar | B `devices-view`, E `screens` |
| Windows cihaz belleği ve istemci listesi | Yalnız API | `/devices` → "Bu bilgi nereden geliyor?" | Y | B `devices-view` |

## Durum ve kayıtlar, Ölçüm ve analiz, Yönetim ve Diğer

| İşlev | Eski ad | Yeni ad ve adres | Rol | Test |
|---|---|---|---|---|
| Bütün göstergeler | Komuta Merkezi | Genel durum · `/command-center` | Y, A | B `command-center`, E `pages`, S `soc` |
| Kayıtlar | Telemetri | Ağ kayıtları · `/telemetry` | Y, A | B, S `telemetry` |
| 3B harita | Yörünge haritası | Yörünge haritası · `/orbital` | Y, A | B, S `orbital` |
| Eski özet | Klasik genel bakış | Kayıt özeti · `/overview` | Y, A | B, E `pages` |
| Sensörler, motorlar, yakalama deposu | Sensörler | Veri kaynakları · `/sensors` | Y yönetir, A okur | B `sources-now`, `sensors-view`, S `sensor-operations` |
| Modeller, gölge, çıkarımlar | Makine Öğrenmesi | Yapay zekâ · `/ml` | Y, A | B `ai-now`, `ml-view`, E `screens`, S `ml` |
| Araştırma sonuçları | Model laboratuvarı | Model denemeleri · `/model-lab` | Y, A | B, E `pages` |
| Kayıtlı sunum ve dosya inceleme | Siber laboratuvar | Kayıtlı gösterim · `/demo` | Y, A | B `demo-studio`, E `pages` |
| Kullanıcılar | Kullanıcılar | Kullanıcılar · `/admin/users` | Y | B `users-view`, S `auth` |
| Denetim kaydı | Denetim kayıtları | İşlem kayıtları · `/admin/audit` | Y | E `pages`, S `auth` |
| Tablet | Tablet ile takip | Tablet bağlantısı · `/admin/tablet` (rc.9'da Tailscale'e geçti, tablet işlem de yapar) | Y | B `tablet-view`, E `signin-tablet` |
| Tanıtım | Tanıtım ve hazırlık | Tanıtım ve hazırlık · `/welcome` | Y, A | B, S `welcome` |
| Hesap, rol, dil, çıkış, sensör durumu, sunucu durumu | Yan menü | Menünün "Hesap" bölümü | Y, A | B `site-header`, E `screens`, `signin` |
| Uygulamayı kapatma | "Windows adayını kapat"; rc.6'da hiçbir sayfada görünmüyordu | Diğer → AğNöbet'i kapat; önce sorar | Y, yalnız bilgisayarda | B `quit-dialog`, E `screens` |

## Bilerek değişenler

- Yan menü ve sayfa içi kısayol şeridi kaldırıldı; aynı bağlantılar menüde ve sekmelerdedir.
- Windows sürümünde girişten sonra `/live` açılır; önceden `/command-center` açılırdı. Tablet de `/live` ile açılır, eski tablet uygulamasının `/overview` isteği yeni açılışa yönlendirilir.
- Süslü giriş ağı (`entry-network`) kaldırıldı; yerine izleme ekranındaki halkanın durağan hâli geldi.
- Ekrandaki hareket üst çubuktan durdurulabilir. İzlemeyi durdurmaz.

## Her ekranın cevapladığı soru

Bunlar tasarım denetimidir; kullanıcı testi veya kabulü değildir.

| Ekran | Soru | Cevap nerede? |
|---|---|---|
| Giriş | Buraya nasıl girerim, şifremi kim verir? | Form ve altındaki yönetici notu |
| İzleme | İzleme açık mı? | Halkanın içindeki büyük yazı |
| İzleme | Hangi trafik inceleniyor? | Yazının altındaki cümle: bu bilgisayarın trafiği ya da deneme |
| İzleme | Bir sorun var mı, ne yapmalıyım? | Uyarı satırı ve "Olayı aç" düğmesi |
| Trafik ayrıntıları | Şu an ne kadar trafik var, sayılar güvenilir mi? | Grafik ve "Ölçüm güvenilir mi?" |
| Cihazlar | Ağımda ne görüldü, toplamı biliyor muyum? | İlk satır ve hemen altındaki toplam cümlesi |
| Tehditler | Bu neden önemli, şimdi ne yapabilirim? | Açık uyarının neden, olası zararsız açıklama ve sonraki adım bölümleri |
| Olaylar | Hangi inceleme beni bekliyor? | Durum süzgeçli liste |
| Yapay zekâ | Yapay zekâ bugün canlıda çalışıyor mu? | İlk cümle ve nedeni |
| Veri kaynakları | Veri nereden geliyor, hangisi kapalı? | Sayfanın başındaki kaynak satırları |
| Tablet bağlantısı | Tableti nasıl eklerim, ne bilgisayarda kalır? | Kod adımları ve dört kısa bilgi (rc.9) |
