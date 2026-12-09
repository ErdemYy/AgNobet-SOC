# AğNöbet CICIDS2017 saldırı genellemesi

7 Aralık 2026. Çevrimdışı paket sıralaması PortScan eşleşmesini %0,171’den **%70,506**’ya çıkardı. Cuma kaydında ayrılmış tarama kampanyalarında eğitilen PortScan modeli 71 tekil test akışının 55’ini yakaladı. Günler arası saldırı genellemesi, multiclass ve canlı kullanım için yeterli kanıt elde edilmedi. [Önceki Windows doğrulama raporu](V1_CICIDS2017_WINDOWS_VALIDATION_TR.md)

## Etiket doğrulaması

İndirilmiş üç girdi MD5 ile yeniden doğrulandı. Bütün TCP/UDP eşleşmelerinde protokol, iki uç adresi ve portu, yayıncının CSV’deki akış yönü, zaman aralığı, akış süresi ve iki yönün paket sayıları denetlendi. `Flow ID` iki sıralamadan biriyle tutarlı olmalı. Akışın gözlem yönü CSV’nin kaynak ve hedef alanlarından gelir. Örneğin 705 Bot satırında `Flow ID` alanının sırası bu alanlara göre terstir. İsimdeki sıra, paket yönü için güvenilir bir gösterge sağlamaz.

