# AğNöbet 2.0 · INTEG-02

21 Aralık 2026 · `integration/v2` · `%USERPROFILE%\Documents\AgNobet-INTEG-01`

Başlangıç temizdi. HEAD `da4041bbb2c497b88730221c43a3979e6629069c` ile eşleşti. Dört worktree ve geçmiş doğrulandı. Uygulama commit'i `534e155d7f1255eae421fa5d3186b4ec4fb863ad`. Belge teslim SHA'sı için `git log -1 --format=%H -- docs/v2/INTEG_02_REPORT.md` kullanın. Main 3812390, Foundation 03815e2 ve Detection 7b3bd3b korundu. Push veya merge yapılmadı.

| Kabul alanı | Durum | Dayanak |
|---|---|---|
| INTEGRATION_STATUS | PARTIAL | Redis regresyonları kapandı. Tam geri yükleme açık. |
| TECHNICAL_STATUS | PARTIAL | Ana API koşusu çıkış kodu 1 |
| VISUAL_STATUS | REVIEW_REQUIRED | Ölçüm açıklaması düzeltildi. Kullanıcı kararı bekleniyor. |
| WINDOWS_PACKAGE_STATUS | BUILT_AND_SMOKE_TESTED | Yerel taşınabilir aday. İkinci cihaz NOT_VERIFIED. |
| LIVE_READINESS_STATUS | AWAITING_USER_APPROVAL | Kart hazır. Kapsam, saklama, izin ve cihaz ön koşulları bekliyor. |
| REAL_NETWORK_STATUS | NOT_VERIFIED | Fiziksel yakalama yapılmadı. |
| ML_ACTIVATION_STATUS | BLOCKED | Veri kabulü ve canlı özellik eşliği sağlanmadı. |
| PRODUCTION_STATUS | NOT_APPROVED | Kullanıcı onayı yok. |

## Değişiklikler

Canlı Trafik ekranı boşta ölçülmeyen değerleri çizgiyle gösterirken açıklama bunları sıfır olarak niteliyordu. `apps/web/src/i18n/live-network.ts` içinde Türkçe ve İngilizce metin düzeltildi. V2-01C düzeni, API, çalışma zamanı, güvenlik kapıları ve PAR-009A alarm politikaları korunuyor. Testler ve bağımlılıklar değiştirilmedi.

Bu rapora ek olarak [API bulguları ve tekrar koşusu](API_TEST_RECOVERY_REPORT.md), [paket ve SHA-256](DEPLOYMENT_VALIDATION_REPORT.md), [kullanıcı kabul kartı](LIVE_01_ACCEPTANCE_CARD.md) ve `screenshots/integ-02/` altındaki üç analist görüntüsü eklendi. PROJECT_STATE.md, HANDOFF.md, TASKS.md ve [sonraki devir](NEXT_PHASE_HANDOFF.md) güncellendi.

## Test sonuçları

| Grup | Sonuç |
|---|---|
| Ana API | 269 toplandı. 268 geçti, 1 başarısız ve aynı testte 1 kapanış hatası. Atlanan yok. Altı Redis başarısızlığı ve SCAN kapanışı giderildi. Docker koruması geri yüklemeyi engelledi. |
| PostgreSQL ve Redis | API içinde 4/4 geçti. Denetim yazma/okuma, eklemeli tablo, Redis ping ve readiness. TLS, relay/backoff, dead-letter, tekrar teslim ve çelişen kanıt ayrıca geçti. |
| Windows backend | 744 geçti, 21 atlandı, 1 seçim dışı. 17 gerçek motor izni, iki eksik yerel veri kesiti, symlink ve SeRestorePrivilege. UDP gönderen laboratuvar DNS testi görev sınırı gereği çalıştırılmadı. |
| PAR ve sözleşmeler | 107/107 geçti. Araştırma testleri, INTEG-01 HTTP/SSE ve DEMO fixture korumaları. |
| Web | TypeScript ve ESLint geçti. Vitest 56 dosya, 779/779. Standart ve Windows standalone üretim derlemeleri geçti. Kontrast 23/23. |
| Playwright | Son üretim derlemesi, gerçek Next.js ve FastAPI, Chromium, üç işçi. **187/187 geçti**, 4,2 dakika. Atlama ve Redis yetki uyarısı yok. |
| Benchmark | Standart ve `--scenarios --time` geçti. 24 temel gözlem, 84 ortak değer, 837 senaryo ve 837 tekilleştirilmiş tekrar, 7 davranış sinyali, negatif kontrol eşleşmesi 0. Toplu p50 91,51 ms, p95 101,49 ms. Bunlar çevrimdışı koşu ölçümleri. |
| Gizlilik ve erişim | Yukarıdaki gruplarda oturum iptali, yeniden bağlantı, rol ayrımı, CSRF, fiziksel izinler, kanıt üyeliği, kimlik sızıntısı ve denetim geri alma kontrolleri geçti. Sayılara yeniden eklenmedi. |
| Depo | `graphify update .` tamamlandı. `git diff --check` geçti. |

