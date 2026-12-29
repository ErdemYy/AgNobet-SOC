# Son Test Matrisi · 2.0.0-rc.5

24 Aralık 2026 · Windows 11, Python 3.12.16, Node 26 · Docker'da yalnız bu göreve ait bir PostgreSQL ve bir Redis

Testler yayın dalının kaynağıyla koştu. Paketin ürün dosyaları bu kaynakla aynıdır ([paket kanıtı](../evidence/master-final/package.json)).

## Kaynak testleri

Toplanan = geçti + başarısız + atlandı + engelli + koşmadı. Her takım bir kez sayılır.

| Takım | Toplanan | Geçti | Başarısız | Atlandı | Engelli | Koşmadı |
|---|---:|---:|---:|---:|---:|---:|
| Windows sunucusu ve paketleme (3 parça) | 1.056 | 1.037 | 0 | 19 | 0 | 0 |
| Ana API | 279 | 278 | 0 | 0 | 1 | 0 |
| Diğer ana sistem servisleri | 735 | 727 | 0 | 2 | 0 | 6 |
| Web arayüzü (Vitest) | 1.000 | 1.000 | 0 | 0 | 0 | 0 |
| Tarayıcı, gerçek API (Playwright) | 190 | 190 | 0 | 0 | 0 | 0 |
| Araştırma | 645 | 645 | 0 | 0 | 0 | 0 |
| Betikler | 64 | 64 | 0 | 0 | 0 | 0 |
| Durdurma zaman çizelgesi (Node) | 5 | 5 | 0 | 0 | 0 | 0 |
| **Toplam** | **3.974** | **3.946** | **0** | **21** | **1** | **6** |

- **Engelli (1):** `test_encrypted_synthetic_database_and_evidence_restore`. Test koruması pytest içinden Docker'ı yasaklıyor; aşılmadı. Aynı işin [provası](../evidence/master-final/restore-rehearsal.json) ayrıca geçti.
- **Koşmadı (6):** gerçek motor isteyen testler, aynı koruma. pytest bunları hata olarak yazar. Yerine geçmez ama ilgili sonuç: [çevrimdışı motor denetimi](../evidence/master-final/engine-offline.json).
- **Atlandı (21):** 19 Windows testi (bu bilgisayarda olmayan ortam veya özel kayıt ister), 2 dış istihbarat sağlayıcısı (dış çağrı izni yok).

## İlk koşudaki başarısızlıklar

| Nerede | Neden | Çözüm |
|---|---|---|
| Playwright `detections.spec.ts` | Tehdit sayfasındaki İngilizce uyarı yeniden yazıldı, test eski cümleyi arıyordu | Yeni cümleyi arar (`1c90a74`) |
| Windows `test_editions_table.py` | Belge bir rota fazla sayıyor: tablet köprüsü | 13 → 14 (`8162504`) |
| Masaüstü simgesi, paketle deneme | Simge doğru yazılıyor ama açılınca pencere hemen kapanıyordu. Testler yalnız dosyanın içeriğine bakıyordu | Simge komutu düzeltildi; testler artık komutu çalıştırıyor (`ac0a153`) |

Son satır gerçek bir ürün hatasıydı ve yalnız açılmış paketle bulundu.

## Beklentisi değişen testler

| Test | Eski sözleşme | Yeni sözleşme | Neden |
|---|---|---|---|
| `test_demo_studio.py`, senaryo 06 ve 07 | Düzenli bağlantı ve UDP/ICMP kuralları "yalnız gölge" | Alarm üretir | Kod zaten alarm üretiyordu; metin yanlıştı |
| `test_soc_engine_and_api.py` | `/intelligence/summary` sıfırlarla 200 | 404 `not_in_this_edition` | Windows sürümünde bu veri yok; sıfır "gösterge yok" sanılıyordu |
| `overview-view.test.tsx`, `detections.spec.ts` | Eski metin | Yeni metin | Arayüz metni değişti |
| `test_shortcut.py` | Hedef `.cmd` dosyası | Hedef `cmd.exe`, komutun içinde aynı dosya | Yukarıdaki hata |

