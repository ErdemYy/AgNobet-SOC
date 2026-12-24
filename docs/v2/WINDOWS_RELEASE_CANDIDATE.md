# INTEG-01 · Windows ürün adayı

21 Aralık 2026 · **BUILT_AND_SMOKE_TESTED** · Uygulama kaynağı `9d5e6172fa10e5e712bef917b731da7314124753`

## Teslimat ve doğrulama

Yeni kök dizin `%USERPROFILE%\Documents\AgNobet-kits\INTEG-01`. Eski kitler korundu. `delivery` içinde aşağıdaki dosyalar bulunur.

| Dosya | SHA-256 |
| --- | --- |
| `Agnobet-INTEG-01-Windows.zip` | `a7795f22732e893393ec36417d9e0a5c735ab68fd92bca96fc0f842a13981493` |
| `WINDOWS_LIVE_MANIFEST.json` | `acd52136f27940f2e4589aec4e27903971c5752152d399019ee43547e63b91d8` |

`SHA256SUMS.txt` her iki özeti içerir. ZIP 106.906.588 bayt, manifest dışındaki 3.482 dosya toplam 316.744.260 bayttır. `deploy/professional-live/build.py` paket politikasını, envanteri ve çıkarılan her dosyanın SHA-256 değerini denetledi. Ayrıca arşivdeki manifestin dışarıdaki kopyayla ve temel çalışma zamanı modüllerinin kaynak kodla eşliği kontrol edildi. Paketin izinli iki sentetik PCAP girdisi dışında ham yakalama eklenmedi. Git'e PCAP alınmadı.

## Girdiler

- Next.js Windows standalone üretim çıktısı `apps/web/.next-phase5c-a10000000101`, API hedefi `http://127.0.0.1:47632`, DEMO kapalı. Yeni bağımlılık eklenmedi.
- CPython 3.12.10 gömülü ZIP sabit özetle eşleşti. Bağımlılıklar kilitli CPython 3.12.16 ortamından alındı. Node ve LICENSE.txt önceki yerel v1.6.0 kitinden okundu. İki dosya ve mevcut evaluation.json önceki manifestle karşılaştırıldı.
- Font OFL lisansları ve manifesti, motor yapılandırma sabitleri ve iki modelin sekiz dosyası doğrulandı. Manifestte adında license geçen 33 dosya yolu var. Bu kontroller kapsamlı lisans uygunluk veya imza onayı sağlamaz.
- Mevcut temel Windows ürünü paketlendi. İsteğe bağlı CIC-IDS2017 değerlendirme, showcase ve portscan eklentileri seçilmedi. Görünen kaynak sürümü ve `RELEASE.json` içindeki standart dağıtım adı hâlâ v1.6.0 temeline aittir. Bu adayın gerçek dosya adı ve özeti yukarıdadır. Ürün sürümü yükseltilmedi.

## Çalıştırma

PowerShell ile aşağıdaki komutları kullan. `extracted` doğrulanmış taşınabilir kurulumdur. Başka konuma dağıtımda önce ZIP özetini ve içindeki manifesti doğrula. Ayrı profil kullanımı kurulu ürün verisini korur.

```powershell
Set-Location -LiteralPath "$env:USERPROFILE\Documents\AgNobet-kits\INTEG-01"
Get-FileHash -Algorithm SHA256 -LiteralPath '.\delivery\Agnobet-INTEG-01-Windows.zip'
& '.\extracted\Agnobet-Professional-SOC.cmd' --profile "$env:LOCALAPPDATA\AgNobet\INTEG-01"
```

İlk açılışta parolalar yalnız yerel terminalde bir kez gösterilir. Giriş adresi `http://127.0.0.1:47631/login`. Varsayılan hedef `/command-center`. Denemeyi fiziksel bağdaştırıcı seçmeden yap. Terminalde Ctrl+C ile kapat.

## Gerçekleştirilen kontrol

Paketten çıkarılan gömülü Python ile `app/launch.py --no-browser --profile <yeni geçici dizin>` çalıştı. Başlatıcı paket içindeki Node ve standalone server.js dosyasını kullandı. Chromium ile yönetici girişi, Komuta Merkezi, V2 HTTP, SSE, canlı trafik ve model ekranı kontrol edildi. Durum `idle`, kalite örneği null, otomatik başlatma kapalı, fiziksel kapı `BLOCKED`. CSRF korumalı yönetici kapatma yanıtı 204 ve süreç çıkışı 0 oldu.

Model ekranı *(görsel yerel arşivde)* iki deneysel modelin doğrulanmış dosyalarını, uyumsuz canlı özellik şemasını, geçilmeyen veri kapılarını ve aktivasyon engelini gösterir. Raporlardan okunan test PR-AUC değerleri bro için 0,77381 ve csv için 0,93341. Canlı veri başarımı ölçülmedi.

Masaüstü kısayolu, sistem geneli kurulum, temiz ikinci cihaz, kod imzası, gerçek yakalama ve uzun süreli çalışma doğrulanmadı. Dağıtım veya üretim onayı verilmedi.
