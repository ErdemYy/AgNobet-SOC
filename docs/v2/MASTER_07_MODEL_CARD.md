# MASTER-07 · Model kartı: olağan düzeyden sapma

24 Aralık 2026 · Deney `m07-deviation-1` · [Plan](MASTER_07_EXPERIMENT_PLAN.md) · [Sonuçlar](../evidence/master-07/deviation-results.json) · [Backend raporu](MASTER_07_BACKEND_REPORT.md)

## Soru

Bu bilgisayarın 10 saniyelik trafiği, kendi geçmişteki olağan düzeyinden ne kadar uzak?

Puan bir uzaklıktır. Saldırı olasılığı, yüzde veya tehdit kararı **değildir**. Yavaş tarama sınıflandırmasından ayrı bir görevdir.

## Karar

| Yöntem | Karar | Neden |
|---|---|---|
| Medyan ve mutlak sapma (`robust`) | **USABLE_REFERENCE**, yalnız araştırma | Önceden yazılan yük sınırının içinde |
| Isolation Forest (`isolation`) | **REJECTED_LOAD** | Olağan trafikte fazla pencere işaretledi |
| Gölgeye alma | **BLOCKED** | Başka bilgisayarlarda eğitildi, bağımsız doğrulama yok, kullanıcı onayı yok |

`PINNED_MODELS` boş. Üründe eğitilmiş bir model çalışmıyor.

## Kimlik

| Alan | Değer |
|---|---|
| Görev / puan türü | `own_behaviour_deviation` / `deviation_score` |
| Sürüm, tohum | `m07-deviation-1`, 20261224 (kararlılık için iki ek tohum) |
| Kütüphane | scikit-learn 1.9.1, Python 3.12.16; ürün scikit-learn kullanmaz |
| Özellik şeması | `agnobet-live-window-v2`, `a16424f7…82f3b96` |
| Girdi sözleşmesi | `agnobet-deviation-input-v1`, `10a6f0ed…e7ed8f0d5` |
| Plan özeti | `cdcedfa6…bbb35740`; eğitim yalnız commit'lenmiş planla başlar |
| Biçim | Düz JSON sayı tablosu; `pickle` ve `joblib` yok |
| Boyut | `robust` 1,4–1,5 KB, `isolation` 247–334 KB |
| Eğitim süresi | Cihaz başına `robust` < 0,03 sn, `isolation` 0,15–3,6 sn; hepsi 22,2 sn |
| Puan yönü | Yüksek = daha alışılmadık |
| Eşik | Her modelin kendi kalibrasyon bölümünden; elle seçilmedi |
| Dosya özetleri | Sonuç dosyasında, 22 model |

## Eğitim verisi

CICIDS2017'nin çarşamba ve cuma paketleri. 11 ofis bilgisayarı, her biri **ayrı** model. Bir ağın veya cihazın normali diğerine karıştırılmadı.

| Bölüm | Kaynak | Cihaz başına pencere |
|---|---|---:|
| Eğitim | Çarşamba, ilk kısım | 982–1.974 |
| Kalibrasyon | Çarşamba, son kısım | 402–789 |
| Son test | Cuma | 1.428–2.700 |

- Bölümler arasında en uzun özellik geçmişi kadar (600 sn) boşluk var. Rastgele bölme yok.
- Bu kayıtlar projede daha önce görüldü. Sonuç **geliştirme** sonucudur; bağımsız doğrulama değildir.
- Etiketler yalnız yayıncının saat çizelgesi. Bu yüzden precision, recall, F1 ve PR-AUC `null`.

### Yerel veri kataloğu

| Aile | Tür | Kapsam | Etiket | Bu görevde |
|---|---|---|---|---|
| CICIDS2017 çarşamba, cuma | Paket, 22,3 GB | Ofis cihazları, iki iş günü | Çizelge, akış etiketi | **Kullanıldı** |
| CSE-CIC-IDS2018 bölümleri | Paket, 3,7 GB | Birkaç sunucu, saatler | Yalnız çizelge | Hayır, tek ağ |
| IoT-23 geliştirme senaryoları | Paket, 0,9 GB | Tek tek IoT cihazları | Yayıncı akış etiketi | Yalnız V1 eşliği |
| AIT netflow v2, iki ortam | Akış özeti | Benzetim şirketi, günler | Yayıncı | Hayır, paket özellikleri çıkmıyor |
| Kendi Wi-Fi kaydı, 30 dk | Sayaç özeti | Bir oturum | Yok | Hayır, pencere hesaplanamıyor |

Açılmayanlar: `final-2`, IoT-23 21-1, 42-1, 7-1 ve AIT kör ortamları. Yenilemek için: `python -m research.ai.deviation_data catalog`.

## Girdi

16 özellik, sabit sırada. Eğitim ve ürün aynı `ai_deviation.row` işlevini kullanır.

| Ölçek | Özellikler |
|---|---|
| `log1p` | Paket/sn, IP bayt/sn, etkin akış, TCP denemesi, uzak uç, uzak port, 10 dakikada denenen hedef |
| Olduğu gibi | En yoğun saniyenin payı, gelen paket ve bayt payı, UDP payı, yeni akış payı, TCP reset payı, uzak uç entropisi, yanıtlanan deneme payı (1 dk), son 1 dakikanın 10 dakikaya oranı |

- Pencere 10 saniyedir ve kapandıktan sonra puanlanır. Gelecekten bilgi girmez.
- IP, MAC, ağ adı, alan adı, dosya adı, etiket ve cihaz kimliği girdi değildir (`test_no_identity_label_or_clock_is_an_input`).

