# AğNöbet v1.0 — Kritik yol ve çıkış ölçütleri

3 Aralık 2026, TRT · **Resmî yerel v1.0 NO-GO** · **Phase 5C BLOCKED** · **Production NO-GO**

Yerel sürüm kapsamı mevcut Windows/loopback çevrimdışı SOC ürünüdür. 4M düşük bellek yeteneği, tam lab ve Phase 4N inceleme kapsamında açık takip edilir. Daha eski RC2 kontrol listesi bunları kendi adıyla listelemiyor. Dolayısıyla bu plan bunların resmî final çıkışına bağlanacağı kararı görünür tutar ve hazırlık kanıtlarını PASS’e yükseltmez. Kullanıcının kapsam kararı olmadan hiçbir bekleyen kapıya muafiyet yok. [Yerel sürüm listesi](V1_RELEASE_READINESS_CHECKLIST.md) · [RC2 açık kapıları](V1_RC2_OPEN_ISSUES.md)

## Bağımlılıklar

~~~text
Onaylı aday kimliği, paket manifesti ve kanıt matrisi
├─ Kaynak admission + ayrı yetki
│  ├─ Guest kimliği + izole runtime + kota/lease/image → gerçek ardışık motor kabulü
│  ├─ 6 GiB lab admission → izolasyon / servisler / restart → ayrı 4N kabulü
│  └─ 4K-T bakım admission → yedek / restore → canlı PostgreSQL 0012 kabulü
├─ Hedef paralel motor pin ve Golden kabulü
│  └─ İzole PostgreSQL/Redis + persistence/replay → SOC uçtan uca kabul
├─ Hedef güvenlik regresyonu + UI/erişilebilirlik
└─ Ayrı Windows hedefi → temiz kurulum ve ilk/ikinci açılış
   → aynı adayın hedef SOC, veri ve recovery kabulü
Bütün bağlayıcı yerel kapılar, geri dönüş kanıtı ve açık kullanıcı kararı → Release GO/NO-GO
~~~

Ayrı Windows hedefi sağlandığında değişmez RC2 ile 4G kanıtı diğer bakım adımlarını beklemeden alınabilir. Kaynak ve uygulama değişiklikleri final paketi etkilerse final adayı aynı bağımsız hedefte yeniden doğrulanır. İzole `0012` ve Redis recovery provası, canlı 4K-T bakımından ayrıdır. Bir bakım penceresinin durması izole kanıt hazırlığını engellemez. Tam 4M lab ve 4N, aynı önkoşula sahip ardışık adımlardır.

## Resmî yerel çıkış kontrolü

