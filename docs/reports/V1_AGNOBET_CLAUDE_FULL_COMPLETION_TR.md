# AğNöbet v1 — Claude CLI Tam Sahiplik ve Ürün Tamamlama Raporu

Tarih: 8 Aralık 2026
Kapsam: frontend, Windows yerel backend/API, SOC motoru, AI shadow zinciri, testler, Windows paketleme
Kısıtlar: commit/push yapılmadı. Yeni canlı Wi-Fi yakalaması, ağ saldırısı ya da flood üretilmedi. Suricata/Zeek üretim motorları zorlanmadı. Kota, guest kimliği, AFET360 ve RAM engelleri kaldırılmadı. Docker, PostgreSQL, Redis ve sistem ayarlarına dokunulmadı. Mevcut ZIP'ler, korunan 8 model, PortScan/CTU-13 araştırma modelleri, DDoS dedektörü ve önceki kabul kanıtları değiştirilmedi. Yeni araştırma başlatılmadı, veri indirilmedi.

## İki Ayrı Kabul Kapısı

| Kapı | Sonuç | Gerekçe |
| --- | --- | --- |
| `PRODUCT_FUNCTIONAL_COMPLETION` | **PASS (desteklenen ürün kapsamı)** | Bütün SOC modülleri gerçek yerel API ile, yeni temiz çıkarılmış Windows paketinde uçtan uca doğrulandı. |
| `PRODUCTION_IDS_READINESS` | **BLOCKED** | Canlı Suricata/Zeek üretim motorları; disk byte/inode kotası, guest kimliği, AFET360 izolasyonu ve RAM kapısı; bağımsız çok ağlı doğrulama ve uzun benign Wi-Fi örneklemi hâlâ eksik. Bu yüzden paket adında "FINAL" yoktur. |

---

## 1. Backend Düzeltmeleri

### P1 — Sensör güncelleme tutarlılığı (`deploy/professional-live/soc_engine.py`)

- **Tek doğrulayıcı.** Yeni `_sensor_fields(body, partial)` yan etkisiz çalışır. Oluşturma ve güncelleme aynı kuralları kullanır:
  - ad: `NAME_RE`
  - sürümler: `VERSION_RE`
  - açıklama: en fazla 500 karakter
  - `hostname`: `HOST_RE`, aksi hâlde `invalid_hostname`
  - `network_scope`: katı CIDR, normalize edilir; aksi hâlde `invalid_network_scope`
  - `enabled` / `analyst_visible`: bool olmalı
- **Önce doğrula, sonra yaz.** `sensor_patch` sırası:
  1. `expected_updated_at` zorunludur; yoksa `422 invalid_input`.
  2. Bilinmeyen alan → `422`. Boş değişiklik → `422 no_changes`.
  3. Sensör yoksa `404`.
  4. Sürüm eskiyse `409 sensor_changed`.
  5. Ad çakışırsa (büyük/küçük harf duyarsız) `409 sensor_exists`.
  6. Kaydın kopyası üzerinde değişiklik yapılır, kayıt tek adımda değiştirilir ve diske yazılır. `OSError` olursa geri alınır.
  7. `updated_at` mikro saniye çözünürlüğünde kesin artar.
- **Hata kodları ana API ile hizalandı.** Eskimiş sürüm iki API'de de `sensor_changed`. Frontend'de `isStaleSensorUpdate()` yalnız `sensor_changed`'i "değişti" sayar. `sensor_exists`/`sensor_conflict` ad çakışması olarak gösterilir.

### P2 — DDoS uzun replay veri sözleşmesi

- Yeni `prepare_ddos_extended.py`, doğrulanmış kaynak `target-windows.json`'dan (SHA-256 `d3139f50…`) yalnız mevcut alanları kopyalar ve kanonik JSON yazar.
  - Bu kaynak, `cicids2017_target_windows.run()` ile doğrulanmış PCAP'lerden, tam çerçeve ile 128 bayt arasında eşitlik denetimiyle üretilmiştir.
- Çıktı deterministiktir: iki bağımsız üretim aynı SHA-256'yı verdi (`92d8453a…`).
- `showcase.py` artık eksik ya da kayıplı pencereyi `replay_manifest` hatasıyla reddeder. Bir pencere ancak 11 alanın hepsi, tam sayı tipler, protokol toplamı = paket ve bool sınır bayrakları sağlanırsa kabul edilir.

### P3 — İstemci kopması (`deploy/professional-live/server.py`)

- `ConnectionAbortedError`, `ConnectionResetError` ve `BrokenPipeError` normal kopma sayılır:
  - Yanıt yazılırken kopma olursa ikinci yanıt yazılmaz ve bağlantı kapatılır.
  - `handle_error` traceback basmaz, `client_disconnects` sayacını artırır.