Hiçbir testin denetimi kaldırılmadı. `test_plat11_windows_counter_units` yalnız Windows'ta var olan bir sayacı ölçtüğü için Linux'ta atlanır; Windows'ta koşar.

## Durağan denetimler

| Denetim | Sonuç |
|---|---|
| TypeScript, ESLint, kontrast, `git diff --check` | Temiz |
| Web derlemesi (Windows) | Geçti |
| Mypy | 185 dosya, 0 hata |
| Ruff, `apps` ve `packages` | 0 bulgu (başlangıçta 18) |
| Ruff, depo geneli | **Geçmiyor:** 9.288 bilinen bulgu. CI yeni bulguyu reddeder |
| Karar eşliği, rc.4 → rc.5 | 34 girdi, 2.119 sinyal, 207 alarm: fark 0 ([kanıt](../evidence/master-final/release-parity.json)) |

Kalan Ruff borcu:

| Yer | Bulgu | Çoğunluk |
|---|---:|---|
| `deploy/professional-live`, testler | 5.428 | S101 (pytest `assert`) 2.784, E501 (uzun satır) 1.588, PT018 690 |
| `deploy/professional-live`, ürün | 2.488 | E501 2.076, RUF001 (Türkçe harfler) 260 |
| `docs` içindeki eski betikler | 941 | E501 621 |
| Diğer `deploy` | 289 | E501 165, RUF001 90 |
| `scripts`, `sensors`, `research`, kök | 142 | E501 |

## Açılmış paketle denenenler

ZIP `b2b2a8f8…`. Kurgulanmış veri, yakalama yok; etiket **TEST / OFFLINE**. Yukarıdaki toplamda sayılmaz.

| Kip | Sonuç |
|---|---|
| Yetki ayrımı, REST, SSE, kapanış (`smoke`) | Geçti; web sunucusu ve tarayıcı standart yetkide |
| Alarm gecikme zinciri (`synthetic`) | Geçti |
| Yeniden başlatma, eski alarm dosyası | Geçti; alarm, karar ve çekimserlik sayıları aynı |
| Geri dönüş rc.4 → rc.5 → rc.4 | Geçti; ilk soğuk açılış 40,5 sn, sonraki üçü en çok 2,0 sn, hesap ve alarmlar aynı |
| Yeni sürüme geçiş ve dönüş 1.6.0 → rc.5 → 1.6.0 → rc.5 | Geçti; aynı parolalar, hesaplar ve alarm |
| Ana ekranlar, iki dil, sekiz boyut, %125 ve %150 (`check`) | 99 görüntü; taşma, kesik metin, sayfa hatası, dış istek 0 |
| Giriş, tanıtım, bütün rotalar, iki rol (`entry`) | 123 görüntü; taşma, kesik metin, sayfa hatası, dış istek 0 |
| Dokunma hedefleri (`touch`) | 6 ekran ve dil; her birinde 397–401 hedef; 44 pikselden küçük, örtülü veya çakışan 0 |
| Tablet köprüsü, iki rol (`bridge`) | 29 sayfa; salt okunur notu var, yazma istekleri reddedildi, canlı akış geliyor |
| Canlı sayfanın tablet düzeni (`tablet`) | 39 ölçüm; taşma, kesik, örtme 0. 820×1180: 4.681 px (rc.4: 4.939) |
| Durdurma, altı durum (`stops`) | Geçti; erken "durdu" ve yanlış "sürüyor" yok |
| Ham kod taraması (`codes`) | 116 sayfa görünümü; ham kod 0 |
| Zeek günlüğü kaybı (`source`) | Altı durum doğru adla görünüyor; yeni alarm üretmiyor |
| Gölge analiz zinciri (`shadow`) | Geçti; kapalı gelir, kural sonuçları değişmez |
| Önceki düzeltmeler (`fixes`) | Geçti |
| Masaüstü simgesi, geçici masaüstü ve profille | Geçti: açılış 21,8 sn, ikinci tık, Ctrl+C, yeniden açma, arayüzden kapatma, dolu port. Windows'un yönetici onayı bu denemede yok |

