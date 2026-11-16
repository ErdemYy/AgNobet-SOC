# Phase 4B — Premium SOC Dashboard

Tarih: 2026-11-16. Başlangıç: `f16b00a704bf4eb5fd51665b5b9ccbb462b58859`
(`main`, Phase 4A baseline'ı).
Bu devam oturumunda mevcut Phase 4B çalışma ağacı yeniden doğrulandı.
Bu rapor `feat: unify premium SOC dashboard experience` yerel teslim
commit'inin parçasıdır; bitiş kimliği `git log -1 --format=%H` ile görülebilir.
Görsel kabul yalnızca kullanıcıya aittir.

## Teslim edilen arayüz

| Alan | Sonuç |
|---|---|
| Uygulama kabuğu | ≥1024 px'de 248 px sol gezinme + 64 px üst çubuk. Mobilde aynı DOM modal menü olur. Genel Bakış, Telemetri, Tespitler, Olaylar, İstihbarat, ML, Sensörler; ADMIN için Kullanıcılar ve Denetim kaydı. |
| Başlık hatası | Chrome 1600 px'de eski ML etiketi 40 px/iki satır ve çıkış düğmesi 54 px olarak yeniden üretildi. Yeni gezinme etiketleri ve çıkış `nowrap`; kullanıcı kimliği sınırlandırılmış ve tam adı title ile erişilebilir. |
| Tasarım sistemi | `.soc-app` kapsamlı koyu mavi-siyah yüzeyler, ince sınırlar, 26–36 px Outfit başlıklar, kompakt teknik metadata. Kabul edilen landing korunur. Ortak metric, meter dağılımı, önem işareti, kopyalama ve tooltip bileşenleri. |
| SOC genel bakış | Yeni korumalı `/overview`. Mevcut altı API'den gözlem/sinyal/açık olay/sensör sayaçları, açık önem dağılımı, köken, protokol, son vaka değişiklikleri, korelatör, istihbarat ve ML durumu. Kısmi hata bağımsız gösterilir; hata sıfır sayılmaz. |
| Telemetri | Özet önce gelir; kaynak/çalışma ayrıntıları açılır bölümde. Kayıt tablosu, filtreler, cursor sayfalama, kanıt kökeni korunur. Çekmecede gözlem kimliği, kayıt hash'i ve çalışma kimliği kopyalanabilir. UTC zamanları ve çevrimdışı PCAP etiketleri korunur. |
| Tespitler | Ortak önem paleti, kompakt KPI ve filtreler, daha geniş açıklama penceresi. Güven/önem, eşikler, ATT&CK ve kanıt akışları korunur; sinyal doğrulanmış saldırı olarak sunulmaz. |
| Olaylar | KPI, filtreler ve liste öncelikli; son değişiklikler açılır bölüme alındı. Geniş masaüstünde sınırlı yüksekliğe sahip kaydırılabilir analist işlem paneli; risk, ilişkili sinyaller, timeline, notlar ve kanıt zinciri korunur. Atama, disposition, geçiş ve sürüm çakışması aynı API'lere gider. |
| İstihbarat | Ortak KPI, sekme, form ve tablo dili. Sağlayıcı durumu, yapılandırılmamış feed, sona erme/iptal ve provenance ayrıntıları korunur. Yenileme ADMIN kuyruğudur; CISA KEV güvenlik açığı kataloğudur. |
| ML | Ortak araştırma KPI kartları ve sekmeler. Deneysel modeller, veri kümesi bağlamı, metrikler, karışıklık matrisi, kalibrasyon, SHAP, çekimserlik, ana makine anomalileri ve drift bileşenleri korunur. Hiçbir model operasyonel olarak etkin değildir. |
| Sensör/ADMIN | Aynı kabuk, form ve tablo sistemi. Envanter kaydı ile aktivite kanıtı ayrıdır. Gerçek ADMIN yetkileri, kullanıcı/rol işlemleri, audit filtre ve sayfalama korunur. |
| Duyarlılık | TR ve EN ayrı ayrı 375/768/1024/1440/1600/1920 px. İçerik konteyneri ≤800 px olunca etiketli kayıt kartları. Böylece sidebar'ın tükettiği genişlik de hesaba katılır. |
| Erişilebilirlik | Skip link, aktif sayfa, görünür odak, modal focus trap/Escape/odak geri dönüşü, inert arka plan ve scroll kilidi, ekran okuyucu yüklenme/hata durumları. Önem hem metin hem renk taşır. Reduced-motion korunur. |

## Gerçek veri ve güvenlik

Yeni backend rotası, veri modeli veya migration yok. Özet ekranı mevcut
istemcileri ve yanıt doğrulayıcılarını kullanır. API'de sensör ve nesne
görünürlüğü korunur; ANALYST genel bakışı ADMIN audit API'sine erişmez.
Oturum yönetimi, Argon2id, RBAC, CSRF, nonce CSP, audit ve gerçek motor
işleme kodları değiştirilmedi. `localStorage` içine oturum eklenmedi.

Tarayıcılar `agnobet_test` ve Redis DB 1'e bağlı API ile çalıştı. `.env`,
`.env.local`, geliştirme veritabanı ve mevcut fixture dosyaları değiştirilmedi.
Mevcut test verileri korunur; e2e'nin kendi geçici hesapları standart teardown
ile temizlenir (append-only not yazarları için mevcut deactivation kuralı
geçerlidir). Testlerin oluşturduğu audit ve UI kayıtları yalnızca test DB'dedir.
İlişkisiz Docker konteynerine müdahale edilmedi. Push/deploy yapılmadı;
Phase 4C başlatılmadı.

## Doğrulamalar

| Kontrol | Sonuç |
|---|---|
| TypeScript | PASS |
| ESLint, sıfır uyarı | PASS |
| Hedefli UI testleri | Önceki çalışma kaydı: 49 geçti; bu oturumda tam Vitest paketiyle doğrulandı |
| Tam Vitest | 31 dosya, 524 geçti |
| Next.js production build | PASS; `/overview` dinamik ve korumalı |
| API auth/RBAC | Önceki çalışma kaydı: 58 geçti (`test_auth.py`, `test_rbac.py`); bu oturumda Playwright güvenlik regresyonları yeniden geçti |
| Playwright, gerçek Chrome | **132/132 geçti**; son tekrar: 2 worker, 3,0 dakika, Playwright tarafından başlatılan API/production web; `.last-run.json` passed |
| Responsive / TR-EN / CSP | 12 matris testi × 9 modül; ayrıntılar görsel QA raporunda |
| Backend / Docker / Alembic değişikliği | Yok; motor ve migration testlerini tekrar çalıştırmayı gerektiren backend değişikliği yapılmadı |

İlk browser koşusu 130/132 geçti: iki eski test viewport ≥768 olduğunda
sütun başlığı bekliyordu. Testler artık **kullanılabilir içerik genişliğini**,
kart hücrelerini ve görünür hücre etiketlerini de doğrular. Hiçbir kapsam veya
yetki iddiası çıkarılmadı. Sonraki dört-worker koşusunda yerel ağ istekleri
5/8 saniyede kesildi (health ve event detail trace kayıtları). Devam oturumunda
temiz sunucu başlangıcıyla dört worker üzerinden 132/132 geçti; API
güvenlik/timeout sınırları değiştirilmedi. Yeni testin
sağlık bekleme süresi mevcut yeniden kontrol aralığını kapsar.

Son ek doğrulama: iki worker ile de **132/132**, 3,0 dakika.
Log: git-ignored `data/phase4b-final-e2e.log`. Önceki yükleme hataları bu
koşuda tekrarlanmadı.

## Mimari, Graphify ve performans

[ADR-010](../adr/ADR-010-soc-design-system.md),
[frontend mimarisi](../architecture/frontend.md), tasarım tokenları, sistem
mimarisi, README ve yol haritası güncellendi. Graphify mevcut kurulumuyla
`graphify update .` başarıyla tamamlandı: 4724 düğüm, 15592 kenar,
169 topluluk. `SiteHeader → AppNavigation`, `OverviewPage → OverviewView`,
altı API istemcisi ve ortak metric/önem bileşenleri sorgulandı. Overview
sayfasından view'a import yolu tek hop. Ayarlar ve hook'lar korundu.

Yeni paket veya görselleştirme kütüphanesi yok. Native `meter`, CSS ve mevcut
React bileşenleri kullanılır; uygulamaya WebGL veya frame döngüsü eklenmedi.
Yerel Chrome boşta ölçümü [phase-4b-performance.json](phase-4b-performance.json)
içindedir: son tekrar 1600×1000, 5 saniyede **35 ms main thread, 0 layout,
45,84 MiB JS heap, 0 page error** (Chrome 157.0.8103.52). Önceki örnek
24 ms / 42,67 MiB idi. Bu bir
üretim performans garantisi veya Lighthouse puanı değildir.

## Görsel kanıt ve sınırlar

[Görsel QA](phase-4b-visual-qa.md) ve `phase-4b-screens/before/`,
`phase-4b-screens/after/`: **19 önce, 66 sonra PNG**.
Görüntüler yalıtılmış test DB'sinin gerçek API
yanıtlarından üretilir; sentetik laboratuvar ve test envanteri içerir.

Chrome headless kullanıldı; yerel computer-use pipe bağlantısı yoktu.
Fiziksel telefon, Safari/Firefox, yüksek yakınlaştırma veya tam ekran okuyucu
oturumu bu fazda denenmedi. Küçük teknik etiketlerin yoğunluğu kullanıcı
incelemesine açıktır. Landing'in statik ürün önizlemeleri kabul edilmiş 4A
görselleridir ve eski kabuğu gösterir. Altı endpoint aynı DB transaction'ının
atomik görüntüsü değildir; genel bakış anlık tarihsel özet niteliğindedir.

Teknik kabul, son yeşil regresyon doğrulamalarına dayanır. Görsel tasarımın
kabul edildiği iddia edilmez.

Değişen metin dosyaları gerçek yerel secret değerleri ve anahtar örüntüleriyle
tarandı: **0 eşleşme**. `git diff --check` temiz. Yeni dependency yok.

TECHNICALLY READY — AWAITING USER VISUAL ACCEPTANCE
