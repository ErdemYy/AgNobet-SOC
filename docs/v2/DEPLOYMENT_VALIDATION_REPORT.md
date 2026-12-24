# INTEG-02 · Windows paket doğrulaması

21 Aralık 2026 · Windows 11 AMD64 · Uygulama kaynağı `534e155d7f1255eae421fa5d3186b4ec4fb863ad`

**WINDOWS_PACKAGE_STATUS = BUILT_AND_SMOKE_TESTED** · İkinci fiziksel cihaz **NOT_VERIFIED**

## Teslimat

`%USERPROFILE%\Documents\AgNobet-kits\INTEG-02\delivery`

| Dosya | SHA-256 |
|---|---|
| Agnobet-INTEG-02-Windows.zip | `19e4bd6d2e5916082cc12b8d69992e9ba4479cc4ccba177e515ce6b59db0b52d` |
| WINDOWS_LIVE_MANIFEST.json | `486fea45f6b2124bcbb99f4389fd2479a4b806cb9ff6ab6ce8784e92728e2aca` |

`SHA256SUMS.txt` iki özeti içerir. ZIP 106.906.459 bayt. 3.482 yük dosyası toplam 316.744.197 bayt. Manifest arşiv içindekiyle aynı. `deploy/professional-live/build.py` paket politikasını, arşiv envanterini ve çıkarılan dosyaları doğruladı. Yalnız izinli iki sentetik PCAP var. [INTEG-01](WINDOWS_RELEASE_CANDIDATE.md) ZIP ve manifest özetleri de eşleşti. Eski teslimat üzerine yazılmadı.

### Derleme ve sınırlar

- Next.js Windows standalone dizini `apps/web/.next-phase5c-a20000000202`. DEMO kapalı. Paket içindeki Node, server.js ve gömülü CPython 3.12.10 kullanıldı. Gömülü ZIP sabit özeti geçti. Python paketleri 3.12.16 ortamından alındı. Node, lisansı ve evaluation.json doğrulanmış INTEG-01 girdilerinden okundu.
- İki manifest arasındaki eklenen, kaldırılan veya özeti değişen 963 yolun tamamı `app/web` altında. İki modelin sekiz dosyası ve backend aynı. Model durumları deneysel, dosyalar doğrulanmış, özellik şeması uyumsuz ve aktivasyon engelli.
- Mevcut ürün sürümü v1.6.0 ve RELEASE.json temel dağıtım adı korundu. Adayı klasör, arşiv adı ve özetle ayırın. Kod imzası, tam lisans incelemesi, sistem geneli kurulum, uzun süreli çalışma ve düşük kaynak kabulü bu kontrolün dışında.

## Aynı bilgisayarda paket denemesi

Çalıştırma kökü `%USERPROFILE%\Documents\AgNobet-kits\INTEG-02\extracted`. Gömülü `app\python\python.exe -B app\launch.py --no-browser --profile <ayrı-profil-dizini>` kullanıldı. Kurulu kullanıcı profiline erişmeden geçici bir **uygulama profili** oluşturuldu. Yeni Windows hesabı veya temiz ikinci cihaz denenmedi.

| Kontrol | Gözlem |
|---|---|
| Port çakışması | Testin kendi dinleyicisi 127.0.0.1:47631'i tutarken başlatıcı WinError 10048 ve kod 1 ile durdu. Dinleyici bırakılınca ürün aynı portta açıldı. |
| Oturum ve arayüz | Chromium ile analist ve yönetici ayrı ayrı giriş yaptı. Varsayılan hedef /command-center. Arayüz 127.0.0.1:47631, özel API 127.0.0.1:47632. |
| HTTP ve SSE | V1 anlık yanıt, V2 rol ve kalite alanları, Komuta Merkezi ve Canlı Trafik akış bağlantısı görüldü. Çalışan fiziksel oturum yok. |
| Yakalama | idle, örnek null, autoStart false, fiziksel kapı BLOCKED. Npcap yapılandırmasına dokunulmadı. |
| Kapanış | Oturum ve CSRF ile analist 403, yönetici 204. Başlatıcı çıkışı 0. Sonraki açılışta her iki port yeniden bağlanabildi. |
| Görsel kontrol | 390×844 analist ve 1440×900 yönetici görünümünde üç sayfada belge genişliği taşması 0 piksel. Türkçe boşta açıklaması çizginin ölçüm yokluğunu anlattığını gösterdi. |

İlk INTEG-01 denemesinde ilk giriş öncesi ve sonraki accounts.json özetlerini karşılaştıran yerel doğrulama başarısız oldu. Sunucu başarılı girişte last_login_at alanını güncelliyor. Tekrar denemesinde her temiz kapanıştan sonraki tam dosya özeti bir sonraki girişten **önce** karşılaştırıldı. Ayrıca önceki denetim satırlarının içerikleri ve her iki parolanın çalışması kontrol edildi.

### Geri dönüş

Aynı geçici profille **INTEG-02 → INTEG-02 → INTEG-01 → INTEG-02** sırası tamamlandı. Eski ZIP yeni geçici dizine açıldı. Dört açılışta da iki rol giriş yaptı ve dört süreç kod 0 ile kapandı. Denetim kayıtları sırasıyla 2, 4, 6 ve 8 oldu. Her geçişte önceki satırlar ve hesap dosyası özeti korundu. Her iki paketin 3.482 dosyası kullanım sonrasında yeniden doğrulandı.

Sonuç yalnız bu iki aday, mevcut profil şeması ve giriş denetim kayıtları için geçerlidir. Kullanıcının mevcut kurulumunda geri dönüş yapılmadı. Gerçek yakalama geçmişi ve farklı sürümler arasında veri göçü denenmedi.

### Görsel kanıt

Komuta Merkezi *(görsel yerel arşivde)* · Canlı Trafik *(görsel yerel arşivde)* · Makine Öğrenmesi *(görsel yerel arşivde)*

Test PR-AUC araştırma metriği olarak etiketli. “LLM etkin değil” görünür. Canlı doğruluk ölçülmedi. Küçük ekran görüntüleri Chromium görünüm alanından alındı. Görsel kabul kullanıcıya ait.
