# RC1 · Kalan Testler

> **Güncelleme:** D1–D7 koştu ve geçti; şifreli geri yükleme hâlâ engelli, D8 koşulmadı. [Test matrisi](RC1_FULL_TEST_MATRIX.md). Aşağısı o koşudan önceki listedir.

22 Aralık 2026 · Docker kapalıydı ve başlatılmadı. Aşağıdakiler rc.1 kodu (`b7b7af7`) ile **koşmadı**.

## 1. Docker açılınca

Sıra önerilen sıradır. Geçici, etiketli PostgreSQL 17.12 ve Redis 8.2 kapsayıcıları kullanılır; yalnız 127.0.0.1. Geliştirme veritabanlarına dokunulmaz, `prune` çalıştırılmaz.

| # | Test | Sayı | Komut | Önceki sonuç |
|---|---|---:|---|---|
| D1 | Göçler | — | `alembic -c apps/api/alembic.ini upgrade head` | Geçti |
| D2 | API entegrasyonu | 182 | `pytest apps/api/tests -m integration` | API'nin tamamı: 268 geçti, 1 engellendi |
| D3 | Veri alma | 47 | `pytest apps/ingest/tests -m integration` | Son görevlerde koşmadı |
| D4 | Dedektör ve ilişkilendirme işçileri | 26 | `pytest apps/detector/tests apps/correlator/tests -m integration` | Son görevlerde koşmadı |
| D5 | Tehdit istihbaratı ve ML servisi | 15 | `pytest apps/intel/tests apps/ml/tests -m integration` | Son görevlerde koşmadı |
| D6 | Tarayıcı E2E, 13 dosya | 187 | `pnpm --filter web e2e` | 187/187, **eski arayüzle** |
| D7 | Raporlama ve veritabanı betikleri | — | `pytest scripts/test_phase5c_reporting.py scripts/test_phase5cr_database.py` | CI adımı |
| D8 | Suricata ve Zeek kapsayıcı testleri | 7 | `pytest -m engines` | Ayrı karar: gerçek motor görüntüleri gerekir |

D2–D5 toplamı 270 testtir.

**En önemlisi D6.** Arayüz bu sürümde değişti. E2E dosyaları tarandı; değişen metin veya öğelere açık bir bağlılık görülmedi, ama bu testin yerine geçmez. E2E, Windows derlemesini değil standart web derlemesini dener.

**Kaynak:** önceki koşularda kapsayıcılar en çok yaklaşık 1 GiB bellek sınırıyla çalıştı. Laboratuvar koşusuyla aynı anda yapılmamalı.

## 2. Docker açık olsa da engelli

| Test | Neden |
|---|---|
| `test_encrypted_synthetic_database_and_evidence_restore` (D2 içinde) | Testin kendisi Docker başlatmak istiyor; depo koruması engelliyor. Koruma aşılmayacak. Desteklenen bir yol ayrıca kararlaştırılmalı |

## 3. Docker ile ilgisi olmayan eksikler

| Konu | Gereken |
|---|---|
| Dış istihbarat sağlayıcıları (2 test) | İnternet ve anahtar; ayrı onay |
| Isınmanın bitişi, fiziksel ağ | [LIVE-03](LIVE_03_READINESS.md) |
| Kapasite kaybı ve alarmlı ekranların çalışan uygulamada görülmesi | Ayrı onay; normal trafikte oluşmaz |
| Gerçek telefon, tablet, Firefox, Safari, ekran okuyucu | Kullanıcı cihazları |
| Bağımlılık ve imaj güvenlik taraması | İnternet erişimi; CI'da tanımlı |

## Onay

Bu listeyi çalıştırmak için Docker Desktop'ın kullanıcı tarafından açılması ve D1–D7 için onay yeterlidir.
