# AğNöbet v1.0 — Güvenlik laboratuvarı test kartları

**Plan** · 1 Aralık 2026 · Tüm LAB ve NC koşumları bu fazda **YÜRÜTÜLMEDİ**. Beklentiler incelenen kaynak sürümüne aittir. Mod B’nin sayısal sonuçları ölçümden sonra doldurulur. [Tespit matrisi](V1_DETECTION_CAPABILITY_MATRIX.md)

## Ortak önkoşullar ve ölçüm

Onaylı run manifesti, ürün HEAD’i, motor digest’leri, Suricata ruleset/hash, detector ve correlator config sürümleri, izole B veri alanı ve testçi kimliği kayda alınır. Hazır sentetik PCAP veya normalleştirilmiş test vektörü ayrı kaynak türü olarak işaretlenir. Vektör kullanılırsa PCAP, motor ve uçtan uca satırları **UYGULANAMAZ** olur. E2E kabul için onaylı hazır PCAP ve ilgili motor kanıtı gerekir. [Tasarım ve izinler](V1_PHASE_4L_SECURITY_LAB_DESIGN.md)

PCAP kullanıldığında 8 MiB B sınırı, yapısal geçerlilik, SHA-256, paket sayısı ve UTC zaman aralığı kaydedilir. Tek motorlu ön analiz için motor başına en çok 2 dakika planlanır. Sonraki mevcut CLI koşumu iki motoru birlikte açabilir. Ölçüm altyapı, zaman aşımı veya kaynak engeline takılırsa **BLOCKED**; önkoşulları geçip beklenen ürüne aykırı davranırsa **FAIL**; ilgili kanıtlar birlikte eşleşirse **PASS**. Beklenen boş sonuç için akışın tamamlanması, iki consumer grubunda lag/PEL ve iki DLQ durumu, DB kapsamı ve detector pencere kapanışı görülmelidir. Yapılan gözlem, tespit ve vaka sayısını farklı sütunlara yazın. [PCAP doğrulayıcı](../../apps/ingest/src/agnobet_ingest/pcap.py) · [Pipeline](../../apps/ingest/src/agnobet_ingest/pipeline.py) · [Detector pencere durumu](../../apps/detector/src/agnobet_detector/engine.py)

Her senaryo sonunda planlanan ortak rollback uygulanır. Run sahibi kaynaklar durdurulur, redakte edilen kanıtlar salt okunur arşive alınır ve geri dönüş için temiz ayrı B alanı kullanılır. Yetki/etiket uyuşmazlığında temizlik kesilir. Arşive parola, token, oturum veya sentetik olmayan payload alınmaz. Sonuç şablonu `test kimliği | kaynak türü | PCAP SHA/run | beklenen | gözlenen | durum | kanıt | temizlik`. Her kart için `controlled/<run-id>/<test-id>/` altında `input-manifest.json`, varsa `capture.pcap` ve `sha256.txt`, `engine-summary.json`, `observations.json`, `detections.json`, `incidents.json`, `orbital.json` ve `result.md` planlanır.

## LAB-01 — Port keşfi sinyalini offline doğrulama

| Alan | Plan |
| --- | --- |
| Önkoşul ve sınır | Hazır sentetik tarama örneği ve aynı scope’ta eşik altı karşılaştırma bulunur. Trafik örüntüsü dosyadan okunur. Canlı port keşfi yapılmaz. |
| Trafik türü, şiddet ve süre | Tek sentetik istemci ile tek sentetik hedefe ait akış kayıtları. `port_scan.vertical` pozitif örneği bir 60 sn olay penceresinde değerlendirilir. Örnek offline ve 8 MiB altında tutulur. |
| Paket kaydı | Hazır PCAP salt okunur. Hash, zaman ve paket sayısı manifestte. Paket yakalama gerekmiyor. |
| Suricata / Zeek | Suricata `flow` görülebilir, dönüş paketi yokluğu başarısızlık göstergesidir. Canary içeriği yoksa SID `9000001` beklenmez. Zeek `conn.log` hedef port ve `conn_state` sağlar. |
| AğNöbet | Telemetry’de run’a bağlı `FLOW` satırları ve kaynak/port gösterimi. Detection `port_scan.vertical` yalnız port çeşitliliği ve başarısızlık oranı birlikte geçerse. Tek pozitif sinyalli temiz örnekte vaka yok. Yörünge topoloji görünümünde akışlar yer alabilir. |
| Yanlış sonuç değerlendirmesi | Meşru envanter ile servis kesintisi benzer olabilir. RST görünürlüğü, kayıt kaybı ve pencereyi bölen olay zamanları negatif sonuca yol açabilir. |
| Kabul, kanıt ve geri dönüş | PASS için pozitif dalda kural ID, pencere, eşikler ve exact event ID; eşik altı dalda bu kuralın bulunmadığı doğrulanır. Aksi durumda FAIL. Kanıta `conn_state` ve Suricata dönüş paketi özeti eklenir, ortak rollback uygulanır. [Port scan kaynağı](../../apps/detector/src/agnobet_detector/detectors/port_scan.py) |

