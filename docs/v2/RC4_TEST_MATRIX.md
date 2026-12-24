# RC4 Test Matrisi

23 Aralık 2026 · `integration/v2` · Python 3.12.16 (`.venv-agnobet`) · Docker'da yalnız bu göreve ait 1 PostgreSQL ve 3 Redis

**Son ürün kodu `5519c87`, paket kaynağı `1963c24`.** Aradaki iki commit yalnız test ve araştırma dosyası; pakete girmez. Etkilenen takımlar `1963c24` ile yeniden koştu.

## Kaynak testleri (fixture)

Toplanan = geçti + başarısız + hata + atlandı + engelli + koşmadı. Her takımda başarısız ve hata 0.

| Takım | Kaynak | Toplanan | Geçti | Atlandı | Engelli | Koşmadı |
|---|---|---:|---:|---:|---:|---:|
| Vitest (75 dosya) | `5519c87` | 977 | 977 | 0 | 0 | 0 |
| Playwright, **gerçek API** | `1963c24` | 190 | 190 | 0 | 0 | 0 |
| Windows sunucusu ve paketleme (4 parça) | `5519c87` | 999 | 980 | 19 | 0 | 0 |
| Ana API | `5519c87` | 269 | 268 | 0 | 1 | 0 |
| Ingest | `5519c87` | 401 | 399 | 0 | 0 | 2 |
| Dedektör | `5519c87` | 79 | 78 | 0 | 0 | 1 |
| Şema, korelasyon, istihbarat | `5519c87` | 185 | 181 | 2 | 0 | 2 |
| ML API | `5519c87` | 38 | 37 | 0 | 0 | 1 |
| Betikler | `5519c87` | 58 | 58 | 0 | 0 | 0 |
| Durdurma zaman çizelgesi (Node) | `5519c87` | 5 | 5 | 0 | 0 | 0 |
| Araştırma: ai, validation | `1963c24` | 342 | 342 | 0 | 0 | 0 |
| Araştırma: detection | `1963c24` | 140 | 140 | 0 | 0 | 0 |
| **Toplam** | | **3.683** | **3.655** | **21** | **1** | **6** |

- **Engelli (1):** `test_encrypted_synthetic_database_and_evidence_restore`. Test koruması pytest içinden Docker'ı yasaklıyor; aşılmadı. Aynı işin [provası](../evidence/master-04-05/restore-rehearsal.json) ayrıca geçti.
- **Koşmadı (6):** gerçek motor isteyen testler, aynı koruma. pytest bunları başarısız ve kapanış hatası yazar. Karşılığı [çevrimdışı motor denetimi](../evidence/master-04-05/engines-offline.json).
- **Atlandı (21):** 19 Windows testi, 2 harici istihbarat sağlayıcısı (dış çağrı izni yok).

## İlk koşudaki başarısızlıklar

| Test | Neden | Çözüm | Son koşu |
|---|---|---|---|
| Playwright `welcome.spec.ts` | Test, tanıtımın 3. adımı çizilmeden 4. adım düğmesine bastı. rc.3'ten beri var olan zamanlama hatası; o sırada araştırma testleri de koşuyordu | Test her adımı bekliyor (`f9e9fd7`) | 190 / 190 |
| `test_the_research_component_stands_apart` | Yeni doğrulama aracım yapay zekâ bileşenini içe aktarıyordu | Bağımlılık kaldırıldı, koruma gevşetilmedi (`1963c24`) | 133 / 133 |

Ürün hatası bulunmadı.

## RC3'te değişen testlerin incelemesi

| Değişen | Neden | Zayıflama |
|---|---|---|
| 4 araştırma testi (`8f76314`) | Gölge çıkarıcı ürüne bilinçli eklendi; yanıt gözlemi yeni alan getirdi | İki boşluk bulundu: bütün alanlarıyla sinyal karşılaştırması ve izin listesi. Yeni koruma testleriyle kapatıldı (`ac8f761`) |
| 2 Playwright testi (`b8579af`) | Yeni hesap önce tanıtımı görür | Yok |
| 3 paket sürücüsü (`555e87b`) | Aynı ekran | Yok |

## Durağan denetimler

| Denetim | Sonuç |
|---|---|
| TypeScript, ESLint, kontrast, `git diff --check` | Temiz |
| İki web derlemesi | Geçti |
| Mypy | Yeni araştırma dosyaları temiz. Depo geneli 83 eski hata, hepsi ingest testlerinde |
| Ruff, depo geneli | **Geçmiyor:** 9.149 bulgu. AI-03 öncesi 8.938, RC3 9.365 |
| Ruff, RC3'e göre fark | 182 yeni, 398 giden. Yenilerin hepsi pytest `assert` kuralı (S101); ürün kodunda yeni bulgu yok ([kanıt](../evidence/master-04-05/ruff-delta.json)) |
| Karar eşliği | 34 girdi, 2.119 sinyal, 207 alarm: fark 0 ([kanıt](../evidence/master-04-05/release-parity.json)) |

## Açılmış paketle denenenler

Kurgulanmış veri, yakalama yok. Bunlar yukarıdaki toplamda değildir.

| Kip | Sonuç |
|---|---|
| Yetki ayrımı, REST, SSE, kapanış (`smoke`) | Geçti; web sunucusu ve tarayıcı standart yetkide |
| Alarm gecikme zinciri (`synthetic`) | Geçti |
| Giriş ve tanıtım (`entry`) | 101 görüntü; taşma, kesik metin, sayfa hatası, dış istek 0. 390 px'te yedi sayfada küçük dokunma hedefi (B17; rc.3'te de aynı) |
| Ekran durumları (`states`) | 94 görüntü; taşma, kesik metin, sayfa hatası 0 |
| Ham kod taraması (`codes`) | 116 sayfa görünümü: rc.3'te 67 yer, rc.4'te 0 |
| Tablet (`tablet`), sekiz boyut, %125 ve %150 | Taşma, kesik, örtme, küçük hedef 0 |
| Durdurma (`stops`), altı durum | Geçti; yanlış "İzleme sürüyor" 0 |
| Gölge zinciri (`shadow`) | Geçti; kapalı gelir, V1 sonucu değişmedi. API p50 3,9 ms, p95 5,1 ms |
| Önceki düzeltmeler (`fixes`) | Geçti |
| Yeniden başlatma, eski alarm dosyası, rc.3 profil kopyası | Geçti; kayıtlar korundu |
| Geri dönüş rc.4 → rc.3 → rc.4 | Geçti; alarm ve hesap sayıları aynı |
| Akış sınırı ve çıkış | Oturum başına 2 akış, üçüncüsü 429; çıkışta 1 sn içinde kapandı |

Ayrıntı: [paket](../evidence/master-04-05/package.json), [ham kod](../evidence/master-04-05/raw-codes.json), [tablet](../evidence/master-04-05/tablet.json), [durdurma](../evidence/master-04-05/stops.json).

## Komutlar

```text
python -m pytest apps/<servis>/tests -p bounded        # ayrı test veritabanı ve Redis hesabıyla
pnpm --filter web e2e                                  # PW_WORKERS=3
python -m pytest deploy/professional-live | research | scripts/tests
npx vitest run · npx tsc --noEmit · npx eslint --max-warnings=0 .
node --test scripts/tests/timeline.test.cjs
python scripts/ruff_delta.py <eski ağaç> <yeni ağaç>
python -m research.detection.release_parity run f2760d1 <yeni klasör>
python -m scripts.engine_offline_check --work <yeni> --result <yeni>
python scripts/lab_session/{session,states,restart}.py …
```
