# UI-03 · Giriş, Tanıtım ve Eski Arayüz Temizliği

23 Aralık 2026 · `VISUAL_ACCEPTANCE`: **kullanıcıda, verilmedi.**

## Envanter ve sonuç

| Alan | Bulunan | Yapılan |
|---|---|---|
| Giriş | Siyah/mor tema, hareketli çizim, girişten önce "Kısıtlı mod" bilgisi | V2 paleti, sabit çizim, dar ekranda form ilk sırada. Sistem durumu girişten önce istenmiyor |
| İlk açılış | Yok | Dört adımlı tanıtım, `/welcome` |
| 404 | Next.js varsayılanı, İngilizce | TR/EN sayfa |
| Beklenmeyen hata | Yok | `error.tsx`, `global-error.tsx`. Yalnız hata kodu gösterilir, ileti gösterilmez |
| Sunucu kapalı, oturum bitti, yetki yok | Eski üst çubuk ve düğmeler; geri dönüş `/telemetry` | V2; geri dönüş Komuta Merkezi. Oturum bitince sayfanın filtreleri korunur |
| Ana sayfa | Siyah/mor palet; "Panele git" → `/telemetry` | V2 paleti; `/command-center`. Yerleşim aynı |
| Sayfa başlıkları | `SOC.01`, `T.01 / FAZ 1`, `A.02` gibi kodlar | Kaldırıldı |
| Slogan | "Güvende kal" (kanıtlanamaz) | "Ağınızı izleyin, tehditleri inceleyin." |
| Tehdit İstihbaratı (Windows) | Tek satır "desteklenmiyor" | Neden ve gidilecek yer |
| Canlı trafik, Model laboratuvarı | Sekme başlığı yok | Eklendi |
| Simge, tema rengi | Mor/siyah | V2 |
| Başlatıcı | Ham İngilizce hata; çift tıklamada pencere hemen kapanıyor | Ne yapılacağını söyleyen TR/EN metin; pencere açık kalıyor |

Uyumluluk yolları (`/overview`, `/telemetry` ve diğerleri) çalışmaya devam eder.

## Giriş

Durumlar: gönderiliyor, 4 sn'yi aşan gecikme, hatalı bilgi, deneme sınırı, bağlantı yok, oturum süresi doldu. Hesabın var olup olmadığı anlaşılmaz. Aynı anda iki gönderim tek istek olur. Şifre istekten sonra bellekten silinir; betik yüklenmeden form gönderilemez.

## Tanıtım

- Yalnız hesabın **ilk** girişinde açılır. Bunu sunucu söyler: giriş yanıtındaki yeni `first_login` alanı. Alan yetki vermez.
- "Sonra" veya bitirme sonrası kendiliğinden açılmaz. Ayarlar → Tanıtım ve hazırlık ile yeniden açılır.
- Adım adrestedir: geri, ileri ve yenileme çalışır. Yarım kalırsa sonraki girişte aynı adımdan sürer.
- İstenen sayfa korunur; site dışı adres Komuta Merkezi'ne döner.
- Tarayıcıda yalnız adım numarası ve durum, rastgele hesap kimliğiyle saklanır.
- Yalnız okur: izleme başlatmaz, bağdaştırıcı taramaz, ayar değiştirmez.

## Doğrulama

Ürünün kendi sunucusu ve tarayıcıyla (`scripts/lab_session/entry.cjs`): 7 çözünürlük, %125 ve %150 yakınlaştırma, klavye sırası, odak, TR/EN, iki rol, kesinti ve yeniden giriş.

| Kontrol | Sonuç |
|---|---|
| Yatay taşma | 0 |
| Betik ve CSP hatası | 0 |
| Dış istek | 0 |
| Tanıtımın gönderdiği yazma isteği | 0 |
| Tarayıcı depolamasında parola | Yok |
| Kontrast çiftleri (`v2_contrast.mjs`) | Hepsi geçti |

Giriş uç noktasının hata yanıtları görüntü için tarayıcıda taklit edildi; sunucunun gerçek sınırı ayrı testlerdedir. Hata ekranı bilerek oluşturulan bir betik hatasıyla açıldı.

## Kalanlar

- Eski modül sayfalarında (genel bakış, sensörler) bazı küçük bağlantılar telefonda 36 px'in altında. rc.2'den beri böyle.
- Analistin Ayarlar bölümünde yalnız bu tanıtım var; kullanıcı kendi şifresini değiştiremez. Yeni uç eklenmedi.

Görüntüler: screenshots/ui-03 *(görsel yerel arşivde)*
