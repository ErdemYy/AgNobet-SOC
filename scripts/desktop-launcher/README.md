# AğNöbet masaüstü başlatıcısı

`Install-Shortcut.ps1`, Windows Known Folder üzerinden gerçek masaüstüne
**AğNöbet.lnk** oluşturur. Simge, projenin mevcut yörünge/nöbetçi logosunu
lacivert ve turkuaz bir ağ kalkanı içinde kullanır; 16–256 piksel ICO içerir.

Kısayol `Launch-AgNobet.ps1` çalıştırır. Gerekirse Docker Desktop açılır ve
Engine sorgulanır. Yalnız bu dizine ait `agnobet-postgres-1` ve
`agnobet-redis-1` seçilir; çalışan container yeniden başlatılmaz. Duran
container, mevcut image, volume, ACL ve ayarlarıyla `docker start` ile açılır.
Eksik PostgreSQL için mevcut Compose ve .env/.env.local kullanılır;
image indirme, build veya recreate yapılmaz. Redis container eksikse mevcut
ACL kurulumunu yeniden oluşturmak yerine açıklayıcı hata gösterilir.
Phase 5C, laboratuvar ve diğer projelerin container'ları seçilmez. Docker'ın
kendi restart politikaları, Engine açılırken başka container'ları açabilir.

Backend, kurulu `.venv\Scripts\python.exe -m agnobet_api` ile;
frontend, kurulu Next CLI'nin `dev --hostname 127.0.0.1 --port 3000`
komutuyla kendi paket dizininde başlar. Bağımlılık kurulumu yapılmaz.
Varsa `%LOCALAPPDATA%\AgNobet\local-dev\runtime.env` yalnız backend alt
sürecine yüklenir. Frontend BFF, başlatıcının loopback API adresini
(`http://127.0.0.1:8000`) kullanır. Tarayıcı açmadan servisleri başlatmak
ve doğrulamak için `Launch-AgNobet.ps1 -ServicesOnly -NoPause` kullanılabilir.
`next-config-compat.cjs`, Node 24 / Next yapılandırma yükleyicisinde yalnız
mevcut `api-origin.ts` importunun çözülmesini sağlar; doğrulama kodunu veya
proje yapılandırmasını değiştirmez. NODE_OPTIONS yalnız frontend alt sürecine
aktarılır ve başlatıcı ortamında hemen geri alınır.

Docker healthcheck'leri, API'nin gerçek `/health/ready` kontrolü (veritabanı,
şema ve Redis), web üzerinden `/health/ready` ve AğNöbet `/login` sayfası
başarılı olmadan Chrome açılmaz. Adres: **http://127.0.0.1:3000**.
Oturum varsa uygulamanın normal yönlendirmesi korunur; otomatik giriş yapılmaz.
Mutex ve süreç kayıtları tekrar tıklamada ikinci servis açılmasını engeller.
Hata penceresi Enter'a basılana kadar açık kalır.

Günlükler ve süreç kayıtları: `%LOCALAPPDATA%\AgNobet\desktop-launcher`.
Betikler `.env`, hesap, kayıt, güvenlik veya mTLS ayarlarını değiştirmez;
migration, seed, worker, ingestion veya capture başlatmaz.
PowerShell ExecutionPolicy yalnız kısayolun süreci için Bypass kullanır;
kalıcı politika değiştirilmez.

Kısayolu yeniden oluşturma:

```powershell
powershell.exe -NoProfile -ExecutionPolicy Bypass -File .\scripts\desktop-launcher\Install-Shortcut.ps1
```
