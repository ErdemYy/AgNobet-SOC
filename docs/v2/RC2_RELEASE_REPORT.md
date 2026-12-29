# RC2 Sürüm Raporu

23 Aralık 2026 · Başlangıç `40866eb`, paketin kodu `d2ae2e8`. **Dört arayüz sorunu düzeltildi, çevrimdışı doğrulandı.** Bu görevde yakalama ve laboratuvar koşusu yapılmadı. Sürüm adayıdır, üretim onayı yoktur.

**Sonraki düzeltme:** [gerçek koşuda](RC2_ACCEPTANCE_REPORT.md) telefondaki sayfa 4.376 değil 6.615–6.761 px ölçüldü. Aşağıdaki uzunluklar yalnız Senaryolar bölümü kapalıyken geçerlidir.

## Dört düzeltme

| # | Önce (rc.1) | Şimdi (rc.2) | Ölçüm |
|---|---|---|---|
| Dedektör durumu | İki sayfa ayrı ayrı, 10 ve 3 saniyede bir okuyordu | Tek ortak kaynak; izleme sürerken 2, kapalıyken 10 saniyede bir. Okuma saati görünür, geciken veri "Veri bayat" olur | Yan yana iki pencerede en uzun uyuşmazlık **7,2 sn → 0,1 sn altı** (45 sn izleme) |
| Beacon kapasitesi | 1 / 4.096 "%0"; ölçülmeyen ve okunamayan "Ayrı tablo" | "%0", "<%0,1", "Ölçülmüyor", "Bilinmiyor" ayrı. Dolmayan tablo "%100" yazmaz | TR ve EN test edildi |
| Telefonda canlı sayfa | Test sürerken 6.807 px, Durdur sayfanın altında | **4.376 px**. Alt çubukta durum, hız, paket, sensör, açık alarm ve Durdur hep görünür | 390, 360 ve 820'de üç kaydırma konumunda Durdur erişilebilir |
| Durdurma | Eski metin kalıyordu; başarısız istek görünmüyordu | Hemen "Durduruluyor…"; "Durduruldu" yalnız sunucu durumu doğrulayınca. Tek istek gider | Metin 14 ms'de değişti; üç basışta 1 istek |

Durdurma hataları üç ayrı metindir: sunucu reddetti, bağlantı yok, 30 saniyede onay gelmedi. Üçünde de yeniden denenebilir. Sunucudaki kapanış mekanizması değişmedi.

**Bilinmesi gerekenler**

- İzleme sürerken durum istekleri arttı: Komuta Merkezi saniyede 0,1'den 0,5'e, canlı sayfa 0,3'ten 0,5'e. Sınır saniyede 10. Yeni SSE bağlantısı yok.
- Hiçbir bölüm silinmedi. Telefonda protokol, kaynak → hedef ve oturum akışı da artık kapalı başlar; sayıları başlıkta görünür.
- 820 px tablette sayfa 6.852'den 6.069 px'e indi; tablolar açık kaldığı için telefondaki kadar kısalmadı.
- Görüntü incelemesi ilk derlemede bir hata buldu: durdurma onaylandıktan sonra çubuk "Test sürüyor" diyordu. Düzeltildi, kalıcı testi eklendi, paket yeniden derlendi.

## Paket

`%USERPROFILE%\Documents\AgNobet-kits\RC2\delivery\Agnobet-2.0.0-rc.2-Windows.zip` · 3.491 dosya

- SHA-256: `6f7188c6c3faadfa7360d4b74365b8a6c59946bd2af7dd48fbf78a6d53910d7f`
- Manifest: `58d355615b246211e50f9e6cf6a44fa3950f4467da68ac006b6c0cb6e7b9fd48`

| Kontrol | Sonuç |
|---|---|
| Manifest, arşiv ve açılmış klasör | 3.491 / 3.491 eşleşti |
| Sürüm: arayüz, sunucu, `RELEASE.json`, manifest, arşiv adı | Hepsi `2.0.0-rc.2` |
| Temiz profil, yönetici ve analist girişi, kapanış, yeniden başlatma | Geçti |
| Yetki ayrımı | Analistin kullanıcı, laboratuvar ve ağ yetkisi istekleri 403 |
| REST ve SSE | Aynı veri biçimi; oturum başına 2 akış, üçüncüsü 429 |
| rc.1 ve UI-02B.1 profil kopyaları | Açıldı; koşu kayıtları görünüyor ve değişmedi, asıl profillere dokunulmadı |
| rc.1'e göre fark | Python dosyası farkı **0**; yalnız web dosyaları, `RELEASE.json` ve manifest |

API sözleşmesi, dedektör ve model sürümleri değişmedi. rc.1 paketi, kabul kanıtları ve `final-2` mührü aynı.

[Regresyon](RC2_REGRESSION_REPORT.md) · [Görsel karşılaştırma](RC2_VISUAL_COMPARISON.md) · [Python ortamı](RC2_ENVIRONMENT_AUDIT.md) · [Sürüm notları](RC2_WINDOWS_RELEASE_NOTES.md) · [LIVE-03 kartı](LIVE_03_ACCEPTANCE_CARD.md)

## Kalan riskler

1. rc.2 ile gerçek loopback koşusu yapılmadı. Durdurma ve telefon düzeni kurgulanmış kayıtlarla, laboratuvar durumu taklit edilerek doğrulandı.
2. Şifreli yedekten geri yükleme hâlâ doğrulanmadı (Windows paketini ilgilendirmez).
3. Tespit başarısı ve fiziksel ağ ölçülmedi.
4. Gerçek telefon, Firefox, Safari ve ekran okuyucu denenmedi.
5. rc.1'deki CPU artışının nedeni hâlâ ayrılmadı ([B5](RC2_BACKLOG.md)). rc.2'nin CPU kullanımı ölçülmedi.
6. Zafiyet taraması ve Suricata/Zeek konteyner testleri koşmadı.
