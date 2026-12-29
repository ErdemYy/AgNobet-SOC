# RC1 Güvenlik Doğrulaması

22 Aralık 2026 · Otomatik testler ve çalışan rc.1 paketi. Bu bir sızma testi değildir; üretim onayı vermez.

| Konu | Beklenen | Sonuç | Çalışan pakette |
|---|---|---|---|
| Oturumsuz istek | Ret | ✓ | 401 |
| Yabancı Origin ile değişiklik isteği | Ret | ✓ | 403 |
| CSRF belirteci olmadan değişiklik isteği | Ret | ✓ | 403 |
| Analistin yönetici uçları | Ret | ✓ | Kullanıcılar, laboratuvar durdurma ve ağ yetkileri 403 |
| Çıkış sonrası eski oturum | Geçersiz | ✓ | HTTP 401; açık akış 1 saniyede kapandı |
| Pasifleştirilen hesap | Giremez | ✓ | – (E2E) |
| Akış sınırı | Oturum başına 2 | ✓ | Üçüncüde 429 |
| Giriş denemesi sınırı | Uygulanır | ✓ | – (API testleri) |
| Parola ve anahtar gizliliği | Çıktıda görünmez | ✓ | – (API ve betik testleri) |
| Ham kayıt ve dosya yolu | API'de görünmez | ✓ | – (API ve ML testleri) |
| Kanıt bütünlüğü | Çelişen kayıt ezilmez | ✓ | – (API testleri) |
| Ölü mektup kurtarma | Yalnız yetkili | ✓ | – (API testleri) |
| Model etkinleştirme kapıları | Kapalı kalır | ✓ | – (ML testleri; model etkinleştirilmedi) |
| Güvenlik koruması olan testler | Docker ve yakalama aracı başlatamaz | ✓ | Koruma şifreli geri yükleme testini durdurdu |

## Değişmeyenler

- `final-2` mührü, alarm eşikleri, Firewall ve Npcap ayarları.
- Npcap AdminOnly açık; güvenlik duvarının üç profili açık.
- Geliştirme veritabanı ve Redis yetkileri.

## Doğrulanamayanlar

- Şifreli yedekten geri yükleme: **BLOCKED**, [ayrıntı](RC1_INTEGRATION_REPORT.md).
- Bağımlılık ve imaj zafiyet taraması: internet erişimi ister, koşulmadı.
- Bağımsız sızma testi: yapılmadı.
- Fiziksel ağda adres maskeleme: LIVE-03'ü bekliyor.