| Değer yoksa | Anlamı | Sonuç |
|---|---|---|
| Beklenen sessizlik (ör. hiç TCP yok) | Normal davranış | Modele eksik değer olarak girer |
| Yetersiz geçmiş | Henüz 10 dakika dolmadı | `abstained: history_too_short` |
| Bozuk gözlem: kayıp, saat gerilemesi, dolu tablo, kısmi pencere | Pencereye güvenilmez | `abstained` ve nedeni |
| NaN, sonsuz, negatif sayaç, eksik ad | Hatalı girdi | Reddedilir, onarılmaz |

## Ölçümler (cuma, eğitimde görülmeyen gün)

| Ölçü | `robust` | `isolation` | Önceden yazılan sınır |
|---|---:|---:|---|
| İşaretlenen pencere payı, medyan | %0,77 | %2,51 | ≤ %2 |
| En kötü cihaz | %3,25 | %15,72 | ≤ %5 |
| Saat başına olay, medyan | 1,37 | 3,54 | ≤ 2 |
| Kendi cihazını diğerlerinden ayırma (AUC) | 0,51–0,91 | 0,49–0,98 | Orman cihazların ≥ 2/3'ünde ve medyanda ≥ 0,02 daha iyi |
| Tohumlar arası sıra uyumu, en kötü | – | 0,92 | ≥ 0,90 |

- Orman, ayırmada 11 cihazın 9'unda basit yöntemden iyi; medyan kazanç 0,068. Üç yük sınırını da aştığı için yine de elendi. Sınırlar sonuçtan sonra değiştirilmedi.
- Çoğu cihazda AUC 0,5'e yakın: bu özelliklerle ofis bilgisayarları birbirine benziyor.
- Yayıncının bot saatinde işaretlenen pay yükselmedi. Bu model bir saldırı dedektörü olarak **sunulamaz**.
- Ürünün JSON tablosu ile scikit-learn puanı arasındaki en büyük fark 1,67 × 10⁻¹⁶. İzin verilen sınır 10⁻⁹ idi.

## Neden bugün ürün puan göstermiyor?

`GET /api/v1/ml/shadow` artık `diagnosis` alanıyla ilk durduran katmanı söyler. Katmanlar sıralıdır:

| Katman | Durduran örnek | Kod |
|---|---|---|
| `setting` | Gölge kapalı (varsayılan) | `switch_off` |
| `authorization` | Oturum bitti veya hak sona erdi | `sign_in_ended`, `right_ended` |
| `session` | Yakalama yok veya oturum kapsam dışı | `no_capture_session` ve dışlama nedeni |
| `process` | Ayrı süreç açılmadı veya düştü | `process_starting` ve hata nedeni |
| `model` | **Bugünkü durum**: onaylı model yok | `no_approved_candidate` |
| `schema` | Şema, girdi sırası veya görev uyuşmuyor | ör. `model_task_mismatch` |
| `windows` | Geçmiş dolmadı | `no_complete_window`, `history_too_short` |
| `data` | Gözlem bozuk | ör. `sensor_loss` |
| `score` | Hesap hatası | değerlendiricinin kodu |

Gölgeyi açsanız bile ürün `model` katmanında durur. Bu bilinçli bir kapıdır, hata değildir.

## Komutlar

Depo kökünde, PowerShell'de. Bu üçünü bu bilgisayarda çalıştırdım:

```powershell
# Tek komut: pencere, gerçek puan ve değişmeyen V1 kararı (yaklaşık 45 sn)
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_check

# Aynısı, yapay trafikle baştan sona: hazırla, eğit, kaydet, yeni süreçte yükle, oynat (yaklaşık 30 sn)
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_check synthetic

# Yerel veri kataloğu
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_data catalog
```

Eğitimi yinelemek (`C:\Datasets` gerekir):

```powershell
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_data prepare   # 108 sn sürdü
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation train          # 22 sn sürdü
```

Ara dosyalar `%LOCALAPPDATA%\AgNobet\ai-research\master-07` içinde, yaklaşık 20 MB. Git'e girmez.

### Kendi kaydınızdan pencere hazırlamak

`research.ai.deviation_own` yakalama başlatmaz; zaten var olan bir pcap dosyasını okur. **Gerçek bir kayıtla çalıştırmadım**, yalnız yapay kayıtla test ettim.

```powershell
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_own prepare <kayıt.pcap> --address <kendi IP adresiniz> --own-computer --own-network
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_own list
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_own train <kimlik>
.\.venv-agnobet\Scripts\python.exe -m research.ai.deviation_own purge <kimlik>
```

- İki beyan (`--own-computer`, `--own-network`) olmadan çalışmaz.
- Yalnız pencere sayıları, eksiklik nedenleri ve kalite kalır. IP, port, ad, dosya adı ve tarih kalmaz.
- Özetler 14 gün sonra ilk komutta silinir. Ctrl+C yarım dosya bırakmaz.
- Her kayıt ayrı ağ sayılır, birleştirilmez. Az veri varsa `INSUFFICIENT_DATA` döner.
- Eğitilen model araştırma klasöründe kalır; ürün onu okumaz.

## Sınırlar

- Modeller 2017'deki 11 ofis bilgisayarını tanır, sizin bilgisayarınızı değil.
- İki gün; hafta sonu, tatil, güncelleme günü gibi değişimler yok.
- Olağan trafikte işaret, yanlış alarm oranı değildir: etiket yok.
- Cuma kayıtlarında pencere kapsamı cihaza göre %50–97.
