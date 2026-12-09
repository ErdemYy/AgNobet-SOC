# AğNöbet v1.0 — Docker envanter farkı

3 Aralık 2026 · **Geçmiş container hash’inde kısmi açıklama. `INVENTORY_DELTA_UNRESOLVED`**

| Kayıt | Container | Network | Volume |
| --- | --- | --- | --- |
| A3.1 bitiş | 25 · `540811912869…` | 24 · `283907caccbe…` | 48 · `b43a0eb95421…` |
| A3.2-P başlangıç | 25 · `2cf4eedf7107…` | 24 · `283907caccbe…` | 48 · `b43a0eb95421…` |
| A3.2-R başlangıç | 25 · `2cf4eedf7107…` | 24 · `283907caccbe…` | 48 · `b43a0eb95421…` |
| A3.2-R bitiş | 25 · `2cf4eedf7107…` | 24 · `283907caccbe…` | 48 · `b43a0eb95421…` |

Her iki geçmiş `protection.ps1` aynı sıralamayı ve formatı kullanıyor. Container ID’ye göre sıralı satırlarda ID, ad, image ID, state, `StartedAt`, restart count ve mount source/destination var. `CreatedAt` eski container hash’ine girmiyor. Volume hash’ine `CreatedAt` giriyor. Satır içi mount sırası inspect sırası. İki geçmiş JSON, global container/network/volume satırları yerine sayı ve SHA-256 saklıyor. Rollback ve iki servis için ayrıca seçili metadata var. Tarihsel satır sırası, önceki restart count ve bütün ID’ler bu iki manifestten geri çıkarılamaz.

## Gözlenen tarihsel olay

A3.1 bitiş manifestinin son yazımı **18:14:52 TRT**, A3.2-P başlangıç manifestininki **18:21:40 TRT**. Docker Desktop VM proxy logu **18:21:17.900 TRT** ve **18:21:18.239 TRT** zamanlarında AFET360 container’ının start rotasını kaydetmiş. Mevcut inspect aynı container adında **18:21:17.975 TRT** `StartedAt`, `running`, restart count **0** ve **13:59:42.740 TRT** `Created` gösteriyor. Dolayısıyla hash’e giren bir yaşam döngüsü alanı tarihsel aralıkta değişmiş. Mevcut Docker Desktop/backend süreçleri **16:51 TRT** başlangıçlı. Bu pencerede Desktop yeniden başlatmasına işaret eden gözlem yok. Daemon geçmiş boot UUID’si mevcut olmadığı için bağımsız kesin daemon boot karşılaştırması sınırlı.

Filtreli, kapanmış `docker events` penceresi boş döndü. Bu sorgu sınırlı olay geçmişi tutar. Mevcut loglarda beklenmedik create/remove kanıtına rastlanmadı. Eldeki kayıtlar tam tarihsel ID set farkını ve başka bir değişikliğin katkısı olup olmadığını gösteremiyor. AFET360 başlangıcı güçlü bir açıklama, eski özetin birebir yeniden üretimi açık. [Docker olay geçmişi](https://docs.docker.com/reference/cli/docker/system/events/)

## Güncel sahiplik ve imaj tabanı

Güncel container listesi tüm durumları içerir. Üç container çalışıyor. İkisi AğNöbet veritabanı ve Redis; üçüncüsü `afet360-eq-runtime-postgis`, Compose project etiketi boş ve harici isim alanında. Diğer container’ların sahiplik göstergeleri seçili proje/servis etiketleriyle QA kaydında. `org.agnobet.sequential=v1` filtresi sıfır eşleşme verdi. Kapsam yalnız bu yönetim etiketi ve gözlenen kaynak tabanı.

Yerel Suricata/Zeek adaylarında image ID ve `RepoDigests` birlikte kaydedildi. Mevcut ürünün varsayılan `agnobet-suricata:8.0.8-runtime` ve `agnobet-zeek:9.0.1-runtime` referansları yerel etiket listesinde bulunmadı. Örneğin `agnobet-suricata:8.0.8-v1qa` ve `agnobet-zeek:9.0.1-r7-ubuntu-minimal` için digest metadata var. Pilot için yetkili repo/digest, config ID, platform ve doğrulanmış motor binary sürümü eşleşmesi ayrı kapıdır.

Rollback volume katalogda UUID yayımlamadığı için kimlik karşılaştırması volume adı, driver ve creation time ile yapıldı. İki rollback metadata satırı, PostgreSQL/Redis container başlangıcı ve Redis R9C mount erişim modu önceki manifestlerle eşleşiyor. [Başlangıç kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203/before.json) · [Kapanış kanıtı](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203/after.json) · [Geçmiş proxy operasyonları](C:/Users/Erdem/AppData/Local/AgNobet/low-memory-lab/4ma32r-readonly-20261203/historical-proxy-operations.json)

