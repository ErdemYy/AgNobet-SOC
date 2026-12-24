# 2.0.0-rc.1 Sürüm Geçiş Planı

22 Aralık 2026 · Geçiş UI-02B.2 ile **uygulandı**: [rapor](VERSION_2_RC1_REPORT.md). Aşağısı uygulama öncesi plandır. UI-02B.1 paketi hâlâ `1.6.0` yazar.

## Sürüm nereden geliyor

Ürün sürümünün tek kaynağı `apps/web/package.json`. Diğerleri ondan türer:

| Yer | Nasıl alır | Bugün | Geçişten sonra |
|---|---|---|---|
| Arayüz (alt bilgi) | Derleme sırasında `src/lib/env.ts` | Sürüm 1.6.0 | Sürüm 2.0.0-rc.1 |
| Windows API `/health/ready` | `release_version.runtime_version` | 1.6.0 | 2.0.0-rc.1 |
| `RELEASE.json` | `build.py` | 1.6.0 / `v1.6.0` | 2.0.0-rc.1 / `v2.0.0-rc1` |
| Paket manifesti | `RELEASE.json` özetini içerir | eski özet | yeni özet |
| Arşiv adı | `archive_name()` | `…-v1.6.0-Windows.zip` | `Agnobet-SOC-Delivery-v2.0.0-rc1-Windows.zip` |

`build.py` bu değerler uyuşmazsa paketi reddeder. Yalnız arayüzü değiştirmek bu yüzden mümkün değil ve denenmedi.

**Zincirin dışında:** `apps/api` kendi sürümünü taşıyor (`1.0.0rc2`), diğer servisler `0.1.0`. Bunlar Windows paketinde yok. Öneri: kendi numaralarında kalsınlar, belgede "servis sürümü" diye anılsınlar.

**Değişmeyecekler:** `main` ve `v1.6.0` etiketi, eski paketler ve kanıtlar, `live_ids.py` içindeki "v1.6.0" tarih notu, `AGENTS.md` ve `CLAUDE.md` içinde birinci dönemi anlatan ifadeler.

## Adımlar

1. `apps/web/package.json` → `2.0.0-rc.1`, tek commit.
2. Sürümü sabit bekleyen testler güncellenir; önce `1.6.0` aranır.
3. Web ve Windows derlemesi, aday adı `Agnobet-SOC-Delivery-v2.0.0-rc1-Windows.zip`.
4. Aynı pakette beş yer karşılaştırılır: alt bilgi, `/health/ready`, `RELEASE.json`, manifest, arşiv adı.
5. Duman, yeniden başlatma ve eski profil testi. Profil biçimi değişmez.
6. `PROJECT_STATE.md` ve teslim belgesi güncellenir. Git etiketi ancak ayrı onayla.

**Geri dönüş:** commit geri alınır; eski paket ayrı klasörde durur.

## Ne zaman

Öneri: UI-02B.2 bitip görsel kabul verildikten sonra. "rc" etiketi üretim onayı değildir; DETECT-02B tamamlanmadan `2.0.0` kullanılmamalı.

## Kararlar

1. Geçişin zamanı: UI-02B.2 ile birlikte mi, önce mi?
2. Git etiketi (`v2.0.0-rc.1`) oluşturulsun mu?
