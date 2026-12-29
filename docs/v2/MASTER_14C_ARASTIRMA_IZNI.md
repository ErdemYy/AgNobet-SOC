# MASTER-14C · Süreli araştırma izni

27 Aralık 2026. **Altyapı hazır, izin kapalı.** Bugün açılamaz: bu bilgisayar için hazırlanmış model yok. Kabul edilmiş model listesi (`PINNED_MODELS`) boş kaldı.

## Ne yapar?

Kabul edilmemiş **tek** bir modelin canlı puanını, 11 koşulun hepsi kanıtlanınca ve yönetici açarsa, sınırlı süreyle gösterir. Koşullar ve sınırları: [araştırma koşulları](MASTER_14C_AKADEMIK_GOLGE.md).

| İstek | Nasıl |
|---|---|
| Açıkça etkinleştirme | Yapay zekâ > Canlı analiz > **Araştırma gösterimi**: süre, onay kutusu, düğme. Yalnız yönetici, yalnız bilgisayarda; işlem kaydına yazılır |
| Kendiliğinden kapanma | 30 dk, 1, 2 veya 4 saat; en geç 7 Ocak 2027 sonu veya modelin son günü. İki saatle denetlenir, bilgisayar saatini geri almak süreyi uzatmaz. Sunucu ve analiz süreci ayrı ayrı keser |
| Yalnız doğrulanan model | 11 koşul her açılışta **sayılardan** yeniden hesaplanır. Eksik, okunamayan ya da başka sürüme, koda, modele ait kanıt "tamam" sayılmaz |
| Canlı puan ve grafik | Mevcut canlı analiz ekranı; 5 saniyede bir yenilenir |
| Türkçe açıklama | Puanı yükselten en çok üç ölçüm, ölçülen ve olağan değeriyle |
| Araştırma olduğu belli | Bant hep görünür: "Araştırma modu · Alarm değildir · kalan süre" |
| Alarmlar değişmez | Gölge yolu uyarı koduna erişemez; izin açık, model hatalı ve süreç çökmüşken sekiz kuralın sonuçları birebir aynı |
| Tek düğmeyle durdurma | Banttaki **Durdur**; izleme sürer |
| Model hatası | Süreç veya model bırakılır, izleme sürer, nedeni ekranda yazar |
| Yeniden açılışta kapalı | İzin yalnız bellektedir, dosyaya yazılmaz. Yönetici oturumu bitince de kapanır |

Açmak izlemeyi başlatmaz; izlemeyi kullanıcı başlatır.

## İki izin türü

- **Ölçüm:** yalnız 7. koşul (gerçek izlemede en az bir saat) kaldığında açılabilir. Model çalışır; puanı gösterilmez ve saklanmaz. Süre, kuyruk ve yakalama kaybı, gecikme, bellek ve işlemci yazılır. En çok 2 saat; bir saat dolunca kendisi kapanır.
- **Gösterim:** 11 koşulun hepsi tamamsa.

Bir izleme oturumu en çok 30 dakika sürer; ölçüm için üç oturum gerekir. Yakalama kaybını yakalama programı ancak kendisi bitince söyler, bu yüzden elle durdurulan oturum süreye sayılmaz. Ölçüm sınırı aşarsa yinelenebilir; her deneme sayılır (`attempt`) ve puanlar kapalı kalır.

## Hazırlık aracı

`python -m research.ai.research_permit …`

| Komut | İş |
|---|---|
| `state` | Yalnız bakar |
| `tests <paketin app klasörü> [<tarayıcı sonucu>]` | Paketteki kod bu kaynakla aynıysa altı koşulun testlerini koşar ve sayar. 1, 8, 9 ve 10. koşul ayrıca paketteki tarayıcı sonucunu ister |
| `make` | Üçüncü günün tek sınaması geçildiyse modeli ve sayıları `%LOCALAPPDATA%\AgNobet\research-live` içine koyar. Geçilmediyse veya kayıt sürüyorsa reddeder |
| `remove` | Yalnız kendi dosyalarını siler |

Kopya, asıl modelle aynı anda (8 Ocak 2027 20.19) geçersizleşir; uygulama veya araç ilk baktığında silinir. Klasör Git'e ve pakete girmez.

## Yollar

`GET /api/v1/ml/shadow` yanıtına `research` alanı eklendi (`agnobet-research-permit-v1`). `POST …/ml/shadow/research/start` ve `…/stop`: yönetici, CSRF, işlem kaydı. İstek yalnız amaç, süre, ekranda görülen model işareti ve onay taşır; dosya adı veya yol kabul edilmez.

Kod: `ai_research.py`, `ai_shadow*.py`, `capture.py`, `server.py` (`deploy/professional-live`); `research/ai/research_permit.py`; `research-permit` dosyaları (`apps/web`).

## Doğrulama

Çevrimdışı ve uydurma verilerle, kayıt sürerken düşük öncelikle:

- İzin ve gölge yolu testleri 173, hazırlık aracı 10, yapay zekâ ekranı 70: hepsi geçti.
- Herkese açık deneme modeliyle beş kayıtta 1.079 puanın hepsi, izin yolundan geçince sonradan hesaplananla aynı; kuyruk kaybı 0. Bu, kişisel modelin 5. koşulu değildir.

Kayıttan sonra, 27 Aralık akşamı, uygulama paketinin içinde ve gerçek tarayıcıda: izin klavyeyle açıldı, dokunarak durduruldu; süre dolunca, çıkış yapınca ve model çökünce kapandı veya durdu, izleme sürdü. Sekiz kuralın 14 uyarısı izin yokken, açıkken, model reddedilince ve süreç çökünce aynı kaldı. Deneme (`states.py … research`) uydurma kanıt ve elle yazılmış bir tablo kullanır; gerçek bir model hakkında bir şey söylemez.

**Doğrulanmadı:** gerçek yakalama ve yakalama programının kayıp cümlesinin bu yoldan okunması. İkisi de 7. koşulun ölçümüdür.

## Sınırlar

- `research-live` içindeki kayıt kullanıcının kendi dosyasıdır; onu bilerek değiştiren kişiye karşı koruma sağlamaz.
- Kod değişirse testler ve ölçüm o sürüm için yeniden yapılır.
