# INTEG-01 · Bütünleşik doğrulama

21 Aralık 2026 · Windows AMD64 · uygulama commit'i `9d5e6172fa10e5e712bef917b731da7314124753`

| Kontrol | Sonuç | Kapsam |
| --- | --- | --- |
| TypeScript, ESLint | Geçti | `pnpm.cmd --filter web typecheck`, `lint` ve sıfır uyarı sınırı |
| Vitest | 56 dosya, 779 geçti | V1 / V2, eski örnek, kesinti, yeniden bağlantı, ölçüm, model durumları ve yönlendirme |
| Üretim | Geçti | Standart Next.js, Windows standalone ve ayrı fixture derlemesi |
| Playwright | 187/187 geçti | Chromium, gerçek Next ve FastAPI, izole PostgreSQL ve proje Redis erişimi, TR/EN |
| Kontrast | 23 geçti | `node scripts/v2_contrast.mjs`, tanımlı renk çiftleri |
| API pytest | **262 geçti, 7 başarısız, 2 kapanış hatası** | 269 test toplandı. Hatalar ek test sayılmadı. Python 3.14.10 |
| PostgreSQL / Redis | 4/4 geçti | `apps/api/tests/test_integration.py` içindeki denetim gidiş dönüşü, eklemeli tablo, Redis ping ve bağımlılık hazır olma testleri. Akış izinleri aşağıda açık kalır. |
| Windows backend | 744 geçti, 21 atlandı, 1 kapsam dışı | Python 3.12.16, Windows yerel test dizini, prepend import |
| PAR ve entegrasyon | 107 geçti | PAR-001–009A, yeni üç HTTP/SSE sözleşme testi ve altı fixture koruma testi |
| Benchmark | Geçti | Standart ve `--scenarios --time`, kaydedilmiş yerel sentetik girdiler |
| Görsel matris | 48/48 üretildi | Her profilde 6 görünüm × 4 boyut. Kullanıcı kabulü bekleniyor. |

## Deney koşulları

Yalnız mevcut AğNöbet geliştirme servisleri kullanıldı. PostgreSQL 127.0.0.1:5432 ve Redis 127.0.0.1:6380. Varsayılan 6379 kullanılmadı. Alembic 0012 düzeyinde iki ayrı geçici test veritabanı, test uygulaması için Redis 14 ve E2E için 15 seçildi. Uygulama hesabı SELECT ve PING yapabildi. DBSIZE ve SCAN izinleri olmadığı için Redis'in boşluğu kanıtlanamadı. Genel anahtar silme, ACL veya konteyner değişikliği yapılmadı. Koşudan sonra yalnız görev için açılan PostgreSQL veritabanları ve yarıda kalan denemenin boş bağlantılı test veritabanı kaldırıldı.

İlk E2E denemelerinde eski rota ve gezinme beklentileri, yetersiz laboratuvar kayıtları ve yönetici kataloğunun boş olması sorun çıkardı. Çekmece ve odak testleri güncel arayüze uyarlandı. Yönetici yapılandırması projenin `register_detectors` işleviyle test veritabanına kaydedildi. İkinci koşu 184 başarılı, bir başarısız ve iki eksik çıkarım kaydı nedeniyle atlanmış testle bitti. Son tam koşuda 187 test geçti, atlama yoktu. Mobil gösterge CSS düzenlemesinden sonra standart derleme tekrarlandı. Auth, detections ve SOC grubunda 62/62 yeniden geçti. Bu sayı toplam testlere yeniden eklenmedi.

E2E verisi çevrimdışı laboratuvar gözlemlerinden ve yalnız test için türetilmiş sentetik metadata gruplarından oluştu. Dedektör ve korelasyon işçileri 15 sinyal ve 4 olay üretti. İki doğrulanmış araştırma modeli test veritabanına deneysel olarak kaydedildi. `flow-bro-2026.11.1` yalnız bu veritabanındaki 100 laboratuvar satırını `research_only=true` ile puanladı. Öncesi ve sonrasında her iki durum da `experimental` kaldı. Model eğitilmedi veya aktive edilmedi. Bu çalışma model başarım kabulü sağlamaz.