### Koşu notları

Bu worktree'de `apps/web/AGENTS.md` ve `deploy/professional-live/tests` bulunmuyor. Yerel Next.js dağıtım belgesi okundu. Windows testleri doğrudan `deploy/professional-live` içinde `python -m pytest . -o addopts=--import-mode=prepend -k "not test_lab_dns_answers_long_labels_with_nxdomain_only_to_lab_peers"` ile çalıştırıldı. İlk yanlış dizin seçimi ve fixture import hatasından sonra PAR grubu kökten `python -m pytest research/detection/tests scripts/test_v2_fixture_tools.py -o addopts=--import-mode=prepend` ile toplandı.

Playwright için PostgreSQL'e yalnız çevrimdışı laboratuvar girdileri yazıldı. Kayıtlı dedektörler ve korelasyon 15 sinyal ve 4 olay üretti. İki model de 100 laboratuvar satırının araştırma puanlaması öncesi ve sonrasında experimental kaldı. Yalnız flow-bro puanlama yaptı. Eğitim, aktivasyon ve saldırı trafiği yok.

İlk hesap dosyası yolu korumada reddedildi. İzinli git-ignored dizine geçildi. İlk tam Chromium koşusunda 186 geçti ve telemetri testi eksik Redis okuma kapsamından kaldı. Yeni geçici hizmetle telemetri geçti. Dört işçiyle 186 geçti, yönetici denetim sayfasına girişte 20 saniye zaman aşımı görüldü. Süre veya kabul koşulu değiştirilmedi.

Son koşuda yeni veritabanı ve indeks 13 kullanıldı. Yönetici denetim sayfası ve telemetri dahil tüm testler geçti. Dört işçideki tekil zaman aşımının nedeni kesinleşmedi. Sonuçlar birbirine eklenmedi. E2E hesap dosyaları temizlendi. Yalnız görev kimliği doğrulanan üç geçici konteyner ve iki ağ kaldırıldı. Etiketli kalıntı bulunmadı.

## LIVE-01 kararı

V1 ve V2 HTTP/SSE, sensör yaşam döngüsü, bilinmeyen kayıp sayaçları, rol ve oturum kapıları, varsayılan Komuta Merkezi, DEMO/LAB/REPLAY/canlı ayrımı, sinyal–alarm–olay ilişkileri ve V3 sözleşmesi çevrimdışı sınandı. Gerçek sensör güvenilirliği ve gerçek ağ doğruluğu bu kapsamın dışında. LLM kapalı. UDP yön belirsizliği, SYN tekrar sayımı, eşikler ve alarm kotası kullanıcı kararına bırakıldı.

İlk gözlem ancak [karttaki](LIVE_01_ACCEPTANCE_CARD.md) açık izin, tek adaptör, en fazla 60 saniye, veri saklama ve durdurma koşulları sağlandığında ayrıca değerlendirilebilir. Firewall veya Npcap ayarı değiştirilmedi. Otomatik engelleme, fiziksel yakalama ve dış ağ yayını yapılmadı.
