# Demo Studio Kullanım Talimatları

Demo Studio, AğNöbet içinde sunum için hazırlanmış bir çalışma alanıdır. Gerçek SOC verisini ve hash ile doğrulanmış kayıtları kullanır. Doğrulanmamış hiçbir senaryoyu "Hazır" göstermez.

**Açmak için:** sol menü → **Demo Studio**. Bölümler A–G harfleriyle sıralanır.

| Bölüm | Ne işe yarar | Sunumda |
|---|---|---|
| **A Senaryo Kütüphanesi** | 10 senaryonun her birini **Hazır**, **Kısıtlı** veya **Engelli** olarak, gerekçesiyle gösterir. | Senaryoların durumunu ve nedenini gösterin. |
| **B PCAP Analiz Merkezi** | Kit kayıtlarını hash, boyut ve lisans bilgisiyle listeler. Bir PCAP seçip gerçek motorlarla analiz edebilir. | Listeyi gösterin. Gerçek analiz isteğe bağlıdır (aşağıya bakın). |
| **C Normal Trafik Karşılaştırması** | Saldırı kaydını, temel kaydı ve UDP benign pencereleri yan yana koyar. | Normal kayıtta davranış sinyali 0. |
| **D İzole Canlı Laboratuvar** | Canlı lab koşullarını (BitLocker, izolasyon, anahtarlar, motorlar, izin) listeler. Koşulların hepsi sağlanmadan başlatma kapalıdır. | Yalnız koşul listesini gösterin; başlatmayın. |
| **E SOC Olay İncelemesi** | Kayıt → motor → sinyal → olay zincirini ve önceden kaydedilmiş analizi gösterir. | Kayıtlı Suricata/Zeek kanıtını anlatın. |
| **F Sunum Akışı** | Adım adım tam ekran sunum. `→` sonraki adım, `←` önceki adım, `Esc` çıkış. | İsterseniz bu akışla ilerleyin. |
| **G Demo Sağlık Kontrolü** | Motorlar, bellek, kit kayıtları, kayıtlı sonuç bütünlüğü, SOC ve internet ("Gerekmiyor") durumunu gösterir. | Sunumdan önce hepsini kontrol edin. |

## Kayıtlı analiz ile gerçek analiz

- **Önceden kaydedilmiş analiz:**
  - Etiketi bu şekilde görünür.
  - Daha önce gerçek Suricata 8.0.8 ve Zeek 9.0.1 ile üretilmiş, hash ile sabitlenmiş sonuçtur.
  - Yeni bir analiz değildir. Sunumda bunu böyle söyleyin.
- **Gerçek analiz çalıştır:**
  - Motorları bu bilgisayarda gerçekten başlatır.
  - Suricata, WSL'deki Zeek, yeterli bellek ve Docker'ın kapalı olması gerekir.
  - Sonuç birkaç dakika sürebilir; sunumun zorunlu parçası değildir.
  - Motor hazır değilse uygulama bunu açıkça yazar ve kayıtlı analizi gösterir.

Farkların ayrıntısı için: `GERCEK-VE-KAYITLI-ANALIZ-TR.md`.

## PCAP seçme

**B PCAP Analiz Merkezi → PCAP/PCAPNG seç** ile USB'deki `pcap/` klasöründen bir kayıt seçilebilir.

Uygulama PCAP'i yalnız veri olarak işler:
- en çok 64 MiB kabul edilir;
- dosya yapısı bellekte doğrulanır;
- çalıştırılabilir dosyalar reddedilir.

> Bu kitte yalnız proje tarafından üretilmiş **iki sentetik kayıt** PCAP olarak bulunur. CIC-IDS2017 kesitleri lisans nedeniyle ne kitte ne de Windows paketinde vardır; ayrıntı `LISANS-VE-VERI-KAYNAKLARI-TR.md` dosyasında. B bölümünde bu kayıtlar hash ve kaynaklarıyla listelenir ve **"Dağıtıma dahil değil"** etiketi taşır. G bölümünde "Harici kayıtlar (isteğe bağlı)" satırı bunları ayrı gösterir; yoklukları sağlık sonucunu bozmaz.

## Yapılmaması gerekenler

- **İzole Canlı Laboratuvar'da başlatma** denemeyin; bu sunumda canlı yakalama yoktur.
- **Canlı Ağ İzleme'de "Bağdaştırıcıları yenile" ve "Yakalamayı Başlat"** düğmelerine basmayın.
- **Sunum profilini gerçek çalışma profiliyle** karıştırmayın. Analist işlemleri (atama, not, kapatma) kalıcıdır.
