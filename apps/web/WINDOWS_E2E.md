# Windows arayüzünün uçtan uca testleri

Bu testler, Windows için derlenen arayüzü bu depodaki **gerçek yerel API** ile, her koşuda yeni bir geçici profille dener.
API'nin okuduğu trafik kayıtları kurmacadır (`scripts/lab_session/source_server.py`): bağdaştırıcı listesi okunmaz,
yakalama başlamaz, ağa paket gönderilmez. Sonuç arayüzün ve API'nin davranışını gösterir; fiziksel ağ kanıtı değildir.

Kurulu uygulama kapalı olmalıdır; testler aynı iki adresi kullanır (127.0.0.1:47631 ve 47632).

PowerShell, `apps/web` içinde:

```powershell
$env:AGNOBET_WEB_DIST_DIR = ".next-phase5c-0123456789ab"      # .next-phase5c- ve 12 onaltılık karakter
$env:NEXT_PUBLIC_AGNOBET_WINDOWS_LIVE = "1"
$env:AGNOBET_API_INTERNAL_URL = "http://127.0.0.1:47632"
node node_modules/next/dist/bin/next build
$out = "$env:AGNOBET_WEB_DIST_DIR/standalone/apps/web"
Copy-Item -Recurse "$env:AGNOBET_WEB_DIST_DIR/static" "$out/$env:AGNOBET_WEB_DIST_DIR/static"
Copy-Item -Recurse public "$out/public"

$env:AGNOBET_PYTHON = "..\..\.venv-agnobet\Scripts\python.exe"
$env:PW_CHANNEL = "msedge"                                    # isteğe bağlı: kurulu tarayıcı
node node_modules/@playwright/test/cli.js test -c playwright.windows.config.ts
```

| Dosya | Kapsam |
| --- | --- |
| `monitor.spec.ts` | İzleme: başlatma koşulları, durdurma, bağlantı kopması, uyarı, hareket ayarı |
| `screens.spec.ts` | Cihazlar, tehditler, yapay zekâ, veri kaynakları ve yetki sınırları |
| `trials.spec.ts` | Bir modelin hazır bir kayıtta tek seferlik denemesi |
| `replay.spec.ts` | Kaydın oynatılması: hız, duraklatma, ileri atlama, model seçimi, dört ekran boyutu |
| `lesson.spec.ts` | Deneysel canlı analiz: kapalı hâl, yalnız ölçüm, üç model (yalnız testte izinli), hata, ağ değişimi, dokunma |
| `pages.spec.ts` | 20 sayfa, altı ekran boyutu, iki dil, yüzde 200 yakınlaştırma |
| `signin-tablet.spec.ts` | Tabletin eşleşmesi, yalnız okuması ve eşleşmenin kaldırılması |
| `signin.spec.ts` | Oturumu kapatma ve korumalı adresler |

Dosyalar bu sırayla koşar; son iki dosya paylaşılan oturumu kapattığı için sondadır.