## LAB-02 — Zararsız HTTP canary

| Alan | Plan |
| --- | --- |
| Önkoşul ve sınır | Hazır canary PCAP veya ayrı onayla tek özel HTTP servisine iki sıradan sayfa isteği. Normal rota ile repoda tanımlı canary fixtürü karşılaştırılır. Test içeriği düz ve zararsızdır. |
| Trafik türü, şiddet ve süre | En fazla iki küçük HTTP işlemi, 30 sn gözlem bütçesi. Tam HTTP işlemi, kendi lab hedefi, kimlik bilgisi yok. |
| Paket kaydı | Hazır PCAP tercih edilir. Onaylı canlı temel trafik kullanılırsa yalnız test segmentinde pasif kayıt, ardından hash ve format kontrolü. |
| Suricata / Zeek | Suricata HTTP ve canary için SID `9000001`, rev `1`. Zeek ayrıştırabildiği işlemlerde `http.log` ve bağlantı kaydı. |
| AğNöbet | HTTP ve `IDS_ALERT` gözlemleri kaynak satırına bağlanır. Canary için davranışsal HTTP DetectionSignal ve yalnız buna dayalı vaka beklenmez. Yörünge gözleme dayalı uç/kenar gösterebilir. |
| Yanlış sonuç değerlendirmesi | Aynı canary’ye zararsız erişim beklenen eşleşmedir. Truncation, TLS, tamamlanmamış oturum veya yanlış ruleset alarmı engelleyebilir. |
| Kabul, kanıt ve geri dönüş | PASS için canary SID/kanıt ID görünür, normal URI bu SID’yi tetiklemez, canary ayrı bir davranışsal tespit olarak etiketlenmez. Aksi durumda FAIL. EVE ve Zeek satır referansları saklanır. Varsa kaydedici ve test uçları kapatılır, ortak rollback uygulanır. [Fixture kuralı](../../sensors/suricata/rules/agnobet-fixture.rules) |

## LAB-03 — DNS anomali kurallarını offline doğrulama

| Alan | Plan |
| --- | --- |
| Önkoşul ve sınır | Onaylanmış hazır yapay DNS örnekleri. Tunnel ve DGA için önceden sınıflandırılmış ayrı vektörler ve normal çözümleme karşılaştırması. Dış resolver, tünelle veri taşıma veya etkin anomali trafiği yok. |
| Trafik türü, şiddet ve süre | Yerel `.test` sorgu/cevap kayıtları. 300 sn tunnel ve 600 sn DGA olay pencereleri offline değerlendirilir. 8 MiB dosya sınırı. |
| Paket kaydı | Hazır PCAP varsa hash ve paket aralığı. Parser sonrası vektör kullanılırsa kaynak ve hash işaretlenir. |
| Suricata / Zeek | Suricata EVE `dns` ve mümkünse flow, ayrı DNS anomali SID’si beklenmez. Zeek `dns.log` query, qtype, rcode ve transaction bağı. |
| AğNöbet | DNS Telemetry gözlemleri. `dns_tunneling.encoded_queries` ve `dga.dga_like_burst` ayrı PASS satırlarında, yalnız kendi zorunlu koşullarını geçen vektörde. Tek sinyalli scope’ta vaka beklenmez. Yörünge istemci/çözücü bağlantısı gözlemden gelebilir. |
| Yanlış sonuç değerlendirmesi | Meşru yüksek çeşitlilikli isimler veya geçici NXDOMAIN dalgası benzer olabilir. Eksik query/response, farklı işlem eşlemesi veya parser görünürlüğü negatif sonuç doğurabilir. |
| Kabul, kanıt ve geri dönüş | PASS için beklenen alt kural ve koşul metrikleri doğru vektöre bağlanır. İki pozitif vektörün ayrı sonuçları ve normal kontrol saklanır. Kanıtı olmayan E2E satırı PASS sayılmaz. Ortak rollback uygulanır. [DNS](../../apps/detector/src/agnobet_detector/detectors/dns_tunneling.py) · [DGA](../../apps/detector/src/agnobet_detector/detectors/dga.py) |

## LAB-04 — Aynı sentetik aktörde çoklu sinyal

