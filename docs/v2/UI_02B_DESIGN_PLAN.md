# UI-02B · Tasarım ve Geliştirme Planı

22 Aralık 2026 · **UI-02B.1 uygulandı ([rapor](UI_02B1_REPORT.md)); AI kartı ve bölüm gezinmesi de bu adımda yapıldı. UI-02B.2 onay bekliyor.** Bulgu numaraları [görsel incelemeden](UI_02A_VISUAL_REVIEW.md).

Hedef: analist ilk bakışta üç soruya yanıt alsın: *İzleme çalışıyor mu? Bakmam gereken bir şey var mı? Veri güvenilir mi?* V2 renk, tipografi ve bileşenleri korunur.

## Adım 1 · Yanlış anlaşılan gösterimler

| İş | Çözüm | Bulgu |
|---|---|---|
| Trafik grafiği | İki sayfada aynı 120 saniyelik sabit eksen; ölçülmeyen bölüm boş kalır. Etiketler panel içinde | G1, G2 |
| Kaynak adları | Tek sözlük: "Fiziksel ağ", "İzole lab", "Çevrimdışı tekrar". Oturum olayları kaynağını yazar | G11, G15 |
| Alarm sekmesi | Yakalama sürerken o kaynağın sekmesi açılır; kullanıcının seçimi korunur | G12 |
| Yeşil nokta | Kalkar. Nokta yalnız gerçek bir durumu anlatır | G5 |
| Kapasite | Üstte "Ortak havuz: 30 / 120.000". Satırda dedektörün havuzdaki payı. Beacon'ın ayrı sınırı ayrı yazılır | G9 |

Beacon tablosunun doluluğu API'de yok. Göstermek için `live_ids.py` içine salt gözlem alanı gerekir; **ayrı onay** ister. Onay yoksa "Ölçülmüyor" kalır.

## Adım 2 · Topoloji

- **Ad:** Kısa ve ayırt edici etiket önde (`cd99399d`), tür altta. Tam ad seçince ve ipucunda. Kesme yerine satır kaydırma (G3).
- **Tür:** Bu bilgisayar, yerel ağ, internet, çoklu yayın ve loopback için ayrı simge ve çerçeve (G4). Marka, işletim sistemi veya "yazıcı / telefon" türü **gösterilmez**; sensör bunu ölçmüyor.
- **Yoğunluk:** Çizgi kalınlığı oturumdaki paket payına göre dört kademe; sayı seçince görünür. Renk yalnız alarm için (G6).
- **Çok cihaz:** En yoğun uçlar ve "+N uç". Gruplama yalnız adres sınıfına göre.

## Adım 3 · Boş ve kesik durumlar

- **İzleme kapalı:** Topoloji ve grafik tek kısa panele iner: son oturumun zamanı, kaynağı, süresi, paket sayısı ve başlatma düğmesi. Tehditler ve olaylar yukarı çıkar (G7). Son oturum yoksa bu yazılır.
- **Bağlantı kesik:** Tek üst bildirim, son başarılı okuma saati ve tek "Tekrar dene". Paneller yalnız "—" gösterir (G8). Değerlerin sıfır olmadığı bildirimde bir kez söylenir.

## Adım 4 · AI analizi kartı

Kart bugün kural tabanlı bir sinyal özeti. Öneri: adını **"Öncelikli inceleme"** yapmak; en önemli sinyalin gerekçesi, kanıtı ve sıradaki adımı. Sinyal yoksa kart küçülür. ML ve LLM durumu "AI Analisti" sayfasına taşınır (G10). Model etkinleştirilmez; model üretmediği metin model çıktısı gibi sunulmaz.

## Adım 5 · Masaüstü SOC düzeni

- Canlı trafik sayfasına sabit bölüm gezinmesi: Trafik · Dedektörler · Alarmlar · Laboratuvar (G16).
- 1920 ve üstünde ikinci sütunda tehditler ve olaylar; satır yüksekliği ve sayı hizası tek ölçüde.
- Tablolar kendi genişliğine sığar; sığmayan sütun ayrıntıya taşınır (G13).

## Adım 6 · Mobil

- İlk ekran: durum, aktif tehdit, açık olay. Diğer göstergeler "Tümünü göster" altında (G17).
- Topoloji telefonda sıralı liste olur. Dokunma hedefi en az 44 piksel.

## Adım 7 · Sürüm ve marka

Sürümün tek kaynağı `apps/web/package.json`; Windows paketi de onu okuyor ve uyuşmazlıkta derlemeyi reddediyor. Biçim yalnız `2.0.0-rc.1` gibi değerlere izin veriyor. Öneri: UI-02B adayında `2.0.0-rc.1`; ekranda "AğNöbet 2.0 · rc.1". Birinci dönem `v1.6.0` ve `main` değişmez. **Kullanıcı kararı.**

## Sıra ve kabul

| Paket | İçerik | Ölçüt |
|---|---|---|
| UI-02B.1 | Adım 1–3 | G1–G9, G11, G12 kapanır; değerler API ile eşleşir |
| UI-02B.2 | Adım 4–7 | Kalan bulgular; 1920, 1440, 820 ve 390'da taşma yok |

Her paket: TypeScript, ESLint, Vitest, E2E, kontrast, klavye erişimi, TR ve EN görüntüleri, ayrı Windows adayı. Beacon alanı onaylanmazsa motor dosyaları hiç değişmez.

## Kararlar

1. Plan ve sırası.
2. Sürümün `2.0.0-rc.1` olması.
3. AI kartının adı.
4. Beacon doluluğu için salt gözlem alanı.