| Kapı | Mevcut karar | GO için kanıt |
| --- | --- | --- |
| G1 · Aday ve bütünlük | OPEN. 4F checkpoint kapalı, RC2 inceleme paketi kabul edilmiş, son aday manifesti yok. | Onaylı final kaynak/commit veya kontrollü overlay, temiz doğrulama, sürüm/lock/model/image pin’leri, SHA-256, izin listesi, secret taraması ve kılavuz uyumu. Önceki ZIP değişmez tutulur. |
| G2 · Resource / isolated runtime | BLOCKED. Gerçek pilot 4 GiB, tam lab 6 GiB; guest ve gerçek quota kanıtı açık. | İlgili kapsam için taze bağımsız host/guest, yetki, namespace ve gerçek limit/temizlik. Aktif ölçek ve izole katalog. `RUNTIME_PILOT_ALLOWED` ve `REAL_QUOTA_ACCEPTED` ancak kendi kanıtıyla yeniden karara bağlanır. |
| G3 · Gerçek motor ve offline ingest | OPEN. RC2 paralel gerçek kabul tarihsel; A3.2 ardışık pilot engelli. | Final adayda motor repo digest/config ID/platform/binary, rule/fixture hash, gerçek çıktı ve düzgün stop/release. Golden referansı **19.259 paket, 711 Suricata, 619 Zeek, 1.330 gözlem, 16 tespit, 3 vaka**. Yeni sayım farklıysa sebep ve kabul kararı kaydedilir. |
| G4 · Persistence ve recovery | BLOCKED. Yerel Redis 4I geçişi kabul edilmiş, canlı `0012` 4K-T açık. | Yeni yedek ve ayrı restore, canlı `0012`/GIN ve katalog eşliği, restart/API/BFF. Final adayda dolu stream/PG ve gerçek ACK/replay, iki grupta sıfır lag/PEL ve iki DLQ boş, sıfır yeni kayıt/üyelik. Kurtarmada yeni yazı/payload kaynağı ve scope mutabakatı. |
| G5 · Güvenlik ve SOC | OPEN. Tarihsel RC2 ve 4M-B kanıtı var, final birleşimi ve 4N çalıştırması açık. | Aynı adayda loopback/kapalı remote ingestion, auth/session/CSRF/RBAC/sensör trust, izinli/ret testleri, kanıt ID’leri ve audit, düzeltme sonrası hedefli/nihai backend/frontend/E2E. 4N sonucu ayrı yetki ve tamamlanmış lab ile. |
| G6 · Bağımsız Windows | BLOCKED. Yetkili ikinci ortam yok. | Yeni Windows 11 PC/VM, ayrı Docker ve veri, ZIP/hash, 12 bölüm, ilk/ikinci başlangıç, motor/`0012`/R9C, SOC ve recovery. İmzalı/izlenebilir operatör kaydı ve redakte sonuçlar. |
| G7 · Kullanılabilirlik ve arıza | OPEN. Emülasyon ve kontrollü restart geçmişte var. | Fiziksel GPU/dokunma ve statik fallback, manuel ekran okuyucu, güç kaybı ölçütleri için gerçek tamamlanmış kanıt veya mevcut yayın politikasının açıkça izin verdiği yazılı karar. P1 açıkları sessizce atlanmaz. |
| G8 · Sürüm ve geri alma kararı | NO-GO. G1–G7 için kabul dosyası eksik. | Yerel P0’ların tümü kapanmış, açık P1 kararları yazılı, temiz hedef paketi ve geri dönüş tetikleri test edilmiş, önceki çalışan sürüm/manifest korunmuş ve kullanıcı açıkça GO vermiş. |

## Sürüm ayrımı

- **Yerel v1.0 çekirdeği.** Doğrulanmış aday ve temiz kurulum, offline analiz, detector/correlator, kalıcı vaka ve kanıt, Redis replay, canlı `0012` bakım kabulü, RBAC/SOC regresyonu, kullanılabilirlik ve kurtarma kararları mevcut release kapıları içinde kalır. Sonraki bir aşamada ürün kapsamını değiştirme önerisi doğarsa gerekçesi, hangi kabulün ertelendiği ve etkisi ayrı kullanıcı kararı ister.
- **Yalnız v1.1 için öneri adayı.** Yerel güvenlik/erişilebilirlik tabanını geçtikten sonra ek görsel efektler, opsiyonel lab DNS ve ilave kullanım kolaylığı iyileştirmeleri ötelenebilir. Bu faz bu işlere planlama önceliği vermedi ve erteleme kararı almadı.
- **5C ve production.** Kurumsal PKI/KMS, immutable audit, off-host backup, WAL/PITR, HA/failover, retention/on-call/soak ve hedef digest güvenliği mevcut 5C matrisinde bağlayıcı kalır. Yerel GO bu kapıları kapatmaz.

[Kalan iş kaydı](V1_REMAINING_WORK_REGISTER.md) · [Kaynak ve onay planı](V1_RESOURCE_AWARE_EXECUTION_PLAN.md) · [Bağımsız kabul](V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md) · [Recovery](../runbooks/V1_LOCAL_RECOVERY.md) · [5C matrisi](PHASE_5C_CLOSURE_GAP_MATRIX.md)

