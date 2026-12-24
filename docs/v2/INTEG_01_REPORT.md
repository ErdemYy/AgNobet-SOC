# AğNöbet 2.0 · INTEG-01

21 Aralık 2026 · Yerel ürün adayı · `integration/v2`

Foundation arayüzü ile Windows Detection çalışma zamanı ayrı bir worktree içinde birleştirildi. Paket loopback üzerinde açıldı. Ana API paketindeki test sorunları ve görsel kabul açık kalıyor.

| Boyut | Sonuç |
| --- | --- |
| INTEGRATION_STATUS | MERGED_LOCAL |
| TECHNICAL_STATUS | PARTIAL |
| VISUAL_STATUS | REVIEW_REQUIRED |
| WINDOWS_PACKAGE_STATUS | BUILT_AND_SMOKE_TESTED |
| REAL_NETWORK_STATUS | NOT_VERIFIED |
| ML_ACTIVATION_STATUS | BLOCKED |
| PRODUCTION_STATUS | NOT_APPROVED |

## Git kaydı

| Kayıt | Tam SHA |
| --- | --- |
| Ortak ata | `f70a691f8bd1d1704761b5dc66ae3113315721b2` |
| Foundation başlangıcı ve korunan main | `3812390aba5477d2a141934734f3ed0956d1367a` |
| Detection başlangıcı | `5af8396899f480537855628c73bf5452406bc22d` |
| `v2/foundation` | `03815e283cdf1982ce878eb154afefe9115c6c88` |
| `v2/detection-research` | `7b3bd3b30a8c8cd775610592b89484b6bc7887f5` |
| Prova ve gerçek merge ağacı | `93faf01ece9571b0023442b033611e4f6462e840` |
| İki ebeveynli merge | `617340b2588ef57d6be26b593ae9cbf515d9e5c1` |
| Test edilen ve paketlenen uygulama HEAD'i | `9d5e6172fa10e5e712bef917b731da7314124753` |

Belgeler ve ekran görüntüleri sonraki teslim commit'indedir. Son dal ucu `git rev-parse integration/v2` ile, bu raporun teslim commit'i `git log -1 --format=%H -- docs/v2/INTEG_01_REPORT.md` ile bulunur.

`%USERPROFILE%\Documents` altında Foundation `AgNobet`, Detection `AgNobet-SOC-Codex`, entegrasyon `AgNobet-INTEG-01` konumundadır. Aynı depodaki worktree'ler için fetch gerekmedi. Durum, worktree, dal, log ve ortak ata kontrol edildi. Foundation'daki izlenmeyen `.claude/launch.json` korundu. Detection temizdi. Ortak atadan itibaren Foundation altı commit ve 113 yol, Detection on iki commit ve 47 yol değiştirdi. Yol kesişimi yoktu. Yeni dal Foundation'dan açıldı. `git merge-tree --write-tree` sonucu kontrollü birleştirmenin `git write-tree` sonucuyla eşleşti. Metinsel çakışma oluşmadı. Eksik Git kimliği yalnız commit komutuna özel yerel Codex kimliğiyle çözüldü. Kaynaklar ve main taşınmadı. Push yapılmadı.

## Anlamsal uyuşmazlıklar ve kapsam

- V2-01C'de arayüz eski canlı görünümü okuyordu. PAR-008 kalite ve V3 uyarlayıcıları iç kullanımdaydı. [Sözleşme eki](INTEGRATED_API_CONTRACTS.md) sürümlü HTTP/SSE opt-in görünümünü ve salt okunur yolları tanımlar. Önceki raporlardaki HTTP'ye açılmamış olma durumu kaynak dalların o günkü davranışıdır.
- Yönetici rolü, sensör sağlığı ve fiziksel başlatma ayrı gösterilir. Varsayılan giriş hedefi `/command-center`. Geçerli derin bağlantılar korunur. Boş veriye sahte ölçüm eklenmez. Windows kataloğu analiste yapılandırma döndürmez.
- Canlı görünümde oturum ve kaynak kapsamı, risk ve kanıt bağlantıları, gölge adayları ve alarm ayrımı korundu. DEMO katalog toplamı aynı sinyallerden türetilir. Küçük ekranda alanlar, IP satırları ve navigasyon düzenlendi. V2-01C tasarım sistemi korundu.
- PAR-009A politikasına dokunulmadı. Model eğitimi veya aktivasyonu, fiziksel yakalama, saldırı, otomatik engelleme ve ağ erişimine açma yapılmadı. Windows sürümü kendi yerel SOC sunucusunu kullanır. Ana FastAPI, PostgreSQL ve Redis ayrı entegre test profilindedir.

## Teslimat

[Detaylı test raporu](INTEGRATION_TEST_REPORT.md) · Görüntü matrisi *(görsel yerel arşivde)* · [Windows çalıştırma ve SHA-256](WINDOWS_RELEASE_CANDIDATE.md) · [Sonraki aşama](NEXT_PHASE_HANDOFF.md)

779 Vitest ve 187 Playwright geçti. Son CSS düzenlemesinin ardından 62 hedefli E2E testi tekrar geçti. Windows'ta 744 geçti, 21 atlandı ve bir trafik testi kapsam dışında kaldı. PAR ve ek sözleşme grubunda 107 geçti. API'de 262 geçti, 7 başarısız ve 2 kapanış hatası var. Öncelik izole Redis izinleri ve izinli geri yükleme sınamasıdır.

ZIP `%USERPROFILE%\Documents\AgNobet-kits\INTEG-01\delivery\Agnobet-INTEG-01-Windows.zip`. Doğrulanmış `extracted` klasöründe `Agnobet-Professional-SOC.cmd` ayrı profille çalıştırılabilir. Kullanıcı görsel kabulü, gerçek ağ, model ve üretim kararları bu teslimata dahil değildir.
