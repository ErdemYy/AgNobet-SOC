# MASTER-07 · Gölge yolu, sensörler ve geri yükleme

24 Aralık 2026 · Sayılar `docs/evidence/master-final/` içindeki dosyalardan gelir. Hepsi çevrimdışıdır; kişisel ağ kullanılmadı.

## Durum

| Başlık | Sonuç | Kanıt |
|---|---|---|
| AI_SHADOW_OFFLINE | **PASS**: V1 sonuçları gölge açıkken ve kapalıyken aynı | `shadow-cost.json` |
| PHYSICAL_SHADOW | **BLOCKED**: onaylı model yok | [Model kararı](MODEL_DECISION_FINAL.md) |
| B13 deterministik | **PASS**: iki saatin sapması, geç paket, bayat sensör ve tam sınırlar testli | `test_live04a.py` |
| B13_PHYSICAL | **NOT_STARTED**: 24 saatlik gözlemi yalnız kullanıcı başlatabilir | [Kart](B13_PHYSICAL_OBSERVATION_CARD.md) |
| B14 | **UNRESOLVED**: aşağıda | |
| B18 | **PASS (kaynak)**: 30 saniyenin altı, tam sınırı ve üstü; geri alınan saat; yeniden başlatma; tek uyarı | `test_zeek_source_health.py` |
| REAL_ENGINE_OFFLINE | **PASS**: Suricata 8.0.8 ve Zeek 9.0.1, ağsız kapsayıcı | `engine-offline.json` |
| RESTORE_REHEARSAL | **PASS**: şifreli yedek ayrı sunucuda açıldı | `restore-rehearsal.json` |
| RESTORE_PYTEST | **BLOCKED**: test koruması kapsayıcı başlatmayı yasaklıyor, aşılmadı | `conftest.py` |

## Gölgenin V1'e maliyeti

Dört yerel kayıt, her biri 30.000 paket, kapalı ve açık beşer eşlenmiş tekrar. Gölgede yalnız ürünle gelen kural çalıştı, model yoktu.

| Kayıt | Tam hızda V1 yavaşlaması (medyan) |
|---|---:|
| quiet_1 | %10,9 |
| hide_and_seek | %16,4 |
| mirai | %7,7 |
| many_flows | %12,0 |

- Tek tek çiftlerde yavaşlama %6,5 ile %23,4 arasında. Bedel paket başına 3,1–8,3 µs işlemci zamanı.
- Saniyede 2.000 paketle p95 işleme süresi en çok 0,02 ms değişti; V1 hiç paket kaçırmadı.
- `mirai` kaydında gölge kuyruğu doldu ve 272–2.832 gözlem atlandı. V1 etkilenmedi; atlanan gözlem sayılıyor ve gösteriliyor.
- Gölge kapanışı 0,09–0,49 saniye sürdü. Gölge işçisinin en yüksek belleği 66,9 MiB.
- Bir tekrarda 70,9 ms'lik tek bir duraklama ölçüldü. O sırada bilgisayarda kısa testler de çalışıyordu; nedeni ayrılamadı.

Bu ölçüm bir kaydın tekrar oynatılmasıdır. Canlı yakalamanın kapasitesini göstermez. Yakalama sürücüsünün kaybı ölçülmedi.

## Gerçek motorlar, ağsız

- 36 paketlik kayıtta Suricata 13, Zeek 11 olay üretti. 19.259 paketlik sentetik kayıtta 711 ve 619 olay oluştu; ana sistemin dedektörleri bunlardan 16 sinyal çıkardı.
- Tekrarlanan satırlar yeni olay oluşturmadı. Sırası karışık satırlar aynı sonucu verdi. Bozuk üç satır nedeni yazılarak reddedildi.
- Bozuk kayıt dosyası motora verilmeden reddedildi. Eksik `conn.log`, sonuçta kayıp olarak adlandırıldı.
- Kapanıştan sonra gelen 103 kayıt "geç" sayıldı; sessizce atılmadı.

Depodaki altı `engines` pytest'i ise engelli kaldı: kök `conftest.py`, izin verilse bile Docker çağrısını yasaklıyor. Yukarıdaki sonuç, aynı motorları çalıştıran `scripts/engine_offline_check.py` betiğinden geliyor. Altı testin geçtiği anlamına gelmez.

## Geri yükleme provası

`scripts/v1_local_rehearsal.py` ayrı bir kaynakta yedek aldı, başka bir PostgreSQL sunucusuna geri yükledi ve karşılaştırdı.

- Denetim kaydı zinciri ve kanıt dosyası aynı çıktı.
- Bir baytı değiştirilmiş, kesilmiş ve yanlış anahtarla açılmaya çalışılan yedeklerin üçü de geri yüklemeden **önce** reddedildi.
- PostgreSQL ve Redis yeniden başlatıldıktan sonra açık oturum çalışmaya devam etti.
- Prova kendi kapsayıcılarını, birimlerini ve ağını sildi. Docker sayıları başlangıçtaki gibi: 25 kapsayıcı, 54 birim, 24 ağ.

## B14 neden açık

Fiziksel gözlemde bu bilgisayardan yerel bir uca giden yoğun TCP 53 trafiği, tek kaynak yoğunluk alarmı üretti. İçeriğe bakılmadığı için trafiğin ne olduğu bilinmiyor. Kural yalnız paket ve SYN sayısına bakıyor; yanıtlanan kısa bağlantıları yanıtsız SYN'lerden ayıramıyor ([inceleme](DNS_ALARM_INVESTIGATION.md)).

Bu aşamada yeni kanıt oluşmadı. Düzeltmenin yolu [DETECT-03B önerisinde](DETECT_03B_POLICY_PROPOSAL.md) duruyor; eşiği seçmek için bağımsız etiketli kayıt gerekiyor ve elimizde yok. Eşiği eldeki kayda göre değiştirip aynı kayıtta başarı yazmak doğru olmazdı. Kural bu yüzden değişmedi: böyle bir alarm hâlâ oluşabilir ve kullanıcı onu incelemelidir.
