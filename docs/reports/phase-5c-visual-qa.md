# Phase 5C — Görsel QA

Chrome/Chromium, Playwright üzerinden ayrı 13000/18000 servisleri, ayrı Next
build ve yeni Phase 5C QA hesapları kullanıldı. Fiziksel telefon,
Safari/Firefox **NOT TESTED**. Testler gerçek development servislerine bağlanmadı.

Son tam başarılı koşu: `data/phase5c/fc8ef331bd60/visual-e56a84e9/runner.log`.
6 test PASS; screenshot dizini
[`phase-5c-screens/visual-e56a84e9`](phase-5c-screens/visual-e56a84e9).
28 screenshot; önceki başarısız denemelerin dosyaları ayrı dizinde korunur ve
başarılı kabul kanıtı sayılmaz. Son metin düzeltmeleri bu koşuda doğrulandı.
Pending sayılarının açık recovery bölümünde gerçekten görünmesi ayrıca
`visual-c0054119` koşusunda 2/2 PASS ile denetlendi; altı yeni fixture görüntüsü
bu dizindedir. Aynı test ID'leri E2E toplamına yeniden eklenmedi.

| Kapsam | Sonuç / kanıt |
|---|---|
| TR ve EN; 375/768/1024/1440/1600/1920 | PASS; 12 `api-synthetic-certificate` görüntüsü, overflow=0 |
| Gerçek API sertifika expiry/heartbeat/kabul | PASS; gerçek test CA mTLS, 20 batch/220 sentetik kayıt; heartbeat ayrı stale |
| Kimlik metadata bölümü, klavye Enter | PASS; open attribute ve görünürlük |
| Reduced motion | PASS browser emülasyonu; TR/EN iki expanded görüntü |
| Expired/revoked/not-verified/unknown | PASS UI fixture; dosya adlarında `ui-fixture` |
| DB/Redis unavailable, pending summary | PASS UI fixture; gerçek servis arızası görüntüsü diye sunulmaz |
| CSP ve yatay taşma | PASS ilgili browser assertion'ları |
| Tam WCAG / ekran okuyucu / fiziksel cihaz | NOT TESTED |

`api-synthetic` gerçek backend cevabı fakat **sentetik laboratuvar verisidir**.
TLS expiration/revocation güvenliği backend socket testlerinde ayrıca doğrulanır;
UI fixture bunu ispatlamaz. Backup/worker alanları ölçülmediği için “Ölçülmedi /
Not measured” görünür; başarılı tatbikat sürekli sistem sağlığına çevrilmez.

İlk girişte özel account state yolu mevcut test aracının izin verdiği dizin
dışındaydı; 0 test çalıştı. State, eski guard gevşetilmeden korumalı ve koşuya
özel `apps/web/test-results/phase5c-*` dizinine taşındı. İkinci denemede EN
cookie/server action tamamlanmadan navigasyon yarışı görüldü (3 PASS/1 FAIL);
locale sonucunu bekleyen assertion eklendi. Bu hatalar gizlenmez.
