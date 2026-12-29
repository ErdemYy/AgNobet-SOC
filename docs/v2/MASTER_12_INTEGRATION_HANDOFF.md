# MASTER-12 · Entegrasyon notu

27 Aralık 2026 · Dal `master-12/device-inventory`, başlangıcı `36543c5`. MASTER-12 ve [MASTER-12B](MASTER_12B_REPORT.md) birlikte. Yerel commit; gönderilmedi, birleştirilmedi, etiketlenmedi, paketlenmedi.

## MASTER-14 ile ortak dosyalar

`master-14/bc-shadow` dalının `0eec4c0` commit'i ile karşılaştırıldı. O klasörde henüz commit edilmemiş değişiklikler buna dahil değildir.

| Dosya | MASTER-14 | MASTER-12 | Çözüm |
|---|---|---|---|
| `deploy/professional-live/server.py` | `ai_research`, `ON_THE_PC` satırı, iki rota | `device_memory`, `DEVICES`, `ON_THE_PC` satırı, `/network/devices` rotaları, 64 KB gövde sınırı. 12B: `network_watch`, `device_kinds`, `Inventory(...)` için üç yeni argüman, `inventory_step`, envanter cevabında `environment`, `/network/devices/network` | İkisi de kalır. `ON_THE_PC` hem `/ml/shadow/research/start` hem `DEVICES + "/settings"` ve `DEVICES + "/forget"` içermeli |
| `deploy/professional-live/build.py` | `RUNTIME_MODULES` içine `ai_research.py` | `device_memory.py`, `router_clients.py`, `network_watch.py`, `device_kinds.py` | Hepsi kalır |

`capture.py` yalnız MASTER-14'te değişti. `device_kinds.services` onun akış tablosunu (`capture.flows`) okur; MASTER-14 bu tabloyu değiştirmiyor. İleride değişirse `test_only_answered_connections_to_a_plain_port_count` ve bu işlev birlikte güncellenmeli.

`conftest.py` artık testlerde bu bilgisayarın bağdaştırıcılarının, yazıcılarının ve üretici listesinin okunmasını engeller; birleştirmede kalmalı.

Sonradan çakışabilecekler: `apps/web/src/app/akis.css` (yalnız "Devices" bölümü), `components/shell/icons.tsx`, `topbar-tools.tsx`, `app-navigation.tsx`.

`PROJECT_STATE.md`, `HANDOFF.md` ve `TASKS.md` bilerek değiştirilmedi; birleştiren kişi güncellemeli. Yapay zekâ, araştırma, gölge analiz, eğitim verisi ve yakalama dosyalarına dokunulmadı.

## Adımlar (trafik kaydı bittikten ve MASTER-14 commit edildikten sonra)

1. Temiz bir çalışma kopyasında MASTER-14 dalını, sonra bu dalı birleştirin.
2. Çakışmaları yukarıdaki gibi çözün.
3. `test_network_environments`, `test_network_inventory`, `test_device_memory`, `test_tablet_link`, `test_ai_shadow_runtime`, `test_build_runtime_modules` testlerini çalıştırın. Özellikle tablet hem araştırma başlatmada hem hafıza silmede 403 almalı.
4. [Kayıttan sonraya kalan](MASTER_12_TEST_REPORT.md#kayıttan-sonraya-kalanlar) testleri çalıştırın.
5. `graphify update .`
6. Sürüm numarası, paket ve APK ayrı bir karardır.

## Geri alma

Hafıza varsayılan kapalıdır. Bu dal geri alınırsa profilde yalnız `device-memory.json` ve `device-memory.key` kalabilir; MASTER-12 öncesi sürüm bunları okumaz, elle silinebilir. 12B, MASTER-12'nin dosyasını okur; tersi denenmedi, bu yüzden 12B'den MASTER-12'ye dönülürse dosyayı önce yedekleyin.

## Sözleşme değişiklikleri

- `agnobet.inventory.v1` yalnız eklendi: `counts`, `addressChanged`, `thisComputer.inClientList`. 12B: `environment`, `onlyGateway`, satırlarda `maker` ve `classification`. Arayüz bunlar yokken de çalışır.
- Yeni: `agnobet.devices.v1`, `agnobet-router-reply-v1`. 12B `agnobet.devices.v1` cevabına `networks`, `events`, `kindConfidence` ve `policy.keepEventsDays` ekledi; arayüz bunları **zorunlu** sayar, yani sunucu ve arayüz birlikte paketlenmeli.
- `agnobet-client-list-v1` satırında isteğe bağlı `deviceKind`.
- Yeni tablet uygulaması eski sunucuyla, eski uygulama yeni sunucuyla aynı bağlantı kurallarını kullanır.
