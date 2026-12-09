# AğNöbet v1.0 sürüm kararı

**Yerel v1.0 NO-GO · Production NO-GO · Final Windows adayı oluşturulmadı**

| Kapı | Durum | Kabul ve kalan ölçüt |
| --- | --- | --- |
| G1 Aday kimliği | **UNVERIFIED** | Tarihsel RC2 ZIP ve 951 payload doğrulandı. Kesin final kaynak/byte izin listesi, aday ID, lock/image/model ve secret taraması bekliyor. |
| G2 Kaynak ve izole runtime | **BLOCKED** | Adaptif G4 hizmet aşaması doğrulandı. Motor quota/attester/lease, tam legacy lab ve tarihsel envanter farkı açık. |
| G3 Gerçek motor ve ingest | **BLOCKED** | Sabit fixture regresyonu geçti. Taze Suricata/Zeek çalışması, Golden ve paralel karşılaştırma bekliyor. |
| G4 Kalıcılık ve recovery | **BLOCKED** | İzole mantıksal PostgreSQL backup/restore ve gerçek Redis replay PASS. Yönetimli DLQ replay, fiziksel recovery ve gerekli canlı bakım kabulü açık. |
| G5 Güvenlik ve SOC | **BLOCKED** | Gerçek PostgreSQL ve Redis ile 11 API güvenlik testi geçti. Final aday, tam SOC ve yetkili 4N kabulü bekliyor. |
| G6 Bağımsız Windows | **BLOCKED** | Yetkili ikinci Windows 11 PC veya VM ve onaylı Windows aday kurulumu gerekiyor. |
| G7 Erişilebilirlik ve dayanıklılık | **UNVERIFIED** | Yerel Chrome ve bileşen kontrolleri geçti. Fiziksel cihaz, manuel AT ve gerçek kayıp dayanıklılığı açık. |
| G8 Sürüm ve rollback onayı | **BLOCKED** | Aday ve aday rollback kabulü, bağlayıcı G1–G7 sonuçları ve yazılı yayın onayı açık. |

## Kesin kapsam kararı bekleyen dosyalar

108 satırlık inceleme, tarihsel RC2 ZIP ile çalışma checkpoint’inin sınırını gösteriyor. Güncel 4R güvenlik düzeltmesi için `config.py`, `persistence.py` ve `streams.py` birlikte değerlendirilmelidir. Bir seçenek bunları `cli.py` ve `sequential.py` çiftiyle taşır ve mevcut ardışık kilidi korur. Diğer seçenek 4R ile checkpoint CLI baytlarını seçer. `cli.py`, `sequential.py` fonksiyonunu doğrudan import ettiği için ilk seçenekte ikisi birlikte paketlenir. Altı Docker runtime modülü, adaptif QA, testler, raporlar ve lab kaynakları için otomatik overlay onayı yok. Tarihsel paketleyici mevcut aday dışı çalışma ağacını reddeder. Kesin seçim ve onaylı yol/SHA-256 listesi gerekir. [108 satırlık matris](V1_92_FILE_OVERLAY_DECISION_MATRIX.md) · [Güncel overlay ve checkpoint SHA-256](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/scope-overlay-digests.json) · [Tarihsel RC2 doğrulaması](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/rc2-verification.json)

P0 kalanları, aday kimliği, motorlu SOC kabulleri, tam legacy lab, ilgili bakım/recovery ve temiz Windows kurulumudur. P1 kalanları tarihsel envanter, 4N, fiziksel cihaz/manuel AT, güç kaybı ve dolu canlı canary kapsamıdır. P2 kalanları temiz kurulum tanıları, lab işletim iyileştirmeleri ve ayrı production 5C programıdır. [Kapanış kuyruğu](V1_REMAINING_EXECUTION_QUEUE.md)

**Kullanıcıdan gereken tek sonraki karar final aday için hangi kaynak seçkisinin inceleneceğidir.** Sisteme kota mount’u eklemek, ikinci Windows’a kurmak ve yayınlamak ayrı yetki ister.
