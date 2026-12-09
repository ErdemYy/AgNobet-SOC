# DDoS Shadow Mode | Antigravity teknik notu

7 Aralık 2026

## Baseline hazır geçişi

Windows RC içindeki `DdosShadowDetector`, mevcut birim testinin pencere verisiyle bellek içinde çalıştırıldı. 12. ısınma penceresinden hemen sonra özet `status: NO_ATTACK_OBSERVED`, hedef için `ready: true`, `evaluatedWindows: 0` ve `maxScore: null` döndürdü. 12. pencerenin gözlemi `INSUFFICIENT_BASELINE` çekimserlik nedenini korudu.

İlk skor oluşana kadar hazır ve bekleyen durumu açıkça ifade eden bir özet durumu ya da ayrı bir değerlendirme durumu alanı eklenebilir. Frontend mevcut durum kodunu koruyor ve sıfır değerlendirme varsa ilk skorun beklendiğini açıklıyor.

## Isınma penceresi gereksinimi

`ddosShadow` sayımları ve hedef bazında hazırlığı döndürüyor. Hedef başına gereken pencere sayısı API yanıtında ayrı bir alan olarak gelmiyor. Frontend, [devir sözleşmesindeki](FRONTEND_CODEX_HANDOFF.md) 12 pencereyi kullanıyor. Bu değer model veya profil bazında değişebilecekse `minWarmupWindows` gibi bir özet alanı frontend ile backend arasında ikinci bir sabit gereksinimini kaldırır.

## Kanıt referansları

Paketli DoS ve DDoS uçları gerçek `windowSha256` ile `inputSha256` değerlerini döndürdü. Canlı kaynakta API, dosya girdisi verilmediğinde pencere SHA-256 değerini taşıyabilir. Frontend her SHA-256 değerini ilgili alan geldiğinde ayrı ayrı gösteriyor.

## Windows kataloğuna uzun araştırma replay’i

CICIDS2017 Cuma DDoS, uzun gösterim için mevcut kabul kanıtına sahip aday. Yerel `professional-soc-live/multinet-acceptance-20261207/ddos-shadow-offline-replay-acceptance.json` içindeki `2017_DDoS` sonucu 12 ısınma penceresi, 69 değerlendirme, 64 eşik üstü aday, en yüksek skor 5,7293 ve sıfır alarm/incident içeriyor. Örnek olayda baseline hazır ve pencere SHA-256 mevcut. Aynı örnekte `inputSha256` değeri `eval-2017_DDoS` tanımlayıcısı olarak kaydedilmiş. Paket girdisinin özeti için gerçek SHA-256 gerekiyor.

Yerel `cicids2017-distrinet-20261207/target-window-observations.json` kaydında Cuma referans bağlamı 22, DDoS bağlamı 69 pencere. Bu özet, önceki koşuda kullanılan 12 benign ısınma penceresinin kimliklerini tek başına doğrulamıyor. Paket girdisini hazırlarken önceki koşuda kullanılan referans pencerelerini ve değerlendirme pencerelerini kaynak kayıtlarla eşleyip manifestte sabitleyin. [PCAP doğrulaması](V1_CICIDS2017_WINDOWS_VALIDATION_TR.md) · [DistriNet pencere kanıtı](V1_CICIDS2017_DISTRINET_RECOVERY_TR.md) · [Önceki replay kabulü](V1_DDOS_SHADOW_SOC_RELEASE_CANDIDATE_TR.md)

Önerilen arayüz, mevcut `GET /api/v1/windows/replay` kataloğuna izinli bir `ddos_friday_extended` vaka girdisi eklemek ve aynı anahtarı mevcut `POST /api/v1/windows/replay` ucunda çalıştırmak. Katalog, kısa vakaları koruyarak yeni vakanın TR/EN adını, kayıt kaynağını, beş saniyelik pencere süresini ve beklenen kapsamını vermeli. Frontend yeni seçeneği katalogda doğrulanmış girdi geldiğinde etkinleştirebilir. Mevcut listede yalnızca `portscan`, `dos` ve `ddos` anahtarları bulunuyor.

| Sözleşme bölümü | Gereksinim |
| --- | --- |
| Replay kimliği ve kaynak | `case`, `id`, `time`, `elapsedMs`, `source: offline_replay`, giriş için `input.sha256` ve mevcut giriş sayaçları. Önceden doğrulanmış başlık kesiti ya da tam pencere özelliklerini taşıyan imzalı/özetli sabit artefakt. Artefakt ve kaynak PCAP özeti ayrıysa ikisinin kapsamı açıkça tanımlanmalı. |
| Shadow özeti | Mevcut `ddosShadow` alanları, `threshold: 3.1596`, `modelValidationStatus: research_shadow_only`, `source: offline_replay`, model sürümü, `minWarmupWindows`, hedef bazında `baselines`, tüm pencere sayaçları, `maxScore` ve sıfır alarm/incident. |
| Gerçek geçişler | Sıralı ve sınırlı `transitions` dizisi ya da eşdeğer sayfalanan pencere olayları. Her kayıt sıra, pencere zamanı, maskeli hedef, `baselineReadiness.count/ready`, çekimserlik nedeni veya skor, eşik, aday bilgisi ve gerçek kanıt referansı içermeli. İlk eksik pencereler, hedefin hazır olduğu pencere, ilk skor ve varsa ilk eşik üstü aday son olay halkasından bağımsız erişilebilir olmalı. |
| Olay kanıtı | Mevcut `recentObservations` sözleşmesi, `evidenceRef.id/windowSha256/inputSha256`, `dataQuality` ve maskeli uçlar. Başlık veya pencere verisi yalnız yerel kayıt olarak okunmalı. |

Kabul testi ilk 12 geçerli ısınma penceresinde `score: null` ve `INSUFFICIENT_BASELINE` beklemeli. 12. pencere hedefi hazır duruma getirebilir ve o pencerenin skoru boş kalır. Bir sonraki geçerli değerlendirmede gerçek skor ile kanıt özeti bire bir eşleşmeli. Aynı sabit girdiye karşı önceki 69 değerlendirme, 64 aday ve 5,7293 tepe skoru yeniden üretilebiliyorsa karşılaştırma testi bunları sabitlemeli. Kesit veya özellik artefaktı farkıyla sonuç değişirse yeni bağımsız kabul kanıtı kaydedilmeli. Bilinmeyen vaka, bozuk özet, tekrar pencere, kaynak karışması ve alarm/incident ayrımı test edilmeli. Mevcut üç kısa vaka ve kullanıcı yetkileri regresyon kapsamına alınmalı.

## Windows Yörünge veri bağlantısı

Paketli `GET /api/v1/visualization/observations` yanıtında sıfır gözlem ve `geography: unavailable` doğrulandı. Frontend, mevcut soyut topolojide `observations` içindeki kaynak/hedef ve protokol bilgileriyle ilişki kurabiliyor. Windows profili için ilişki istenirse, bu uca yetkili ve saklanmış gerçek gözlemler, kaynak kökeni, zaman, sensör/çalışma kimliği, kararlı uç kimliği veya yetkiye uygun adres gösterimi ve kanıt özeti sağlanmalı. `signals`, `incidents` ve `matches` bağlantıları yalnız gerçek gözlem kimlikleriyle kurulmalı. Filtreler, sayfalama, boş yanıt, yetki kapsamı ve gerçek kayıtla topoloji eşleşmesi test edilmeli. Kürenin DEMO görünümü ve coğrafyanın kullanılamaz durumu bu veri bağlantısıyla korunabilir. [Frontend sözleşmesi](../../apps/web/src/lib/orbital.ts)