On denetim ilk turda tamamlanamadı: yedisinde aynı anda koşan test takımları boş belleği 2 GB'ın altına indirdi ve uygulama kendini kapattı; ikisinde (`smoke`, `synthetic`) boş disk 10 GB'ın altındaydı ve laboratuvar kapalı kaldı. Bunlar tasarlanan davranıştır. Aynı dakikalarda masaüstü simgesi denemesi de açılamadı; kaydında neden yazmıyor. Tablodaki sonuçlar, yanında ağır iş olmadan koşulan ikinci turdandır.

Kararlılık (33,3 dakika, yakalamasız): başlatıcı belleği 36,7 → 38,5 MiB, tanıtıcı 262 → 268; yükte işlemci ortancası %2,5 (tek çekirdeğe göre); canlı özet yanıtı yükte p50 11 ms, p95 31 ms ([ölçüm](../evidence/master-final/stability.json))

## Normal loopback · TEST / LAB

**Yayımlanan ZIP ile koşulmadı.** Üç başlatma hakkı aynı günkü önceki derlemede (`0722b53f…`) kullanıldı. İki derleme arasında iki kaynak farkı var: masaüstü simgesini yazan `shortcut.py` ve saldırı laboratuvarının disk uyarısı. Sunucu, yakalama ve dedektör dosyalarının özetleri aynı.

| Koşu (`0722b53f…`) | Paket | Alarm | Sonuç |
|---|---:|---:|---|
| 1440×900, tamamlandı | 279 | 0 | "Alarm yok" |
| 820×1180, tamamlandı | 277 | 0 | "Alarm yok" |
| 820×1180, arayüzden durduruldu | 126 | 0 | 3 basış → 1 istek; sunucu 2,3 sn'de durdu, sonra paket artmadı |

Tespit başarısı ölçülmedi. Dış istek 0, saklanan ham paket 0 ([kanıt](../evidence/master-final/loopback.json)).

## B9–B18

| # | Konu | Kaynak | Paket (rc.5) | Tablet/telefon, taklit | Gerçek cihaz | Fiziksel ağ |
|---|---|---|---|---|---|---|
| B9 | Koşu başlayınca senaryolar kapanır | PASS | PASS | PASS | Denenmedi | Denenmedi |
| B10 | Durdurma durumları | PASS | PASS | PASS | Denenmedi | Denenmedi |
| B11 | Uç nokta sayımı | PASS | PASS | PASS | Denenmedi | Denenmedi |
| B12 | Grafikte sıfır, boşluk ve oturum başı | PASS | PASS | PASS | Denenmedi | Denenmedi |
| B13 | Saat sapması, geç paket, bayat sensör | PASS | Ayrı denenmedi, dosya aynı | – | – | **NOT_STARTED** |
| B14 | TCP 53 yoğunluk alarmı | **UNRESOLVED** | **UNRESOLVED** | – | – | Yeni kanıt yok |
| B15 | Ekranda ham kod | PASS | PASS | PASS | Denenmedi | – |
| B16 | Tablette sayfa uzunluğu | PASS | PASS | PASS | Denenmedi | – |
| B17 | Dokunma hedefleri | PASS | PASS | PASS | Denenmedi | – |
| B18 | Kaybolan Zeek günlüğü | PASS | PASS | PASS | Denenmedi | Canlı Zeek engelli |

Android uygulaması derlendi ve imzası v1.4.0 ile aynı. **Hiçbir cihazda çalıştırılmadı.**

## Komutlar

```text
python -m pytest apps/<servis>/tests                   # ayrı test veritabanı ve Redis ile
pnpm --filter web e2e                                  # PW_WORKERS=4
python -m pytest deploy/professional-live | research | scripts/tests
npx vitest run · npx tsc --noEmit · npx eslint --max-warnings=0 .
node --test scripts/tests/timeline.test.cjs
python -m mypy · python scripts/ruff_ratchet.py · node scripts/v2_contrast.mjs
python -m research.detection.release_parity run 1963c24 <yeni klasör>
python scripts/lab_session/{session,states,restart,stability,shortcut_trial}.py …
```
