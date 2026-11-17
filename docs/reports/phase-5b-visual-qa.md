# Phase 5B — Görsel QA

17 Kasım 2026. [Makine tarafından kaydedilmiş sonuçlar](phase-5b-browser-qa.json).
Gerçek Chrome 157.0.8103.79, production Next build ve gerçek API kullanıldı.
API `development` ortamında kısıtlı lab API SQL/Redis rolleriyle çalıştı;
runtime identity kontrolü etkin kaldı. Veri ayrı test DB'sinden geldi.

| Dil | Kontrol edilen genişlikler | Yatay taşma |
|---|---|---:|
| TR | 375 / 768 / 1024 / 1440 / 1600 / 1920 px | Her birinde 0 px |
| EN | 375 / 768 / 1024 / 1440 / 1600 / 1920 px | Her birinde 0 px |

12 viewport kontrolü, toplam 23 PNG, sıfır page error ve sıfır CSP violation
kaydedildi. Klavye odağı ve reduced-motion kontrolü geçti. Mevcut application
shell, Orbital ve landing tasarımı korunur; CSP gevşetilmedi.

375 px TR ve 1600 px EN tam sayfa görüntüleri ayrıca elle incelendi: kartlar,
credential fingerprint satırları, UTC zamanları ve yönetim işlemleri ekran
genişliğine sığar. Mobil düzen tek sütundur; çok sayıda küçük kontrol eklenmez.
Mevcut sabit application header tam sayfa ekran görüntüsünde sayfa ortasında
görünebilir; bu ekran yakalama/scroll konumudur. Gerçek viewport taşma kontrolü
ayrıca yapılmıştır. Tam erişilebilirlik/ekran okuyucu sertifikasyonu yapılmadı.

## Kanıtlar

- [TR 375 px — doğrulanmış sentetik sensör](phase-5b-screens/tr-375-authenticated-synthetic.png)
- [EN 1600 px — doğrulanmış sentetik sensör](phase-5b-screens/en-1600-authenticated-synthetic.png)
- [TR 1920 px](phase-5b-screens/tr-1920-authenticated-synthetic.png)
- [EN 768 px](phase-5b-screens/en-768-authenticated-synthetic.png)
- [Mobil envanter](phase-5b-screens/tr-375-inventory.png)
- [Klavye ve reduced motion](phase-5b-screens/en-375-reduced-motion-keyboard.png)
- [Gerçek eski heartbeat](phase-5b-screens/en-375-real-stale-heartbeat.png)
- [Gerçek rotation hazırlığı](phase-5b-screens/tr-375-real-rotation-pending.png)
- [Gerçek rotation onayı](phase-5b-screens/tr-375-real-rotation-approved.png)
- [Gerçek credential iptali](phase-5b-screens/tr-375-real-revoked-credential.png)
- [Hata arayüzü — intercepted fixture](phase-5b-screens/en-375-operations-error-ui-fixture.png)
- [Boş envanter — intercepted fixture](phase-5b-screens/en-375-empty-inventory-ui-fixture.png)

Diğer genişliklerin dosyaları aynı klasörde ve JSON listesindedir. İlk 21
görüntüde gerçek lab API kayıtları/işlemleri vardır. Son iki error/empty görüntüsü
bilerek intercept edilmiş UI fixture'ıdır; gerçek kesinti veya boş DB kanıtı
olarak sunulmaz. API bağlantısı, kayıt aktifliği, doğrulanmış heartbeat, son
kalıcı batch kabulü ve tarihsel PCAP zamanı ayrı gösterilir. Sensörün kendi
TCP bağlantısının kesintisiz açık olduğu iddia edilmez.

Yeni sertifika parmak izi hazırlama/onay ve iptal UI üzerinden gerçek ADMIN
endpoint'lerine yapıldı. Yeni sertifikayla rotation'ın tamamlanması, eski TLS
bağlantısının reddi ve ANALYST kapsamı backend testleriyle de doğrulandı.
Envanter/operasyon/audit RBAC değişmedi. Sırlar UI'ye gönderilmedi.

Görsel QA sonrası E2E ilk başlangıcı, QA development reloader alt sürecinin
8000 portunu tutması nedeniyle testlerden önce durdu. Yalnız bu çalışmanın
doğrulanmış alt süreci durduruldu; QA runner doğrudan, reload'suz Uvicorn'a
geçirildi. Bu düzeltme uygulama güvenlik ayarlarını değiştirmez.

Tekrar üretim: `uv run python -m scripts.phase5b_browser_run`.
Korumalı lab API profili ve `phase5b_lab_audit` durum dosyası gerekir.
Komut yalnız kendi başlattığı API/Next süreçlerini yönetir.

Son geniş Chrome regression koşusu: **171 PASS / 0 FAIL / 0 SKIP**, 214,308 s.
Eksik SOC fixture ve kopyalama sequence sorunu önceki koşularda hata verdi;
ayrıntı ve düzeltmeler teknik raporda korunmuştur. UI test assertion'ları
gevşetilmedi. Backend migration/TLS son hedefli kontrolü ayrıca 22/22 geçti.
