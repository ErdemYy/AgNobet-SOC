# RC3 Test Matrisi

23 Aralık 2026 · `integration/v2` · Python 3.12.16 (`.venv-agnobet`) · Docker'da yalnız bu göreve ait 1 PostgreSQL 17.12 ve 3 Redis 8.2

## Takımlar

| Takım | Kaynak | Geçti | Başarısız | Atlandı | Engelli / koşmadı |
|---|---|---:|---:|---:|---:|
| TypeScript, ESLint | `555e87b`, `46feb21` | temiz | 0 | – | – |
| Vitest (73 dosya) | `555e87b` | 953 | 0 | 0 | 0 |
| Playwright, **gerçek API** | `b8579af` | 190 | 0 | 0 | 0 |
| Windows sunucusu ve paketleme (4 parça) | `8f76314` | 977 | 0 | 19 | 0 |
| Ana API | `46feb21` | 268 | 0 | 0 | 1 engelli |
| Ingest | `46feb21` | 399 | 0 | 0 | 2 koşmadı |
| Dedektör | `46feb21` | 78 | 0 | 0 | 1 koşmadı |
| Şema, korelasyon, istihbarat | `46feb21` | 181 | 0 | 2 | 2 koşmadı |
| ML API | `46feb21` | 37 | 0 | 0 | 1 koşmadı |
| Betikler | `46feb21` | 58 | 0 | 0 | 0 |
| Araştırma (4 parça) | `555e87b` | 408 | 0 | 0 | 0 |

Kaynak sütunundan sonra ürünün Python kodu değişmedi. `555e87b` arayüzde yalnız iki satır sonu boşluğunu sildi.

- **Engelli (1):** şifreli geri yükleme testi. Test koruması pytest içinden Docker'ı yasaklıyor; aşılmadı. Geri yükleme ayrı provayla [denendi](RECOVERY_01_REPORT.md).
- **Koşmadı (6):** gerçek Suricata/Zeek isteyen testler. Aynı koruma başlatmayı reddeder; pytest bunları başarısız ve kapanış hatası (toplam 7) olarak yazar. Motorlar [ayrıca](ENGINE_01_REPORT.md) dosyadan çalıştırıldı.
- **Atlandı:** 2 harici istihbarat sağlayıcısı (bağlantı izni yok), 19 Windows testi.
- Zaman aşımı yok.

## İlk koşudaki başarısızlıklar

| Test | Neden | Çözüm | Tekrar |
|---|---|---|---|
| Araştırma, 4 test | Üç test "ürün araştırma kodunu hiç kullanmaz" ve "paket yalnız şu dosyalardır" diyordu; AI-03 çıkarıcıyı bilinçli ekledi. Biri eski ve yeni motoru bütün alanlarla karşılaştırıyordu; DETECT-03B `replyObservation` ekledi | Beklenti tam listeye çevrildi: yalnız `ai_shadow_worker.py`, yalnız iki modül; ürün model sabitlemez. Kararlar yine birebir karşılaştırılıyor | 408 / 408 |
| Playwright, 2 test | UI-03: yeni hesap önce tanıtımı görür; ana sayfa Komuta Merkezi'ne gider | Test yeni yolu izliyor | 190 / 190 |
| Paket sürücüleri, 3 kip | Aynı tanıtım ekranı | Sürücü "Sonra" düğmesine basıyor | Geçti |

Ürün hatası bulunmadı. Eşik ve güvenlik denetimi değişmedi.

## Durağan denetimler

| Denetim | Sonuç |
|---|---|
| Kontrast (`node scripts/v2_contrast.mjs`) | Geçti |
| `git diff --check` | İki satır sonu boşluğu bulundu, silindi |
| Mypy | `apps/api/src` ve `research/ai` temiz. Depo geneli 83 eski hata, hepsi ingest testlerinde |
| Ruff, depo geneli | **Geçmiyor:** başlangıçta 8.938, `555e87b` öncesinde 9.365 bulgu. Artış `deploy/professional-live` içinde; çoğu satır uzunluğu ve test `assert` kuralı. `research/ai` temiz |
| Üretim ve Windows derlemesi | Geçti |
| `final-2` mührü | Paketten önce ve sonra sağlam |

## Paketten çalışan uygulama

Kurgulanmış veriyle, yakalama olmadan (fixture E2E):

| Kip | Sonuç |
|---|---|
| Giriş ve tanıtım (`entry`) | 101 görüntü; taşma, kesik metin, sayfa hatası, dış istek: 0 |
| Ekran durumları (`states`) | 94 görüntü; taşma, kırpılma, küçük dokunma hedefi: 0 |
| Gölge zinciri (`shadow`) | Geçti; API p50 3,3 ms, p95 4,9 ms |
| Yetki ayrımı, REST, SSE (`smoke`) | Geçti; tarayıcı ve web sunucusu standart yetkide |
| Alarm gecikme zinciri (`synthetic`) | Geçti |
| Durdurma ve telefon düzeni (`fixes`) | Geçti |

## Başarım ölçümleri

`research.ai.bench3` `a3ce4b6` ile koştu; ölçülen kod o günden beri aynı olduğu için tekrarlanmadı. Sonuçlar: [AI-03](AI_03_SHADOW_REPORT.md), [DETECT-03B](DETECT_03B_REPORT.md).

## Komutlar

```text
python -m pytest apps/<servis>/tests -p bounded        # ayrı test veritabanı ve Redis hesabıyla
pnpm --filter web e2e                                  # PW_WORKERS=3
python -m pytest deploy/professional-live | research
npx vitest run · npx tsc --noEmit · npx eslint --max-warnings=0 .
python scripts/lab_session/{session,states,restart}.py …
```