- Diğer hatalar (ör. `RuntimeError`) yutulmaz; traceback korunur.

### Paketleme

`build.py`'ye doğrulamalı `--archive-name` eklendi. Ad `Agnobet-<etiket>-Windows.zip` biçiminde olmalıdır ve "final" içeren adlar reddedilir. ZIP `x` kipinde açılır, bu yüzden var olan dosyanın üzerine yazılamaz.

## 2. DDoS Skorunun Kesin Açıklaması (5.6976 → 5.7293)

**Skor formülü** (`ddos_relative_window.py`):

`statistical_rule_score = 0.5·max(0, log_pps_ratio) + 0.3·tup_term + 0.2·log1p(pps_over_p90) + 0.5·proto_drift`

**Kök neden.** Önceki paket girdisi `cicids2017-distrinet-20261207/target-window-observations.json`'dan (SHA-256 `1f36e96e…`) türetilmişti.
- Bu dosyada `protocol_packets` alanı yok, ayrıca eski alan adları kullanılıyor (`incomplete_headers`, `visible_sources`).
- Protokol dağılımı bulunmadığı için baseline TCP oranı `tcpMean = 0` oldu. Gerçek değer `0.9683`.
- Bu yüzden zirve penceredeki `proto_drift` terimi 0.0634 eksik hesaplandı. Skora etkisi 0.5 × 0.0634 = **0.0317**, yani 5.6976 + 0.0317 = **5.7293**.

**Kanıt.**
- Kanonik kaynak `cicids2017-specialists-20261207/target-windows.json`, ortak alanlarda eski dosyayla 81 pencerenin tamamında birebir aynı (0 uyuşmazlık).
- Tek fark, eksik olan `protocol_packets`, `incomplete_transport_headers`, `flow_limit_hit` ve `source_limit_hit` alanlarının bu kaynakta gerçek değerlerle bulunması.
- Kurban 192.168.10.50, sıralı CICIDS2017 kapsamında `target-10`. Replay'de `target-1` olarak maskelenir.

**Seçim.**
- Isınma: "Friday reference context" bağlamının ilk 12 penceresi.
- Değerlendirme: "Friday DDoS scenario context" bağlamının 69 penceresinin tamamı.
- Toplam 207.738 paket.

**Ham PCAP'ler.** Ham Friday PCAP'leri artık diskte yok. Bu nedenle yetkili kaynak, doğrulanmış türetilmiş artefakttır. Hiçbir alan uydurulmadı.

