# 2.0.0-rc.1 Sürüm Raporu

22 Aralık 2026 · **Sürüm adayı. Üretim veya kararlı sürüm onayı değildir.**

## Paket

| | |
|---|---|
| Arşiv | `%USERPROFILE%\Documents\AgNobet-kits\RC1\delivery\Agnobet-2.0.0-rc.1-Windows.zip` |
| SHA-256 | `bd980fc1c27fcb6c1935482d9e1997e34b07b69dddf31e615fda6dbdf31e0755` |
| Manifest SHA-256 | `743b058ba6cb8b070670c58661ff9110a5804caeee9bf51ce5cf38bda4727b8d` |
| Boyut | 107.026.796 bayt, 3.492 dosya |
| Kaynak | `b7b7af7` |

## Sürüm eşliği

| Yer | Değer |
|---|---|
| Kaynak ve paketteki `apps/web/package.json` | `2.0.0-rc.1` |
| Arayüz alt bilgisi | `Sürüm 2.0.0-rc.1` |
| Çalışan paketin `/health/ready` yanıtı | `2.0.0-rc.1` |
| `RELEASE.json` | `2.0.0-rc.1` / `v2.0.0-rc1` |
| Manifest | `RELEASE.json` özeti eşleşiyor |
| Arşiv adı | `Agnobet-2.0.0-rc.1-Windows.zip` |
| Başlatıcı | Açılışta `AgNobet 2.0.0-rc.1` yazar (RC1 kabulünde görüldü) |

Tek kaynak `apps/web/package.json`; uyuşmazlıkta `build.py` paket üretmez. Arşiv adı biçimi istenen ada göre değişti.

**Değişmeyenler:** API sözleşmeleri, veritabanı, model ve dedektör sürümleri. `apps/api` kendi servis sürümünü (`1.0.0rc2`) taşır ve Windows paketinde yoktur. Eski belgeler, paketler ve `live_ids.py` içindeki tarihsel `1.6.0` notu korundu. Git etiketi oluşturulmadı.

## Paket kontrolleri

| Kontrol | Sonuç |
|---|---|
| Arşiv ve açılmış klasör, manifestle dosya dosya | 3.492/3.492 |
| Yönetici ve analist girişi | Geçti |
| Analistin yönetici işlemleri | 403 |
| REST ve SSE | Geçti; sekme başına tek akış |
| Yetki ayrımı | Yakalama süreci yüksek; web, tarayıcı ve sürücü standart |
| Kapanış | 204, çıkış kodu 0 |
| Yeniden başlatma, eski alarm dosyasıyla | Alarm, kimlik ve kararlar korundu |
| Fiziksel izleme, otomatik başlatma | Kapalı |
| Ön kayıt | `final-2`, mühürlü |

Çalıştırma: [sürüm notları](WINDOWS_RC1_RELEASE_NOTES.md).
