# Çevrimdışı Tespit Doğrulaması · RC4

23 Aralık 2026 · **Bağımsız veriyle kanıtlanmış tespit sonucu yok.** Araç çalışıyor; precision, recall ve F1 alanları `null`.

| Soru | Durum |
|---|---|
| Doğrulama aracı ve testleri | **PASS** |
| Bağımsız, izinli veri | **Yok** (`INDEPENDENT_DATA=BLOCKED`) |
| Bağımsız tespit doğrulaması | **NOT_RUN** |
| V1 kararları f2760d1 ile | **Aynı** (`PASS`) |

## 1. Komut

Ağ kullanmaz; yalnız JSON tablo okur.

```powershell
.venv-agnobet\Scripts\python.exe -m research.validation.offline_events research\validation\fixtures\offline_events\manifest.json <yeni boş klasör>
```

Çıktı: `result.json` ve kısa `summary.md`. Örnek girdiler uydurmadır ve `TEST / OFFLINE` etiketi taşır. Kod: `research/validation/offline_events.py`. Mevcut `lab.py` koşu başına tek sonuç sayar; bu araç olay ile alarmı zaman üzerinde eşler, onu değiştirmez.

### Kurallar

| Konu | Kural |
|---|---|
| Eşleme | Dedektör olayın sınıfını kapsıyorsa ve alarm penceresi ± tolerans olaya değiyorsa. Uçlar dahil |
| Çoklu eşleme | Bir alarm en çok bir olaya, bir olay en çok bir alarma. Olabildiğince çok çift; giriş sırası sonucu değiştirmez |
| Yinelenen bildirim | Ayrı sayılır; ne isabet ne yanlış alarm |
| Yanlış alarm | Onaylı normal zamanda veya başka sınıftan onaylı olay üzerinde |
| Etiketsiz zaman | **Normal sayılmaz**; ayrı sayılır |
| Görünürlük kaybı, tek yön, kapasite | Paydadan çıkmaz; kaçan olayın yanında nedeni yazar |
| Sıfır payda | `null` ve gerekçe |
| TN, PR-AUC, ROC-AUC | `null`: olayın negatif birimi ve kuralın skoru yok |

### Oran ne zaman hesaplanır?

Hepsi birlikte sağlanırsa: değerlendirme amacı ve izni, kayıtlı lisans, daha önce görülmemiş girdi, girdiye bakılarak seçilmemiş kural, bağımsız olay günlüğü, bilinen grup, onaylı plan ve planla aynı kod özeti. Ayrıca mevcut `METRIC_GATE`: sınıf başına 30 onaylı olay, 30 onaylı normal dönem, 2 bağımsız grup.

Plan [DRAFT](../../research/validation/fixtures/offline_events_plan.json). Eksik olan iki kural kullanıcı kararı bekliyor: geçme şartı ve grup belirsizliği yöntemi. `final-1` ve `final-2` ayrıdır, değişmedi.

### Girdi kabulü

Şema, SHA-256, kopya dosya, iki gruba dağılmış aynı yakalama, geliştirme ile değerlendirmede ortak grup, aynı ortamda çakışan zaman, çelişen etiket ve bozuk tablo denetlenir. Ayrılmış IoT-23 21-1, 42-1 ve 7-1 yalnız adından tanınır ve **açılmadan** reddedilir.

## 2. Geliştirme kayıtlarında gözlem

Yedi IoT-23 kaydı. Bunlar AI-01B, AI-02A ve AI-02B'de kullanıldı, yayılım kuralı bunlara bakılarak seçildi, etiketler aynı trafikten türetildi. Bu yüzden yalnız sayı verilir. İki yürütme aynı özeti verdi: `4eeadf6c…85eced0a`, her biri yaklaşık 5 sn.

| Kayıt | Sinyal | Alarm | Etiketli epizot | Kendi alarmı olan | Tam görünürlük |
|---|---:|---:|---:|---:|---:|
| hide_and_seek | 286 | 44 | 9 | 2 | %100 |
| muhstik | 1.435 | 93 | 4.087 | 6 | %98,6 |
| hakai | 256 | 2 | 1.645 | 2 | %81,5 |
| torii | 0 | 0 | 6 | 0 | %99,8 |
| mirai | 27 | 18 | 1.002 | 9 | %56,5 |
| hue_bridge (normal) | 3 | 2 | – | – | %48,0 |
| echo_dot (normal) | 0 | 0 | – | – | %49,0 |

Okuma:

