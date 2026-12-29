# RC1 Tam Test Matrisi

22 Aralık 2026 · Kaynak `b7b7af7` · Windows 11, Python 3.12.16, PostgreSQL 17.12, Redis 8.2

## Servis gerektiren paketler

| Paket | Toplanan | Geçen | Başarısız | Atlanan | Engelli | Koşulmayan |
|---|---:|---:|---:|---:|---:|---:|
| API (`apps/api`) | 269 | 268 | 0 | 0 | 1 | 0 |
| Veri alma | 401 | 398 | 0 | 0 | 0 | 3 |
| Dedektör | 79 | 78 | 0 | 0 | 0 | 1 |
| Şema, ilişkilendirme, istihbarat | 185 | 181 | 0 | 0 | 0 | 4 |
| ML servisi | 38 | 37 | 0 | 0 | 0 | 1 |
| **Toplam** | **972** | **962** | **0** | **0** | **1** | **9** |
| Playwright E2E | 187 | 187 | 0 | 0 | 0 | 0 |

- Pytest engelli testi "1 failed, 1 error" olarak yazar. Hata aynı testin kapanışıdır; ayrı test değildir.
- PostgreSQL/Redis işaretli 270 testin 269'u geçti, 1'i engelli.
- ML satırı ikinci koşudur. İlk koşudaki 3 hata test hesabının yetkisindendi: [açıklama](RC1_INTEGRATION_REPORT.md).

**Koşulmayan 9 test:** 7'si gerçek Suricata/Zeek konteyneri, 2'si dış istihbarat sağlayıcısı ister. İkisi de ayrı onay gerektirir.

## Servis gerektirmeyen paketler

| Paket | Geçen | Atlanan |
|---|---:|---:|
| Windows arka ucu | 894 | 19 |
| Araştırma ve sözleşme | 394 | 0 |
| Vitest (62 dosya) | 844 | 0 |
| Betik testleri (6 dosya) | 58 | 0 |
| TypeScript, ESLint, kontrast, web üretim derlemesi | Geçti | – |

Windows'taki 19 atlama önceki sonuçla aynı sayıda: gerçek motor onayı verilmemiş testler ve yerelde bulunmayan veri örnekleri.

## İstenen alanların karşılığı

| Alan | Nerede sınandı |
|---|---|
| Kimlik doğrulama, oturum iptali | API, E2E `auth`, Windows arka ucu, çalışan paket |
| Yetki ve roller | API, veri alma, ML, E2E, çalışan paket |
| CSRF ve Origin | API, E2E, Windows arka ucu, çalışan paket |
| Veri gizliliği | API, veri alma, Windows arka ucu |
| HTTP ve SSE | Windows arka ucu, Vitest, çalışan paket |
| Sensör sağlığı | API, E2E `sensor-operations` |
| Dedektör sağlığı | Windows arka ucu, Vitest |
| Alarm ve olay kayıtları | API, dedektör, ilişkilendirme, E2E |
| Geriye uyumluluk | Windows arka ucu, Vitest, üç eski profil kopyası |
| Türkçe ve İngilizce | E2E: iki dilde 6 genişlik; Vitest sözlük testleri |

**E2E'nin sınırı:** standart web derlemesini ve ana API'yi dener; Windows paketinin arka ucunu değil. Dedektör sağlığı, laboratuvar ve canlı akış ekranları bu yüzden Vitest, Windows testleri ve [gerçek RC1 oturumuyla](RC1_ACCEPTANCE_REPORT.md) doğrulandı.

## Önceki koşularla karşılaştırma

| Paket | Önceki | Şimdi |
|---|---|---|
| E2E | 187/187 (UI-02B.1) | 187/187 |
| API | 268 geçti, 1 engelli | Aynı |
| Vitest, Windows, araştırma | 844, 894 + 19, 394 (UI-02B.2) | Aynı |
| Veri alma, dedektör, ilişkilendirme, istihbarat, ML entegrasyonu | Son görevlerde koşmadı | Geçti |
