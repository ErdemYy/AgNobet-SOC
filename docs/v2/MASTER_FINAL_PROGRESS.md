# MASTER FINAL · İlerleme

23–24 Aralık 2026 · Dal `integration/v2` · Başlangıç `ad014db94e72c4a4863adf7e60069984096917fe` (doğrulandı)

Görev dosyası Git'e eklenmez. Yerel ayrıntılar (indirme, silme, özet, loopback bütçesi) teslim kökündeki `work/ledger.json` içindedir.

## Başlangıç denetimi

| Kontrol | Sonuç |
|---|---|
| Dal ve HEAD | Beklenen; yalnız dört görev TXT'si izlenmiyor |
| Uzak depo | `ErdemYy/AgNobet-SOC`, herkese açık, varsayılan dal `main` (`5af8396`); yerel dal 144 commit ileride, geride değil |
| Uzak CI | `main` üzerindeki son koşular **başarısız**: `ruff format --check` ve API imajındaki `krb5-libs` sürümü |
| Uzak sürüm / etiket | Yok |
| rc.4 ZIP | Değiştirilmedi |
| Kaynak | Boş RAM 5,1 / 15,2 GB, boş disk 17,1 GB |
| Docker | Açık: `agnobet-postgres-1` ve `agnobet-redis-1` çalışıyor; kalıcı veriye bağlı, **kullanılmaz**. 25 kapsayıcı, 27 imaj, 54 birim |
| Masaüstü kısayolu | `AgNobet SOC.lnk` → v1.6.0 |
| Web taban çizgisi | Vitest 980/980, TypeScript ve ESLint temiz |
| Ruff taban çizgisi | 9.199 bulgu; `apps/` ve `packages/` içinde 18 |

## Aşamalar

| Aşama | Tamamlanma ölçütü | Durum |
|---|---|---|
| 05–06 Kaynak denetimi, backend | Bulgular yeniden üretildi, düzeltildi, test eklendi | Bitti: F1–F11 |
| 07 13 sınıf | Her sınıfta sözleşme, sentetik test, karşı örnek, eksik veri tepkisi; arayüzde kapsam açıklaması | Bitti; doğrudan destek artmadı |
| 08 Kural deneyi | Ön kayıt commit'i, tek koşu, karar | Bitti: REJECTED |
| 09 Gölge ölçümü | Kapalı/açık eşlenmiş tekrarlar | Bitti; V1 sonuçları aynı |
| 10 Sensörler | B17, B18 sabit saatle ve pakette | Bitti |
| 11–13 Tasarım | Ortak bileşenler, önce/sonra, sekiz boyut | Bitti; kişisel kabul kullanıcıda |
| 14 Test | Son kaynakta tüm takımlar | Bitti ([matris](TEST_MATRIX_FINAL.md)) |
| 15 Paket | rc.5, duman testi, loopback (3 / 3 kullanıldı) | Bitti; loopback bir önceki derlemede |
| 16 Kısayol | Gerçek `.lnk`, geri okuma | Bitti: test profilinde açıldı, kişisel hedef doğrulandı |
| 17–18 Akademik dosyalar | PDF, PPTX, görsel denetim | Yerel teslim |
| 19–20 GitHub | Push, PR, CI, sürüm, geri okuma | Depo sayfasında |
| 21 Son PDF, BASLA.html | Sürüm ve satırlar aynı | Yerel teslim |

## Bulgular

| # | Önem | Bulgu | Durum |
|---|---|---|---|
| F1 | Orta | RC4 matrisi beacon için "en az 8 aralık" yazıyor; kod 8 **başlangıç** (7 aralık) istiyor | Arayüz metni düzeltildi, sayılar `test_threat_coverage.py` ile koda bağlı. [Yeni matris](DETECTION_COVERAGE_MATRIX_FINAL.md) da düzeltildi |
| F2 | Yüksek | Uzak CI hiç yeşil olmadı (yukarıda) | Kaynakta düzeltildi (`0d14430`); sonuç PR sayfasında |
| F3 | Yüksek | Windows'ta "Tespitler" sayfası, yalnız kayıtlı çalışmaları okuyan yedi kuralı "Etkin" gösteriyordu | Düzeltildi: "Yalnız kayıtlı analiz" veya "Henüz çalışmadı"; 13 sınıflık kapsam tablosu eklendi |
| F4 | Yüksek | Windows sunucusu son etkin yöneticinin kendini kapatmasına izin veriyordu; parola sıfırlama ve rol değişikliği açık oturumları bitirmiyordu; `is_active: "false"` hesabı etkin bırakıyordu | Düzeltildi: önce 10 test başarısız oldu, düzeltmeden sonra 10/10 geçti (`test_user_administration.py`) |
| F5 | Orta | Alarm üreten iki kural senaryolarda ve tehdit sayfasında "yalnız gölge" yazıyordu | Düzeltildi (`87e1d41`) |
| F6 | Orta | Windows sürümü, bulunmayan istihbarat verisi için 0 gösteriyordu | Düzeltildi: "bu sürümde yok" (`32ba511`) |
| F7 | Yüksek | LightGBM 4.7.0 ve öncesi, bozuk model dosyasında bellek dışına okuyabiliyor (CVE-2026-92786); düzeltilmiş sürüm yok | Dosya, kütüphaneye verilmeden yapısıyla denetlenir (`5e2d52e`) |
| F8 | Orta | `.gitignore` içindeki `coverage/` kuralı `research/coverage` klasörünü de gizliyordu | Düzeltildi (`aff5447`) |
| F9 | Orta | 30 saniyelik motor denetimi canlı yanıtı 0,7 saniyeye kadar bekletiyordu; uzun koşuda bulundu | Düzeltildi (`40f40f7`) |
| F10 | Orta | Tablet eski genel bakış sayfasıyla açılıyordu; reddedilen isteğin gövdesi sonraki istek sanılabiliyordu | Düzeltildi (`0d4ae81`, `f249400`) |
| F11 | Yüksek | Masaüstü simgesi pencereyi açar açmaz kapatıyordu; yalnız açılmış paketle bulundu | Düzeltildi (`ac0a153`), test artık komutu çalıştırıyor |
| F12 | Orta | Laboratuvar, disk yetmediğinde kaç GB gerektiğini söylemiyordu; kullanıcı denemesinde bulundu | Düzeltildi (`a440173`), paket yeniden üretildi |
| F13 | Orta | Tip denetimi ve 26 test Linux'ta geçmiyordu; kapsam testleri yalnız Windows'ta bulunan yakalama modülünü istiyor | Düzeltildi (`40d3563`, `25f9ff2`); kapsam testleri GitHub'da Windows makinesinde koşuyor (`8d94fba`) |
| F14 | Yüksek | Örnek Docker görüntülerinde bilinen açıklar vardı: Redis 13, API 13, PostgreSQL 15, Zeek 141 (5'i kritik). Uygulama bu görüntüleri kullanmaz | Redis, API ve PostgreSQL güncel paketlerle derleniyor (`25f9ff2`); Zeek, açıklı Node paketleri olmadan kaynaktan derleniyor (`8d94fba`). GitHub taramasında beş görüntüde de yüksek veya kritik bulgu 0. Yeni Zeek görüntüsü sürüm ve eklenti listesiyle denendi, kayıtlı trafik çözümlemedi. Üreticinin hazır dosyasını kullanan `Dockerfile.zeek` karşılaştırma için duruyor, açıkları sürüyor ve artık taranmıyor |