## Açık API sorunları

İlk çalıştırma Redis geri çekilmesinde takıldı. İkinci çalıştırmada geçici yerel pytest eklentisi, `test_sensor_inbox` ve `test_phase5c_hardening` asenkron testlerine 35 saniyelik sınır uyguladı. Testler atlanmadı. `apps/api/tests` çıkış kodu 1 oldu.

- `test_phase5c_hardening` içindeki relay/backoff testi ve `test_sensor_inbox` içindeki üç TLS kurtarma varyantı, dead-letter kurtarma ve çelişen kanıt testi Redis anahtar veya `XGROUP CREATE` izinleri nedeniyle başarısız oldu.
- `test_encrypted_synthetic_database_and_evidence_restore` Docker başlatmak istedi. Deponun gerçek motor koruması engelledi. Hem test hem kapanış denetimi hata verdi. Yeni servis kurulmadı.
- `test_intelligence_is_exact_observation_context_and_sensor_scoped` kapanışındaki Redis SCAN işlemi yetkisizdi. Geliştirme hesabına yeni izin verilmedi.
- Yetkilendirme, CSRF, oturum, delil ve gizlilik denetimleri tam koşuların içindedir. Windows V2 iki rol, kimliksiz erişim, eski istemci, bilinmeyen sürüm, tekrar bağlantı, logout ve akış sonunu sınar. V3 testinde kesintili rapor, null gözlem, kayıt değişmezliği, erişim ve kimlik sızıntısı kontrol edildi.

## Kapsam sınırları

Windows paketinde gerçek motor izni bulunmayan 17 test, iki yerel CIC-IDS2017 kesiti testi, sembolik bağ oluşturma ve SeRestorePrivilege gerektiren testler atlandı. UDP gönderen `test_lab_dns_answers_long_labels_with_nxdomain_only_to_lab_peers` açıkça seçim dışı bırakıldı. Ağ yetkilendirme sınamaları izole fixture ile yapıldı. Fiziksel ağ, saldırı trafiği ve ayrıcalıklı işletim sistemi denemesi yapılmadı.

Benchmark 24 temel gözlem, 84 ortak değer ve 837 senaryo gözlemi üzerinden çalıştı. Yeniden gönderilen 837 gözlem tekilleştirildi. Yedi davranış sinyali üretildi, negatif kontrol adreslerinde eşleşme yoktu. Yüklü makinede toplu işlem p50 90,69 ms, p95 103,71 ms ölçüldü. Bunlar fiziksel sensör hızı veya doğrulanmış yanlış alarm oranı olarak yorumlanamaz.

## Görsel doğrulama

Boş profil doğrudan geçici Windows API'sine bağlandı. Sıfır olay ve sıfır sinyal doğrulandı. Olmayan olay kimliğiyle bulunamadı durumu görüntülendi. Bu profilde paket model dosyaları bulunmadığından araştırma bilgisi kullanılamaz durumdadır. DEMO profilinde beş sinyal, katalogda toplam beş ve beş olay doğrulandı. Her boyutta profil rozeti, belge genişliği ve tarayıcı çalışma zamanı hataları denetlendi. Yatay sayfa taşması gözlenmedi. Komuta Merkezi ve canlı trafik SSE kullandı.

Görüntü matrisinde aynı üretim derlemeleri yerel `next start` üzerinden sunuldu. Next standalone için doğrudan server.js kullanılması uyarısı verdi. Teslim edilen paketin başlatma denemesi ayrıca [Windows raporunda](WINDOWS_RELEASE_CANDIDATE.md) açıklanır. Ekran boyutları tarayıcı öykünmesidir. Fiziksel tablet doğrulanmadı. Görsel dizin *(görsel yerel arşivde)*.
