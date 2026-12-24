# Değişiklikler · Changelog

Sürüm numarası [SemVer](https://semver.org/lang/tr/) biçimindedir. `rc` sürüm adayıdır, üretim sürümü değildir.

## 2.0.0-rc.5 · 24 Aralık 2026

2.0 dizisinin GitHub'da yayımlanan ilk adayıdır. Ayrıntı: [sürüm notları](docs/v2/RC5_RELEASE_NOTES.md).

**Eklendi**
- 13 tehdit sınıfının kapsam tablosu: ne görülür, ne görülmez, neden.
- "Canlı model neden yok?" bölümü: denenen adaylar ve elenme nedenleri.
- Masaüstü kısayolu: `--install-shortcut`, `--restore-shortcut`. Uygulama açıksa ikinci pencere açmaz.
- Her tehdit sınıfı için çevrimdışı ikinci denetim (`research/coverage`; pakete girmez).
- Pakette üçüncü taraf lisans metinleri ve bileşen listesi.
- Tablet uygulaması 2.0.0-rc.5: eşleşen tablet Komuta Merkezi ile açılır, sayfalarda "salt okunur" notu görünür. v1.4.0'ın üzerine güncelleme olarak kurulur.

**Değişti**
- Komuta Merkezi, canlı trafik sayfası, kapsam tablosu ve eski sayfalar yeniden düzenlendi. Grafiklerde oturum başlangıcı ve ölçüm boşluğu ayrı görünür.
- Dokunmatik ekranda bütün hedefler en az 44 piksel.
- Saldırı laboratuvarı, disk yetersizse en az 10 GB gerektiğini söyler.
- Tehdit sayfası, alarm üreten kuralları artık "yalnız gölge" diye göstermiyor.

**Değişmedi**
- Sekiz canlı kuralın eşikleri ve önem düzeyleri.

## 2.0.0-rc.1 – rc.4 · Aralık 2026

Yerel adaylar; GitHub'da yayımlanmadı. Raporları `docs/v2` klasöründedir: [rc.2](docs/v2/RC2_RELEASE_REPORT.md), [rc.3](docs/v2/RC3_RELEASE_NOTES.md), [rc.4](docs/v2/RC4_RELEASE_NOTES.md).

- Yeni arayüz, iki dil, yörünge haritası, dedektör sağlığı, canlı güncelleme (SSE).
- Yavaş tarama için model araştırması; adaylar elendi.
- Alarm güvenilirliği: ölçüm kalitesi denetimi, tekrarların birleşmesi, dakikalık sınırlar.

## 1.6.0

Mezuniyet projesinin birinci dönem sürümü. Faz günlüğü: [PHASE_HISTORY_TR.md](docs/PHASE_HISTORY_TR.md).