| Alan | Plan |
| --- | --- |
| Önkoşul ve sınır | Hazır onaylı offline örnekte `port_scan.vertical` ve `beaconing.periodic` kanıtı. Aynı güçlü, paylaşılmayan iç kaynak, aynı lab/capture domain ve temiz vaka durumu. Farklı domain karşılaştırması hazırlanır. Etkin trafik, gerçek SSH veya veri aktarımı yok. |
| Trafik türü, şiddet ve süre | Offline akış kayıtları. Scan önce gelir. Sinyaller arası olay zamanı boşluğu kuralın 7.200 sn sınırı içinde değerlendirilir. Duvar saati beklentisi bir analiz koşumu ve pencere tamamlanmasıdır. |
| Paket kaydı | Hazır tek PCAP veya mevcut test vektörleri. Pozitif çiftin kaynak hash’i ortak, negatif kontrolün domain’i farklıdır. |
| Suricata / Zeek | Suricata `flow`, Zeek `conn.log` ve zaman/port/durum alanları. Canary içermeyen örnekte yerel SID beklenmez. |
| AğNöbet | İki DetectionSignal ve bunların event ID’leri. Temiz, uygun eşleşmede `recon_to_suspicious_comm` ile yeni vaka. Var olan açık üyelik alternatif dal olarak raporlanır. Yörünge incident modunda yalnız tam kanıt zincirindeki gözlemler. |
| Yanlış sonuç değerlendirmesi | NAT/relay ortak kaynak görüntüsü verebilir. Farklı domain, zayıf kimlik veya ters zaman sırası partneri dışarıda bırakabilir. |
| Kabul, kanıt ve geri dönüş | PASS için pozitif örnekte kural ve iki sinyal üyeliği ile Orbital/API gözlem ID’leri eşleşir. Farklı domain çifti korele olmamalı. Kural/timeline/neden ve exact ID farkı arşivlenir, ortak rollback uygulanır. [Olay kuralları](../../apps/correlator/config/correlation.toml) · [Scope](../../apps/correlator/src/agnobet_correlator/store.py) · [Yörünge API](../../apps/api/src/agnobet_api/visualization.py) |

## Negatif kontroller

| Kontrol | Girdi ve beklenen sonuç | PASS ve kanıt |
| --- | --- | --- |
| NC-01 Normal HTTP | Canary öneki taşımayan bir sayfa isteği. Gözlem çıkabilir, bu SID beklenmez. | EVE SID filtresi, Zeek HTTP, ilgili run/ID. Başka bir alarmı türüyle kaydet. |
| NC-02 Normal DNS | Yerel DNS’de tek normal çözümleme. DNS kaydı beklenir, tek sorgu tunnel/DGA eşiğini karşılamaz. | Query/rcode ve kural-ID filtrelerinin sonucu. |
| NC-03 Tek TCP | Test servisinde tek TCP oturumu. Akış kaydı koşullu, tek başına scan/SSH burst/beacon eşiğini karşılamaz. | Flow sayımını engine/kayıt ve tekil oturum ayrımıyla ver. Varsa beklenmedik sinyali açıklamasıyla sakla. |
| NC-04 PCAP tekrar işleme | `--reuse-existing` ile aynı sınıflandırma/hash altında yayınlanmış run tekrar kullanılır. Aynı event teslimi ve aynı kapsamda detector/correlator replay ayrı ölçülür. Seçenek olmadan analyze yeni run açabilir ve yeni gözlem ID’leri üretebilir. | Reuse run ID eşitliği, duplicate delivery’de yeni gözlem yok, aynı run replay’de yeni sinyal/vaka üyeliği yok. Önce/sonra DB ve stream sayaçları. Yeni run’daki davranış ayrı raporlanır. [CLI](../../apps/ingest/src/agnobet_ingest/cli.py) · [RC2 kabulü](V1_RC2_TEST_MATRIX.md) |
| NC-05 Yetkisiz kanıt | Bilinen sentetik vaka için geçerli ama sensör kapsamı dışındaki ANALYST, detail/evidence ve incident Orbital erişimini normal API/UI üzerinden dener. | Kapsam dışı nesnede 404 ve kanıt alanı sızıntısı yok. Aynı nesne yetkili oturumla erişilebilir. İsteği ve redakte HTTP sonucunu sakla. [Incident testi](../../apps/api/tests/test_incidents_api.py) · [Orbital testi](../../apps/api/tests/test_visualization_api.py) |

Canlı negatif kontroller yalnız aynı özel segmentte ve onaylı normal işlemlerle yürütülür. Her kontrol için ortak dosya ve rollback planı geçerlidir. Boş tespit sonucu yalnız ilgili rule ID, pencere ve test scope’u için hüküm verir.