**Dedektörden yeniden hesaplanan sonuç** (API'de sabit değer yoktur):

| Ölçüt | Değer |
| --- | --- |
| Isınma | 12 |
| Değerlendirilen pencere | 69 |
| Aday | 64 |
| maxScore | 5.7293 |
| Eşik | 3.1596 |
| Alarm | 0 |
| Olay | 0 |
| Mod | `shadowMode: true` |

Aynı değerleri `test_ddos_extended_lineage.py` ve temiz paket kabulü (`acceptance.cjs`) doğruluyor.

**Değişen hash'ler.** Pencere SHA-256 kanıtları değişti, çünkü pencere hash'i `protocol_packets` alanını da kapsıyor.

## 3. Frontend Düzeltmeleri

- **`sensors.ts` / `sensor-form.tsx` / `sensors-view.tsx`:**
  - Eskimiş sürüm `isStaleSensorUpdate` ile tek yerden algılanır.
  - Ad çakışması ayrı bir mesajla gösterilir: "Bu adla kayıtlı bir sensör zaten var".
- **`ddos-shadow-card.tsx`:**
  - Boş `protocol_packets` hücresi uydurma değer yerine `—` ve açıklama gösterir.
  - Hedef pencere özetinde satır sayısı görünür.
- **`intel-tr.ts` / `intel-en.ts`:** Windows profilinde desteklenmeyen CLI yenileme ipucu gizlenir; yerine dürüst "desteklenmiyor" metni gösterilir.
- **375 px Model Lab geçici taşması** araştırıldı.
  - Görülme koşulu: yalnızca viewport 1280 px'ten 375 px'e emüle edildikten yaklaşık 167 ms sonraki tek bir 50 ms örnekte (4 denemenin 2'sinde).
  - Görülmediği durumlar: 375 px'te doğrudan yükleme, dil değişimi ve sabit durum. Son taramada 30 sayfa/viewport ölçümünün tamamında taşma 0.
  - Başlık yalnız CSS breakpoint'leri kullanıyor. JS ile çalışan tek resize dinleyicisi menüyü kapatıyor ve yerleşimi etkilemiyor.
  - Sonuç: kalıcı bir yerleşim hatası yok; bu, emülasyon sırasındaki tek karelik yeniden yerleşimdir. Tasarım bu yüzden değiştirilmedi.

## 4. SOC Modül Kabulü (temiz çıkarılmış paket, izole profil)

| Modül | Sonuç | Kanıt |
| --- | --- | --- |
| Genel Bakış | PASS | 861 gözlem, gerçek boşta canlı durumu |
| Canlı | PASS (pasif) | NET-01/06/07/10. Yeni yakalama başlatılmadı. |
| Telemetri | PASS | Filtre, cursor, olay detayı, SHA-256 |
| Tespitler | PASS | Filtreler, sinyal → kanıt → olay bağlantısı |
| Olaylar / Olay Detayı | PASS | Durum, idempotent not, zaman çizelgesi, disposition, severity, 409 kurtarma |
| Kanıt | PASS | Olay kanıt zinciri, PCAP hash kopyalama |
| Model Lab | PASS | PortScan 55/71, uzun DDoS 5.7293, TR/EN, mobil |
| Sensörler | PASS | Oluşturma, düzenleme, `sensor_changed`, atomik 422'ler, `sensor_exists`, analist salt okunur |
| Kullanıcılar / Denetim | PASS | Oluşturma, rol değişimi, filtre, analist 403 |
| Yörünge | PASS | 500 gözlem, 14 düğüm / 160 kenar, `geography: unavailable`, DEMO'da 0 host, WebGL |
| İstihbarat / ML Sağlığı | PASS | Salt okunur boş durumlar, desteklenmeyen kontrol yok |

**IDS kayıtları.** Paketteki 861 kaydın 861'i `origin: lab_simulation`, `is_synthetic: true`. Canlı tespit gibi gösterilmiyor.

**AI kapsamı.** Korunan modeller değişmedi. Doğrulanmamış hiçbir model alarma bağlanmadı; alarm ve olay sayısı 0.

## 5. Test Sonuçları

| Test | Sonuç |
| --- | --- |
| `pytest` (`deploy/professional-live`, sensör tutarlılığı, istemci kopması ve DDoS soy ağacı dahil) | 66/66 PASS |
| `tsc --noEmit` | PASS |
| ESLint (değişen alanlar) | PASS |
| Vitest (tümü) | 581/581 PASS |
| `next build` (Windows standalone, `.next-phase5c-c1a0de120812`) | PASS |
| Temiz çıkarım launcher E2E (`acceptance.cjs`) | 32/32 PASS, `pageErrors: []`, `external: []` |
| Paketlenmiş node/server.js + backend ile 10 SOC senaryosu (RBAC, CSRF/Origin, olay, sensör atomikliği, kullanıcı/denetim, uzun replay TR/EN/mobil, Yörünge WebGL, ML/istihbarat, 3 viewport × 10 ekran) | 10/10 PASS |
| Paketlenmiş model işçisi zaman aşımı + soğuk kurtarma | PASS |
| Artık süreç / dinlenen port (47631/47632) | 0 / 0 |

Kanıtlar:
- `docs/evidence/claude-full-completion/` — 20 ekran görüntüsü, `qa-result.json`, `windows-acceptance.json`
- `…\windows-claude-full-soc-20261208\qa\`

Kimlik bilgileri kanıtlara yazılmadı.

## 6. Paket Yolu ve SHA-256

- **ZIP:** `C:\Users\Erdem\AppData\Local\AgNobet\professional-soc-live\windows-claude-full-soc-20261208\delivery\Agnobet-SOC-Functional-Showcase-v1.1-Windows.zip`
- **SHA-256:** `b4d5548a61e498adb03720451f9defeecc6fabfbafef4a29a22522bfd5cd06e5`
- **Boyut:** 106.050.476 bayt
- **İçerik:** 3.407 dosya + `WINDOWS_LIVE_MANIFEST.json` (açılmış 288.806.551 bayt)
- **Paketteki bileşenler:**
  - güncel frontend
  - düzeltilmiş backend
  - pin'li modeller
  - gerçek uzun replay (`92d8453a…`)
  - SOC motoru, sensörler, kanıt zinciri, Yörünge
  - güvenli başlatıcı, belgeler
  - gömülü Python 3.12.10 ve Node

## 7. Temiz Çıkarım Kabulü

- ZIP, `…\extracted` klasörüne açıldı ve her dosya manifest SHA-256'sıyla eşleşti.
- Uygulama, paketin kendi `python\python.exe` ve `node\node.exe`'si ile çalıştırıldı:
  - repo `.venv`'i kullanılmadı
  - repo `node_modules`'ü kullanılmadı
  - sistem Python'u kullanılmadı
- Her çalıştırmada yeni ve izole bir profil kullanıldı.
- Kapanıştan sonra paketten süreç ve açık port kalmadı.
- Bu çalışmanın 4 QA profili (`agnobet-shadow-qa-*`) silindi. Sahipliği kesin doğrulanamayan önceki profillere dokunulmadı.

## 8. Profesör Demo Senaryosu (10–15 dk)

1. **(1 dk)** `Agnobet-Professional-SOC.cmd` başlatılır ve admin girişi yapılır. Yalnız 127.0.0.1 üzerinde çalıştığı ve dış istek olmadığı belirtilir.
2. **(2 dk) Genel Bakış → Telemetri.** 861 doğrulanmış çevrimdışı Suricata/Zeek kaydı ve `lab_simulation` etiketi gösterilir. Bir olayın SHA-256 detayı açılır.
3. **(2 dk) Tespitler → Olay.** Sinyalden kanıt zincirine gidilir (PCAP → sensör → gözlem → sinyal → olay). Olay atanır, not eklenir, durum değiştirilir. Eski sürümle 409 kurtarması gösterilir.
4. **(3 dk) Model Lab.**
   - PortScan replay: 55/71, FPR %0.
   - Uzun DDoS replay: 12 ısınma → 69 pencere → 64 gölge aday, maxScore 5.7293 > eşik 3.1596, ama **0 alarm / 0 olay** (shadow mode).
   - 5.6976 → 5.7293 farkı açıklanır: eksik `protocol_packets` nedeniyle `proto_drift` terimi 0.0317 eksikti.
5. **(2 dk) Yörünge.** 500 gözlem, 14 düğüm / 160 kenar. `geography: unavailable`; sahte harita noktası olmadığı vurgulanır.
6. **(2 dk) Sensörler.** Geçersiz CIDR ile ad değişikliği 422 döner ve ad korunur. Yinelenen ad 409 `sensor_exists` döner. Analist hesabıyla salt okunur görünüm gösterilir.
7. **(1 dk) Denetim günlüğü.** Bütün işlemler görünür. TR/EN dil değişimi ve mobil görünüm gösterilir.
8. **(1 dk) Kapanış.** Üretim IDS kapısının neden BLOCKED olduğu anlatılır (Bölüm 9).

## 9. Kalan Üretim IDS Koşulları

1. Canlı Docker/WSL Suricata 8 ve Zeek 9 motorlarının sert disk byte/inode kotası, bağımsız guest kimliği ve AFET360 ağ izolasyonu ile çalıştırılması (`REAL_QUOTA_ACCEPTED`, `RUNTIME_PILOT_ALLOWED`, `LAB_START_ALLOWED` = FALSE).
2. 6 GiB RAM kaynak kapısının karşılanması.
3. Canlı DDoS alarmı için kullanıcı onaylı ve en az 300 pencerelik yeni benign Wi-Fi örneklemi ile bağımsız çok ağlı eşik doğrulaması.
4. Botnet modelleri için çapraz ağ genellemesi. CTU-13 → 2018 başarısız (AUC 0,4707); bu model canlıya bağlanmaz.
5. Uzak mTLS sensörlerinin gerçek ağda pilotu.

## 10. PASS / FAIL / BLOCKED / NOT RUN Tablosu

| Madde | Durum |
| --- | --- |
| P1 sensör tutarlılığı (birim + gerçek HTTP + yeniden başlatma) | PASS |
| P2 DDoS deterministik soy ağacı ve 5.7293 yeniden hesaplama | PASS |
| P3 istemci kopması | PASS |
| Frontend tsc / ESLint / Vitest / build | PASS |
| SOC modülleri (temiz paket) | PASS |
| RBAC / CSRF / Origin / oturum / yönetici hakları | PASS |
| Atomiklik / kanıt bütünlüğü / model hash / güvenli kapanış / işçi kurtarma / artık süreç | PASS |
| 375 px taşma | PASS (sabit durumda yok; tek karelik geçiş, belgelendi) |
| Yeni Windows paketi + SHA-256 + temiz çıkarım | PASS |
| `PRODUCT_FUNCTIONAL_COMPLETION` | PASS |
| `PRODUCTION_IDS_READINESS` | BLOCKED |
| Canlı Suricata/Zeek üretim motoru | BLOCKED |
| Yeni canlı Wi-Fi yakalaması | NOT RUN (talimat gereği) |
| Gerçek saldırı/flood testi | NOT RUN (talimat gereği) |
| Ham Friday PCAP'ten yeniden pencere üretimi | NOT RUN (ham PCAP diskte yok; doğrulanmış türetilmiş artefakt kullanıldı) |