- Epizot, ardışık 10 sn'lik etiketli pencerelerdir. Muhstik ve hakai'de C2 etiketi her kısa bağlantıda yeniden başlar; 5.714 epizot, 300 sn birleştirme nedeniyle başka epizota yazılmış birkaç alarmın içinde kalıyor. **Olay birimi sonuçtan önce tanımlanmazsa aynı veri çok farklı oranlar verir.**
- 101 kimlik doğrulama alarmı tarama veya C2 etiketli zamana düşüyor. Etiket o anda giriş denemesi olmadığını kanıtlamaz; bu yüzden "yanlış alarm" oranı değildir.
- Torii'de hiç sinyal yok. Mirai'deki üç DDoS epizodunda da yok.
- hue_bridge'deki iki alarm hem etiketli hem etiketsiz zamana yayılıyor; yanlış alarm sayılmadı.

## 3. Karar eşliği (f2760d1 ile)

`python -m research.detection.release_parity run f2760d1 <yeni klasör> --recordings`

| Girdi | Sinyal | Alarm | Fark |
|---|---:|---:|---|
| 23 kurgulanmış laboratuvar girdisi, 3 baskı girdisi, 7 kayıt | 2.064 | 174 | Yok |
| Elle yazılmış 55 sinyal: kota (15 reddedildi), birleştirme, bekleme, yanlış alarm işareti, yinelenen kanıt | 55 | 33 | Yok |

Her sinyal ve alarm **bütün alanlarıyla** karşılaştırıldı: sınıf, önem, güven, zaman, kanıt özeti, tekilleştirme anahtarı, tekrar sayısı, sıra ve kota. Yalnız rastlantısal alanlar dışarıda: `id`, `createdAt`, `updatedAt`, `history`, `latency`, `timing`. Alarmlar sıralarıyla eşlendi; kaynak maskesi iki tarafta aynı anahtarla üretildi. Adresleri maskelenmiş özet: `docs/evidence/master-04-05/release-parity.json`.

RC4'teki değişiklik karar değil **sunum** değişikliğidir (bölüm 4). Eşlik aynı davranışı gösterir, tespit başarısını değil.

## 4. DETECT-03B yanıt ölçümü

| Durum | Sonuç |
|---|---|
| Tek yön, eksik payda, tekrar, kısmi kayıt, kapasite | Zaten `null` ve gerekçe; mevcut testler geçti |
| Geç yanıt | Pencere kapandıktan sonra gelen yanıt sayılmaz ve sonraki pencereye geçmez. **Yeni test** |
| Pencere sınırı | Son 1 sn'deki deneme paydaya girmez, tam sınırdaki girer. **Yeni test** |
| Sunum hatası 1 | Ölçümden önceki "Tek kaynaklı DoS" kaydında ekran hiçbir şey söylemiyordu. Artık "ölçülmemiş" yazıyor. **Düzeltildi** |
| Sunum hatası 2 | Veri kalitesi ham kodla görünüyordu (`degraded (capacity_exceeded)`). Artık "Eksik: Kapasite doldu". **Düzeltildi** |
| Not | "Yanıt görülmemesi hizmetin yanıt vermediğini kanıtlamaz" cümlesi eklendi |

Ağ yanıtı (`replied`), el sıkışma (`completed`) ve hedeften veri (`peerData`) ayrı alanlardır. Hiçbiri uygulama cevabı değildir.

## 5. B14

**UNRESOLVED.** Paketler saklanmadı, izinli profil kaldırıldı, yeni doğrudan kanıt yok. 3.940 paket DNS sorgusu sayısı değildir; uygulama ve neden bilinmiyor.

Bir politika değişikliğini değerlendirebilmek için gerekenler:

1. Yoğun ama normal hizmet trafiği: yerel DNS/TCP, vekil sunucu, yedekleme; uygulama adı uçta kaydedilmiş.
2. Aynı ortamda hizmetin gerçekten etkilendiği olaylar; hizmet günlüğüyle.
3. Yanıt oranının iki grupta dağılımı; eşik bakılmadan önce ön kayıt.
4. En az iki bağımsız ortam ve yukarıdaki örneklem.

## 6. DETECT-02B

`final-2` başta ve sonda doğrulandı: `dec47a54…f60df4a9`, `seal_problems()` boş. Hiçbir koşu yapılmadı.

| Karar | Anlamı (kabul kartı) | Durum |
|---|---|---|
| O1 | 6 oturumda sabit 180 koşu, mühürlü sırayla; saldırı senaryoları dahil | İzin yok |
| O2 | Faz 2 kayıtlarının yazılması, en çok 256 MiB | İzin yok |
| O4 | RAM için uygulamaları kullanıcının kapatması | İzin yok |
| O7 | Koşu boyunca başka yerden giriş yapılmaması, sekmenin görünür kalması | İzin yok |