Yayıncı metin zamanları dakika hassasiyetinde. Çalışma saatlerine göre 12 saat biçimi açıldı ve önceki çalışmada saptanan üç saatlik fark uygulandı. Aynı zaman aralığında aynı etikete sahip birden çok satır bulunursa ancak tek bir satır yön, kesin süre ve iki paket sayısıyla uyumluysa eşleşme kabul ediliyor. Çatışan etiket, aynı ölçüleri sağlayan ikinci satır, eksik kimlik veya negatif ölçüm varsa akış dışarıda kalıyor. Paket zamanı tek başına etiket üretmiyor. [Yayıncı veri açıklaması](https://www.unb.ca/cic/datasets/ids-2017.html) · [CICFlowMeter zaman kaydı](https://github.com/ahlashkari/CICFlowMeter/issues/173)

## Kayıt sırası tanısı

İki PCAPNG kaydındaki 23.786.752 paketin tamamı tekrar işlendi. Kayıt sırasına sadık koşu önceki eşleşme dosyalarını SHA-256 düzeyinde yeniden üretti. Tanı sayaçları olası nedenleri sınıf bazında gösteriyor. Bir yayıncı satırı birden fazla sayaca girebilir.

| Saldırı | Beklenen yönde ve başlangıç dakikasında paket görülen satır | Kayıt sırasındaki başlıca engeller |
| --- | ---: | --- |
| DDoS | 128.027 / 128.027 | 128.027 satır zaman gerilemesiyle kapanan penceredeydi. 21.458 yayıncı akışı en az 60 saniye sürdü. |
| Bot | 1.966 / 1.966 | 1.135 satırda aday akışın süresi veya yön başına paket sayısı farklıydı. 229 satır zaman gerilemesi ve 61 satır kapasite sınırı olan pencerelerdeydi. |
| PortScan | 158.924 / 158.930 | 158.549 satır zaman gerilemesiyle kapanan penceredeydi. Altı satırın protokol alanı `0` idi. |
| DoS slowloris | 5.796 / 5.796 | 3.024 satırda yayıncı süresi en az 60 saniye. 2.554 satır zaman gerilemesi ve 2.409 satır kapasite sınırı olan pencerelerdeydi. |
| DoS Slowhttptest | 5.499 / 5.499 | 4.003 satırda yayıncı süresi en az 60 saniye. 3.337 satır kapasite sınırı ve 2.066 satır zaman gerilemesi olan pencerelerdeydi. |
| DoS Hulk | 231.073 / 231.073 | 230.726 satır zaman gerilemesiyle kapanan penceredeydi. 140.667 satırda yayıncı süresi en az 60 saniye. |
| DoS GoldenEye | 10.293 / 10.293 | 6.797 satır kapasite sınırı ve 3.496 satır zaman gerilemesi olan pencerelerdeydi. |
| Heartbleed | 11 / 11 | 10 satırda yayıncı süresi en az 60 saniye. 11 satırla örtüşen çıkarıcı akışında vektör üretilemedi. |

Zaman ve 5-tuple kanıtı, saldırı kayıtlarının tamamının kayıp olduğu açıklamasını dışlıyor. Bot için gözlenen süre ve paket sayısı farkı akış sınırı uyuşmazlığına işaret ediyor. Eski CICFlowMeter ilk TCP FIN’inde akışı bitirebiliyor veya 120 saniyede bölebiliyor. AğNöbet tam kapanış gözlemi ve kendi zaman sınırlarını kullanıyor. Ölçüm, her farklı akışın hangi CICFlowMeter mekanizmasıyla bölündüğünü tek başına saptamıyor. [Çarşamba sınıf tanısı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/day-5.json) · [Cuma sınıf tanısı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/day-7.json) · [Akış sınırları incelemesi](https://intrusion-detection.distrinet-research.be/WTMC2021/extended_doc.html)

## Zaman sıralaması sonrası eşleşme

Çevrimdışı okuyucu bir saniyelik tamponla paketleri kayıtlı mikro saniye zamanlarına göre kararlı sıralıyor. Eşit zamanlı paketlerin kayıt sırası korunuyor. Paket, zaman veya başlık içeriği üretilmiyor. Gerçekte görülen en büyük gerileme Çarşamba **18 µs**, Cuma **14 µs**. İşlemdeki en büyük tampon 14.900 paket. Canlı çıkarıcı ve 60 saniye, 256 akış, 100.000 paket limitleri aynı kaldı.

Payda ilgili sınıfın orijinal CSV satır sayısı. Sayılar bölümleme ve özellik tekilleştirmesi öncesindeki kesin eşleşmeleri gösteriyor.

| Gün ve sınıf | CSV satırı | Kayıt sırası | Zaman sırası |
| --- | ---: | ---: | ---: |
| Çarşamba benign | 440.031 | 14.797 (%3,363) | 16.942 (%3,850) |
| DoS slowloris | 5.796 | 31 (%0,535) | 52 (%0,897) |
| DoS Slowhttptest | 5.499 | 0 | 0 |
| DoS Hulk | 231.073 | 0 | 0 |
| DoS GoldenEye | 10.293 | 0 | 0 |
| Heartbleed | 11 | 0 | 0 |
| Cuma benign | 414.322 | 11.714 (%2,827) | 13.434 (%3,242) |
| Bot | 1.966 | 0 | 0 |
| PortScan | 158.930 | 272 (%0,171) | 112.055 (%70,506) |
| DDoS | 128.027 | 0 | 0 |

Sıralama sonrasında 128.027 DDoS ve 10.293 GoldenEye satırının tamamı kapasite sınırına ulaşan pencerelerle ilişkilendi. Aynı durum 5.025 Slowhttptest ve 230.928 Hulk satırında görüldü. Bot'ta 1.193 satır süre veya paket sayısı uyuşmazlığı verdi. PortScan'de 46.448 satır eksik transport anahtarı veya fragment nedeniyle kapanan pencerelere düştü. Bu sonuçlar etiket eşleşmesini geliştirmenin yanında canlı yakalama kapsamının ayrı ölçülmesi gerektiğini gösteriyor. [Zaman sıralı Çarşamba tanısı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/timestamp-ordered/day-5.json) · [Zaman sıralı Cuma tanısı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/timestamp-ordered/day-7.json)

## Önceki bağımsız denemenin yorumu

Orijinal CSV sınıflarının Çarşamba ve Cuma arasındaki saldırı kesişimi boş. Çarşamba DoS alt türleri ve Heartbleed içeriyor. Cuma Bot, DDoS ve PortScan içeriyor. Önceki ikili deney bu yüzden **görülmemiş saldırı türlerine açık-domain aktarım** ölçtü. Aynı sınıfların yeni örneklerinde performans ve multiclass doğruluk bu deneyden çıkarılamaz.

| Eğitim → test | Sınıf | Precision | Recall | F1 | Support |
| --- | --- | ---: | ---: | ---: | ---: |
| Çarşamba → Cuma | Benign | 0,9764 | 0,9999 | 0,9880 | 9.498 |
| Çarşamba → Cuma | PortScan | 0 | 0 | 0 | 230 |
| Cuma → Çarşamba | Benign | 0,9976 | 1,0000 | 0,9988 | 12.559 |
| Cuma → Çarşamba | DoS slowloris | 0 | 0 | 0 | 30 |

Matrislerde satırlar gerçek, sütunlar tahmin. Sıra `[benign, saldırı]`. Birincil matris `[[9497, 1], [230, 0]]`, macro F1 **0,4940** ve FPR **%0,01053**. Ters yönün matrisi `[[12559, 0], [30, 0]]`, macro F1 **0,4994** ve FPR **%0**. Ters koşuda pozitif tahmin çıkmadığından precision için rapordaki sıfır konvansiyonu kullanıldı. Diğer saldırı türleri o testlerin eşleşmiş alt kümesinde bulunmadığı için metrikleri ölçülemedi. [Önceki makine okunur değerlendirme](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-20261207/training/evaluation.json)

## Yeni değerlendirme protokolü

Birincil plan Çarşamba saldırı kampanyalarını kronolojik olarak eğitim, validation ve calibration için ayırıyor ve Cuma’yı açık-domain testinde tutuyor. Geliştirme bölümlerinde sınıf desteği eksikse ikinci plan eğitim için Çarşamba’yı, validation için Cuma Bot dönemini, calibration için PortScan dönemini ve test için DDoS dönemini ayırıyor. İkinci planın test bağımsızlığı kampanya ve zaman düzeyinde. Model seçimine bir test sonucu girmiyor.

Zaman sınırlarının iki yanında 60 saniyelik boşluk uygulandı. Aynı yayıncı satırının yeniden kullanımı, daha erken bölümlerde geçen yönlerden bağımsız 5-tuple’lar ve aynı float32 özellik vektörleri elendi. Önceki Cuma testinde puanlanmış satırlar ve vektörler yeni testin dışında tutuldu. Ağ adresi, ham port, zaman ve yayıncı kimliği model girdisine girmiyor. Hulk, belgelenmiş simülasyon kusuru nedeniyle eşleşme tablosunda tutuldu ve eğitim protokolünün dışında bırakıldı. [Yayıncı etiketlerinin bağımsız incelemesi](https://intrusion-detection.distrinet-research.be/WTMC2021/extended_doc.html)

LightGBM karşılaştırmasında ağırlıksız, karekök dengeli ve tam dengeli sınıf ağırlıkları tanımlandı. Eşik seçimi validation’da %1 FPR tavanı içinde pozitif duyarlılık arar. Platt kalibrasyonu yalnız ayrılmış calibration bölümünde yapılır. Bu protokolün test aşaması tek seçilen çalışma noktasını kullanır.

| Açık-domain planı | Eğitim saldırı desteği | Validation | Calibration | Test |
| --- | ---: | ---: | ---: | ---: |
| Çarşamba geliştirme, Cuma test | 51 DoS slowloris | 0 | 0 | 1.247 PortScan |
| Cuma Bot validation, PortScan calibration, DDoS test | 51 DoS slowloris | 0 Bot | 1.477 PortScan | 0 DDoS |

İki plan da geliştirme aşamasında durdu. Açık-domain adayları eğitilmedi ve bu planların test bölümleri puanlanmadı. Çarşamba ve Cuma’nın saldırı sınıfları örtüşmediği için multiclass adayına geçilmedi. [Açık-domain bölüm denetimi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/open-domain-preflight.json)

## PortScan araştırma modeli

Cuma kaydının erken tarama çalışmaları, sonraki tarama çalışmaları ve güvenlik duvarı koşulları, 14.08, 14.45 ve 15.05 yayıncı saati sınırlarıyla ayrıldı. Test 15.40 sınırından ve DDoS döneminden önce kapatıldı. Her sınırda 60 saniye boşluk uygulandı. Daha önce puanlanan 1.519 satır veya eşdeğer vektör bu deneyin testinden çıkarıldı. Ayrıca önceki bölümlerle kesişen 102 yön bağımsız 5-tuple ve 17.150 float32 vektör elendi. Dört bölümde kalan veri aşağıdadır.

| Bölüm | Benign | PortScan |
| --- | ---: | ---: |
| Eğitim | 7.075 | 171 |
| Validation | 619 | 58 |
| Calibration | 410 | 1.176 |
| Test | 365 | 71 |

Üç ağırlık seçeneği de validation’da 58 PortScan akışının 48’ini yakaladı. Her birinde precision **1,0000**, recall **0,8276**, F1 **0,9057**, macro F1 **0,9488**, FPR **%0**. Sabit 0,50 ve taramada seçilen 0,01 eşikleri aynı validation kararlarını verdi. Eşitlikte ağırlıksız aday seçildi. Ayrı calibration bölümünde Platt dönüşümü, seçilen eşiği **0,31697** kalibre edilmiş puana çevirdi. Tek seçilen aday testte puanlandı.

| Sınıf | Precision | Recall | F1 | Support |
| --- | ---: | ---: | ---: | ---: |
| Benign | 0,9580 | 1,0000 | 0,9786 | 365 |
| PortScan | 1,0000 | 0,7746 | 0,8730 | 71 |

Makro F1 **0,9258**. Matris `[[365, 0], [16, 55]]`, satırlar gerçek ve sütunlar tahmin, sıra `[benign, PortScan]`. Gözlenen FPR **%0 (0/365)**. Bu test farklı tarama çalışmaları içeriyor ve aynı Cuma kaydını, laboratuvarı ve gözlem altyapısını paylaşıyor. PortScan dışındaki saldırı türlerinin yeni modeldeki başarımı ölçülmedi. [PortScan eğitim ve test kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/portscan-research.json) · [PortScan LightGBM araştırma modeli](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/portscan-research.model.txt)

## Canlı kullanım ve sonraki veri kapsamı

PortScan modeli araştırma artefaktı olarak kaydedildi. Canlı kullanıma alınmadı. Canlı kabul için ayrı bir yakalamada PortScan ve benign trafik desteği, gerçek Wi-Fi’deki vektör üretim oranı ve FPR gerekir. DDoS için ayrıca kapasite yüzünden kaybedilen gözlemler ölçülmeli. Tek bir akış vektörü, saldırının kaç kaynaktan geldiğini doğrulayamaz.

29 Python testi ve ortak özellik paritesi geçti. Kaydedilen 120 ağaçlı model yeniden yüklendi. SHA-256, 16 alanın sırası ve kalibrasyon eşiği doğrulandı. Sekiz korunan model dosyası ve üç önceki Windows ZIP’i beklenen SHA-256 değerlerini verdi. Ortak çıkarıcı, SOC ve önceki adaylar korundu. Yeni Windows ZIP’i üretilmedi. [Eşleştirici](../../deploy/professional-live/cicids2017.py) · [Deney kodu](../../deploy/professional-live/cicids2017_generalization.py) · [Özellik paritesi](C:/Users/Erdem/AppData/Local/AgNobet/professional-soc-live/cicids2017-generalization-20261207/feature-parity.json)

Yeni veri indirilmedi. Mevcut iki PCAP üzerindeki akış sınırı tanısını ilerletmek için bir sonraki sınırlı seçenek, KU Leuven’in yeniden etiketlenmiş **333.841.436 bayt** arşividir. Kapsam, Çarşamba ve Cuma etiket üyelerinin yerel PCAP’lerle değer ve yön denetimiyle sınırlı olur. Bu indirme için ayrı kullanıcı onayı gerekir. Bağımsız genelleme kabulü için ayrıca farklı yakalamalardan PCAP ve akış kimlikli etiketler gerekir. Bu ikinci kapsamın boyutu, seçilen yayımlanmış dosyalar belirlendikten sonra onaya sunulur. [Yeniden etiketlenmiş veri yayını](https://intrusion-detection.distrinet-research.be/WTMC2021/tools_datasets.html)
