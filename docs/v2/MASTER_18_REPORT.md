# MASTER-18 · Bellek, performans ve kararlılık

29 Aralık 2026 · 2.0.0-rc.16 · dal `integration/master-16-17`, yerel. Push, birleştirme ve yayın yok.

## Neden kapandı?

AğNöbet kendi süreçlerini ortak bir bellek sınırına bağlar: 1.152 MB. **Açtığı tarayıcı da bu sınırın içinde kalıyordu.** Tarayıcı büyüyünce sınır doldu. Bilgisayarda bellek olsa bile o andan sonra sınırın içindeki hiçbir süreç yeni bellek alamadı: Python 1 MB'lık okumada `MemoryError`, Node.js `Worklist::Segment::Create` hatası verdi ve uygulama kapandı.

| Kanıt | Sonuç |
| --- | --- |
| rc.15'in kendi koduyla açılan boş bir Edge | Sınırın içindeydi. Kullanım 12 MB'tan 473 MB'a çıktı, 18 süreç |
| Aynı türden küçük bir sınır (300 MB) üçüncü bir süreçle dolduruldu | Python aynı satırda `MemoryError` verdi; Node.js aynı iletiyle ve aynı kodla (2147483651) kapandı |
| rc.15'in kendi süreçleri | Ölçümde en çok 194 MB. Sınırı tek başlarına dolduramazlar |
| Windows kayıtları | O saatte varsayılan tarayıcı da bellek hatasıyla (`0xe0000008`) çöktü. Bilgisayar genelinde bellek bitti kaydı yok |

**Kanıtlanamayan:** Çökme anında tarayıcının kaç MB kullandığı kayıtlı değil. Zincirin her halkası denendi, o anın kendisi ölçülmedi. Suricata'nın dosya denetimi neden değildi; yalnız bellek alamayan ilk işlemdi.

## Kusurlar ve düzeltmeler

| Kusur | Düzeltme |
| --- | --- |
| Tarayıcı bellek sınırının içindeydi, AğNöbet kapanınca o da kapanıyordu | Sınırın dışında açılır. Windows buna izin vermezse açılmaz, adres pencerede yazar |
| Web sunucusu ile Python aynı bellek payını yiyebiliyordu | Web sunucusunun ayrıca kendi sınırı var: 640 MB |
| Web sunucusu kapanınca bütün uygulama kapanıyordu | On dakikada en çok iki kez yeniden başlatılır; oturum korunur |
| Suricata denetimi bellek alamazsa istek çöküyordu | Motor "Doğrulanamadı" görünür ve kullanılmaz; uygulama sürer |
| Aynı anda gelen sorular dosyayı ayrı ayrı okuyabiliyordu, her okuma 1 MB istiyordu | Tek okuma paylaşılır, 128 KB'lık tek tampon kullanılır. Dosya değişirse ya da 10 dakika geçerse yeniden okunur |
| Bellek alamayan bir istek yanıtsız kalıyordu | "Kaynak yetersiz" yanıtı döner, diğer istekler sürer |
| Boş bellek tek ölçümde 2 GB'ın altına inince uygulama kapanıyordu | Üç aşamalı kaynak durumu (aşağıda) |
| Gizli sekmede üç sayfa ve tablet ekranı sormayı sürdürüyordu | Gizliyken sormazlar |
| Aynı profili ikinci kez açmak hata veriyordu | Açık olan pencereyi gösterir |

Motor her gerçek çalışmasından önce yine baştan sona doğrulanır; bu denetim değişmedi.

## Kaynak durumu

| Durum | Ne zaman | Ne olur |
| --- | --- | --- |
| Normal | — | — |
| Tasarruf | Boş bellek 2,5 GB'ın, ayrılabilir bellek 3 GB'ın altında ya da kendi sınırının %65'i dolu | Ekranlar üç kat seyrek yenilenir, süsleme durur. Uyarı sorgusu yavaşlamaz |
| Kritik | Boş bellek 2 GB'ın, ayrılabilir bellek 1,5 GB'ın altında; kendi sınırının %85'i dolu; işlemci 6 saniye %95'in üstünde ya da bir işlem bellek alamadı | Deneysel modeller kapanır, yeni ağır analiz başlamaz. İzleme ve sekiz kural sürer |
| Güvenli kapanma | Ayrılabilir bellek iki ölçümde 1 GB'ın altında, boş bellek 10 saniye 1 GB'ın altında ya da disk 512 MB'ın altında | Kayıtlar korunarak kapanır, nedeni yazar |

Kötüleşme art arda iki ölçüm (4 saniye), iyileşme 30 saniye ve 256 MB pay ister; durum gidip gelmez.