**Hazır değil.** Eksikler:

- P19: mühürlü sırayı yürüten yol yok.
- Birleşen alarmlarda gecikme ölçülemiyor: benzetimde 84 saldırı koşusunun 28–38'i ölçülebilir.
- Ölçülen motor final-2'den sonra değişti (DETECT-03A, DETECT-03B alanı). Mühür kuralları korur, motoru değil. RC4 kararları f2760d1 ile aynı, ama paket özeti koşudan önce ilan edilmeli ve kullanıcı kabul etmeli.
- Normal kabul koşuları bu çalışmanın örneklemi değildir.

## 7. Veri adayları (karar kullanıcının; hiçbir dosya indirilmedi)

Resmî sayfalar 23 Aralık 2026'da okundu.

| | AIT Log Data Set V2.0 | DARPA OpTC | HIKARI-2021 | UGR'16 |
|---|---|---|---|---|
| Yayıncı | [AIT, Zenodo](https://zenodo.org/records/5789064) | [DARPA / Five Directions](https://github.com/FiveDirections/OpTC-data), [IEEE DataPort](https://ieee-dataport.org/open-access/operationally-transparent-cyber-optc) | [Keio Üniversitesi, Zenodo](https://zenodo.org/records/5111946) | [Granada Üniversitesi](https://nesg.ugr.es/nesg-ugr16/) |
| Lisans | CC BY-NC-SA 4.0 (**ticari kullanım yok**) | Çelişkili: GitHub "public domain", IEEE CC BY 4.0 | CC BY 4.0 | Belirtilmemiş |
| Erişim | Açık | Google Drive; IEEE için hesap | Açık | Bağlantı var, koşul belirtilmemiş |
| Biçim | Ana makine günlükleri; paket yakalama olduğu yazıyor, yeri belirtilmemiş | Zeek ve uç olayları; pcap belirtilmemiş | pcap ve akış | Yalnız NetFlow |
| Boyut | 130,6 GB; en küçük ortam 7,1 GB | IEEE arşivi 287,6 GB | 12,2 GB | 236 GB ([katalog](https://fkie-cad.github.io/COMIDDS/content/datasets/ugr16)) |
| Ortam | **8 ayrı kurulum** | 1 | 1 | 1 (gerçek ISS) |
| Etiketin kaynağı | Saldırgan makinenin adım zamanları (`attacks.log`) ayrı kayıt; satır etiketleri kuralla | Kırmızı ekip belgesi; elle eşleme gerekir | Üretecin adresleri; arka plan etiketi belirsiz | Sentetik kısım imza ile, gerçek kısım **dedektörlerle** |
| Normal trafik | Benzetim | Benzetim | Gerçek (anonim) ve üretilmiş | Gerçek |
| Uygun sınıf | Tarama, DNS sızdırma | C2, yanal hareket (yalnız akışla) | Kimlik doğrulama (HTTPS), yoklama | DoS, tarama (akış düzeyi) |
| Uygun değil | DoS, DDoS; yoğun hizmet trafiği | Paket düzeyi kurallar | DoS; bağımsız normal | Paket kuralları, SYN/ACK ölçümü |
| Mevcut kümeyle çakışma | Bilinen yok | Bilinen yok | Bilinen yok | Botnet kısmı Neris; CTU-13 ile ortak kaynak olabilir, denetlenmeli |

**Önerim:** önce AIT V2.0. Tek adayda hem birden çok ayrı ortam hem saldırgan tarafında tutulmuş zaman kaydı var. İlk adım yalnız belge doğrulaması olmalı: pcap var mı, hangi noktadan alınmış, lisans kullanım amacına uyuyor mu.

En küçük anlamlı ihtiyaç: iki ortam (örneğin en küçük ikisi, 7,1 + 10,0 GB paketli; diskte ~26 GB boş yer var, 14 + 17 GB açılmış hâl **sığmaz**, akış hâlinde okuma gerekir). Cevaplayacağı soru: "V1 port taraması ve DNS kuralı, geliştirmede hiç görülmemiş iki ortamda saldırganın kendi günlüğündeki adımları buluyor mu, etiketli normal saatte kaç alarm veriyor?" Sekiz ortamda ortam başına bir zincir olduğundan 30 onaylı olay şartı büyük olasılıkla karşılanmaz; bu, indirmeden önce belgeden sayılmalı.

Hiçbir aday B14 sorusunu (yoğun normal DNS/TCP) cevaplamıyor. Onun için kullanıcının kendi izinli ağında, uygulama adı kaydedilen kısa bir gözlem gerekir.
