# MASTER AI-03 → RC3 · İlerleme

23 Aralık 2026 · Dal `integration/v2` · Başlangıç `5f379a56d79e90c343a3979889091376c5403a50` (doğrulandı)

Görev dosyası Git'e eklenmez. Son SHA burada değil, teslim mesajında yazar.

## İzinler (kullanıcının görev mesajı)

| İzin | Verilen | Fiilen yapılan |
|---|---|---|
| DOCKER | EVET | Ayrı PostgreSQL ve Redis, geri yükleme provası; hepsi kaldırıldı |
| IDS_OFFLINE | EVET | Sentetik kayıtla Suricata ve Zeek |
| RESTORE | EVET | Sentetik prova |
| TRAIN_LOCAL | EVET | Bir kayıtlı koşu |
| LAB_NORMAL_3 | EVET, en fazla 3 başlatma | 3 / 3, bitti |

Kapsam dışı: fiziksel yakalama, saldırı senaryosu, DETECT-02B koşuları, indirme, operasyonel model aktivasyonu, üretim onayı, push ve merge.

## Başlangıç denetimi

| Kontrol | Sonuç |
|---|---|
| Dal, HEAD, çalışma ağacı | Beklenen; yalnız görev dosyası izlenmiyor |
| rc.2 ZIP `6f7188c6…910d7f` | Eşleşti |
| Python | `.venv-agnobet`, 3.12.16 |
| Boş disk | 28 GiB |

## Bölümler

| # | Bölüm | Durum |
|---|---|---|
| 02 | Kaynak doğrulama | Tamam |
| 03 | LIVE-04A regresyonu, DETECT-03B | Tamam |
| 04 | ENGINE-01, RECOVERY-01, 13 sınıf | Tamam |
| 05 | UI-03 | Tamam; görsel kabul kullanıcıda |
| 06 | AI-02B | Tamam; iki model de elendi |
| 07 | AI-02C | Protokol hazır; bağımsız veri yok |
| 08 | AI-PERFORMANCE | Tamam (çevrimdışı) |
| 09 | AI-03A/B gölge yolu | Tamam; kapalı gelir |
| 10 | AI-03C/D API, arayüz, uçtan uca | Tamam; görsel kabul kullanıcıda |
| 11 | Tam test, RC3 paketi | Tamam |
| 12 | Normal loopback kabulü | **PASS**, 3 / 3 |
| 13 | Teslim belgeleri | Tamam |

### 03 · LIVE-04A regresyonu ve DETECT-03B

- **Hedef:** LIVE-04A düzeltmelerini korumak, yanıt gözlemini karara girmeden eklemek.
- **Yollar:** `reply_observation.py`, `live_ids.py`, `live_alerts.py`, `build.py`, `test_detect03b.py`, `test_live04a.py`, `research/detection/reply_parity.py`, web `reply-facts`, `stop-paths.test.tsx`.
- **Komut:** Windows takımı 4 parçada `pytest`; `python -m research.detection.reply_parity decisions|cost|summary`.
- **Sonuç:** Windows 938 geçti, 19 atlandı. 10 girdi ve 23 kurulmuş girdide karar farkı yok. Maliyet paket başına yaklaşık %3–4.
- **Engel:** Yok. B14 **UNRESOLVED** kalır.
- **Sonraki:** UI-03. Ayrıntı: [DETECT_03B_REPORT](DETECT_03B_REPORT.md).

### 05 · UI-03

- **Hedef:** Giriş, tanıtım ve eski arayüz kalıntıları.
- **Yollar:** `apps/web/src/{app,components,i18n,lib}`, `server.py` ve `auth_routes.py` (`first_login`), `launch.py`, `scripts/lab_session/entry.cjs`.
- **Sonuç:** Vitest 926 geçti; ürün sunucusunda tarayıcı denetimi temiz. Playwright takımı 11. bölümde.
- **Not:** `ff9e966` kaydına silinen eski çizim dosyası da girdi. O kayıtta web tek başına derlenmez; UI-03 kaydı bunu giderir.
- **Sonraki:** AI-03. Ayrıntı: [UI_03_AUDIT](UI_03_AUDIT.md).

### 04 · ENGINE-01, RECOVERY-01, 13 sınıf

- **Hedef:** Motorların gerçek durumunu ve geri yüklemeyi denemek.
- **Yollar:** `scripts/v1_local_rehearsal.py` (denetim zinciri, kanıt dosyası, ret testleri eklendi).
- **Komut:** PowerShell'den `python -m scripts.v1_local_rehearsal --result <yeni dosya>`; Windows'ta `ids_engines.analyze_offline`.
- **Sonuç:** Prova iki kez geçti. Suricata ve Zeek dosyadan çalıştı, 1.330 olay API'ye ulaştı.
- **Engel:** pytest içindeki şifreli geri yükleme testi BLOCKED; koruma Docker'ı yasaklıyor.
- Ayrıntı: [ENGINE_01](ENGINE_01_REPORT.md), [RECOVERY_01](RECOVERY_01_REPORT.md), [matris](DETECTION_COVERAGE_MATRIX_RC3.md).

### 06, 07 · AI-02B ve AI-02C

- **Komut:** `python -m research.ai.train2 check|freeze|run`; `python -m research.ai.v1on2018`.
- **Sonuç:** Kayıtlı koşu 1,9 dakika sürdü. İki aile de 2. kuralla elendi. Koşu **tekrarlanmamalı**; kod ikinci koşuyu reddeder.
- **Engel:** Normal cihaz çeşitliliği ve bağımsız etiket yok.
- Ayrıntı: [eğitim](AI_02B_TRAINING_REPORT.md), [doğrulama](AI_02C_VALIDATION_REPORT.md).

### 08, 09, 10 · AI-03

- **Yollar:** `deploy/professional-live/ai_shadow*.py`, `capture.py`, `server.py`, `build.py`; `apps/web/src/components/ml/shadow-panel.tsx`; `apps/api/src/agnobet_api/ml.py`; `research/ai/bench3.py`.
- **Komut:** `python -m research.ai.bench3 parity|real|speed`; `scripts/lab_session/states.py <paket> <profil> <klasör> shadow`.
- **Sonuç:** Windows takımı 977 geçti, 19 atlandı. Tarayıcı zinciri temiz. Gerçek tablolarla 13.663 pencere eş.
- **Sonraki:** 11. bölüm, tam test ve RC3. Ayrıntı: [AI_03](AI_03_SHADOW_REPORT.md).

### 11 · Tam test ve RC3

- **Yollar:** `apps/web/package.json`, `apps/web/e2e/{auth,telemetry}.spec.ts`, `research/{ai,detection}/tests`, `research/detection/capacity_compare.py`, `scripts/lab_session/*.cjs`.
- **Sonuç:** Takımlar geçti; 1 engelli, 6 motor testi koşmadı. Paket kaynağı `b8579af`, duman testi geçti.
- Ayrıntı: [matris](RC3_TEST_MATRIX.md), [sürüm notları](RC3_RELEASE_NOTES.md).

### 12 · Normal loopback

- **Sonuç:** Kullanıcı Docker Desktop'ı kapattı. 2 koşu tamamlandı, 1 arayüzden iptal edildi; alarm 0. Yeni bulgular: B15, B16.
- **Sonraki:** Kullanıcının görsel kabulü. Ayrıntı: [kabul](RC3_ACCEPTANCE_REPORT.md).