**Değişen sınır:** 2 GB'ın altında uygulama eskiden hemen kapanıyordu, artık önce modelleri kapatıyor. Dayanağı ölçüm: uygulamanın kendisi 200 MB'ın altında kalıyor, kapanması bilgisayara az şey kazandırıyordu. Açılış koşulu değişmedi: yaklaşık 2,9 GB boş bellek.

## Önce ve sonra

İki paket aynı betikle (`scripts/lab_session/memory_profile.py`) arka arkaya ölçüldü. Docker Desktop ve diğer programlar açıktı; boş bellek 3,6–4,7 GB idi. Bellek, sürecin kendine ayırdığı miktardır.

| Ölçüm | rc.15 | rc.16 |
| --- | --- | --- |
| **Ortak sınırın içine giren tarayıcı** (boş Edge) | **473 MB, 18 süreç** | **0 MB, 0 süreç** |
| Açılış süresi | 3,3 ve 3,4 sn | 2,1 ve 3,3 sn |
| Açılışta en yüksek toplam | 124 ve 130 MB | 119 ve 117 MB |
| Boşta 30 sn sonunda toplam | 111 ve 112 MB | 112 ve 125 MB |
| Python, boşta | 25 MB | 25 MB |
| Node.js, boşta | 86 ve 87 MB | 87 ve 100 MB |
| Sayfalar gezilirken en yüksek toplam | 164 ve 194 MB | 180 ve 165 MB |
| Node.js yığını, kullanılan / sınır | 40 / 544 MB | 40 / 544 MB |
| Boşta işlemci, 30 sn | 0,1 sn | 0,1 sn |
| Süreç sayısı, boşta | 2 | 2 |
| İlk Suricata denetimi (en uzun yanıt) | 1.124 ve 1.227 ms | 601 ve 656 ms; ayrı denemelerde 1.066 ve 1.111 ms |
| `/health/ready`, doğrudan, ortanca | 6–7 ms | 6–7 ms |
| Sayfa açılışı (14 açılış) | 101–401 ms | 57–378 ms |
| Web sunucusu düşünce | uygulama kapanır | 2,3–2,7 sn'de geri gelir |

**Okuması:** Uygulamanın kendi belleği iki sürümde aynıdır; küçük farklar ölçüm dalgalanmasıdır, kazanç sayılmaz. Asıl değişiklik ortak sınırın artık yalnız uygulamaya kalmasıdır. Bellek sızıntısı bulunmadı: Python 25 MB'ta, tanıtıcı ve iş parçacığı sayıları sabit kaldı. Ölçüm kısaydı (iki buçuk dakika); saatler süren bir çalışma denenmedi.

Yapay zekâ modelleri kapalıyken yüklenmez: açılışta yalnız iki süreç vardır. Bir kayıt analiz edilirken üçüncü bir süreç açılır (en çok 26 MB görüldü), bitince kapanır.

## Değişmeyenler

Sekiz kuralın dosyası ve kararları, üç model ve 7 Ocak 2027 sonunda biten izinleri, eşikler, saklama süreleri, tasarım ve animasyonlar, Node.js bellek ayarı (448 MB), tablet yetkileri.

## Denemeler

| Deneme | Sonuç |
| --- | --- |
| Sunucu testleri | 1.607 geçti, 24 atlandı. Model eğiten bir dosya (`test_cicids2017_generalization.py`) bilerek çalıştırılmadı |
| Web testleri, tür ve biçim denetimi | 1.344 geçti; hata yok |
| Tarayıcı sınamaları (Windows, Edge) | 63/63 |
| Sekiz kural, 34 kayıt | Kararların tamamı rc.15 ile aynı: 2.119 sinyal, 207 uyarı |
| Paket: açma, güvenli deneme, yeniden açma, kapatma | Geçti; kapanınca portlar boşaldı |
| Paket: üç modelin kayıt analizi | Üçü de tamamlandı, süreçleri kapandı |
| Paket: rc.16'nın yazdığı profil rc.15'te | Açıldı, cihaz hafızası dosyası değişmedi |

Düşük bellek ve doğrulanamayan sensör, sahte ölçümlerle denendi; bilgisayarın belleği doldurulmadı.

## Denenmeyenler

- Yönetici olarak açılış ve sizin varsayılan tarayıcınız (deneme Edge ile, yönetici yetkisi olmadan yapıldı).
- Gerçek ağda izleme, fiziksel tablet ve saatler süren kullanım.

## Paket

`AgNobet-kits/MASTER-18/Agnobet-2.0.0-rc.16-Windows.zip` · kaynak `4d9197a`
SHA-256 `4233394f765c01c7e817f55fc1d5afbf152afeaf7a456187b7b508017a4ed34c`

Açılış: `AGNOBETI_AC.cmd`. rc.15 paketi ve eski profiller değişmedi. Tablet uygulaması yeniden üretilmedi; rc.15 sürümü geçerlidir.
