# AğNöbet v1.0 Windows release candidate kabulü

**Aday `agnobet-winrc-20261204-87d0641e` incelemeye hazır. Resmî yerel v1.0 ve production NO-GO.** [Aday kimliği ve kapsam](V1_WINDOWS_FINAL_RC_BUILD.md)

| Kontrol | Gözlenen | Sonuç |
| --- | --- | --- |
| Aday kaynağında hedefli regresyon | 60 test geçti. 4R DLQ/ACK hata sınırı, cross-stream ID, payload çelişkisi, paket importları, checkpoint CLI, iki motor çağrısının paralel zamanlanması, API güvenlik kontrolleri ve arşiv doğrulayıcısı. | PASS · [JUnit](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/regression.xml) |
| Gerçek PostgreSQL 17.6 ve Redis 8.4.8 | Sentetik `0012` şemada yeni gözlem kalıcı yazıldı. Aynı teslim ikinci gözlem üretmedi. Çelişki tek audit/arıza ve tek DLQ ile sonuçlandı, pending sıfırdı. | PASS · [Servis kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/db-f3424668e6164a3684d9481dd0eb0c4a/result.json) |
| Gerçek servislerle Auth/RBAC | 4 hedefli test geçti. Hardened cookie, logout, CSRF ve analist yazma yetkisi reddi. | PASS · [RBAC kaydı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/db-f3424668e6164a3684d9481dd0eb0c4a/rbac-live.log) |
| Temiz Windows açılımı | Kilitli Python ve Web kurulumu tamamlandı. API ve Web/BFF liveness 200, `/login` 200. Bağımlılıkların kasıtlı olarak erişilemez olduğu provada API ve BFF readiness 503 döndürdü. | PASS · [Windows duman testi](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/api-native-win.json) |
| Masaüstü başlatıcısı | Çıkarılan betik çalıştı. Mevcut PostgreSQL başka bir kaynak dizinine ait olduğu için çıkış kodu 1 verdi. Docker erişimi salt okunur komutlarla sınırlıydı. | PASS · Sahiplik reddi. Tam launcher başlangıcı BLOCKED. [Başlatıcı kaydı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/launcher-native-win.log) |
| Gerçek motor ve Golden | Docker ext4 veri mount’u `noquota`. Motor çıktısına uygulanmış ve doğrulanmış hard kota eksik. | BLOCKED · [Platform kaydı](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/platform-final.json) |

Hedefli servis koşusunda Windows kullanılabilir RAM 5,27–5,69 GiB aralığında kaldı. Cgroup bellek tepeleri PostgreSQL’de 170,35 MiB, Redis’te 28,08 MiB, taşıyıcıda 44,67 MiB idi. Geçici kaynaklar temizlendi. Önceki Docker envanterindeki tek fark QA bittikten sonra oluşan boş varsayılan bridge’in kimliğiydi. Bu fark açık tutuldu. [Envanter ve temizlik](C:/Users/Erdem/AppData/Local/AgNobet/agnobet-winrc-20261204-87d0641e/final-verification.json)

## G1–G8

| Kapı | Durum | Açık bağlayıcı kabul |
| --- | --- | --- |
| G1 Aday kimliği ve bütünlük | **PASS** | Bu ZIP’in onaylanan byte kapsamı, manifesti ve temiz açılımı doğrulandı. |
| G2 Kaynak ve izolasyon | **BLOCKED** | Adayın servis QA’sı geçti. Motor çıktı kotası, runtime attester/lease ve tam lab açık. |
| G3 Gerçek motor ve offline ingest | **BLOCKED** | Hard kota sonrası gerçek Suricata/Zeek ve Golden sayım mutabakatı gerekiyor. |
| G4 Kalıcılık ve kurtarma | **BLOCKED** | İzole persistence ve replay geçti, ayrı mantıksal restore geçmiş kanıtı geçerli. Yönetimli DLQ replay, fiziksel kurtarma ve canlı PostgreSQL bakım kabulü açık. |
| G5 Güvenlik ve SOC | **BLOCKED** | Aday Auth/RBAC geçti. PCAP’tan başlayıp SOC Dashboard/Yörünge’ye uzanan gerçek E2E ve tam 4N açık. |
| G6 Bağımsız Windows | **BLOCKED** | Yetkili, temiz Windows 11 PC veya izole VM’de bu SHA-256 ile kurulum, ilk/ikinci açılış ve kurtarma gerekiyor. |
| G7 Erişilebilirlik ve dayanıklılık | **UNVERIFIED** | Önceki Chrome ve bileşen kanıtı mevcut. Adayda fiziksel cihaz, manuel yardımcı teknoloji ve gerçek kayıp dayanıklılığı açık. |
| G8 Yayın ve rollback | **BLOCKED** | Aday rollback kabulü, bağlayıcı kapı sonuçları ve yazılı yayın onayı gerekiyor. |

Resmî yayın öncesi ayrı kararlar, motor için kota uygulayan izole alanın sağlanması, bağımsız Windows hedefinin yetkilendirilmesi ve gerekli canlı bakım/rollback penceresidir. Resmî GO kararı bağlayıcı kabuller tamamlandıktan sonra verilir. Production için mevcut 5C koşulları geçerlidir.
