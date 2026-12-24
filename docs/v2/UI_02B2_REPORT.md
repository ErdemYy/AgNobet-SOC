# UI-02B.2 Raporu

22 Aralık 2026 · Başlangıç `3ee89d5`, uygulama kodu `b7b7af7`. **Uygulandı ve çevrimdışı doğrulandı.** Bu paketle yakalama veya laboratuvar koşusu yapılmadı. Görüntüler kurgulanmış veridendir.

## Beş arayüz sorunu

| # | Önce | Şimdi | Doğrulama |
|---|---|---|---|
| R1 | Ekranda `attack_lab_done` gibi kodlar | Türkçe ve İngilizce neden; bilinmeyen kod "Diğer neden" | Test, sunucu kodundaki her nedeni sözlükte arar |
| R2 | "Kaynak → hedef" içinde ad kesiliyordu | Kod tam, "bu bilgisayar" ikinci satırda | Yeni denetim eski pakette hatayı buldu, yenide 0 |
| R3 | Aynı cihaz sayfaya göre farklı adlanıyordu | Her sayfada aynı 8 haneli kod; yerel uçta "bu bilgisayar" | Birim testi, görüntü |
| R4 | Kayıt varken "Trafik bekliyor" | Kayıt var, pencere yok: "İlk pencere bekleniyor". Kayıt yok: "İlgili trafik bekleniyor" | İki durum ayrı test edildi |
| R5 | Normal senaryo saldırı gibi anlatılıyordu | "Normal trafik senaryosu yalnız olağan istekler üretir; saldırı içermez" | Test, TR ve EN |

Satır ayrıntısındaki "Değerlendirme" alanı geçerli pencere olup olmadığını söyler. "Çalışıyor" tespit başarısı iddiası değildir.

## Beacon kapasitesi

`live_ids.py` durum çıktısına `ownTable {kind, items, limit}` eklendi. Arayüz `12 / 4.096 · kendi tablosu · %0,3` yazar; ortak havuz ayrı gösterilir. Kapasite kaybı ayrı sayaçtır: dolu tablo kayıp demek değildir. Alan yoksa veya bozuksa değer gösterilmez. Kararlar değişmedi: [eşlik raporu](ENGINE_DECISION_PARITY_REPORT.md).

## Oturum bitiş nedenleri

| Tür | Kod |
|---|---|
| Başarıyla tamamlandı | `attack_lab_completed` |
| Kullanıcı durdurdu | `user_stopped` |
| Uygulama kapatıldı | `server_shutdown` |
| Yetkili oturum sona erdi | `session_ended` |
| Kaynak sınırı | `resource_pressure`, `packet_rate_limit`, `capture_limit` |
| Yakalama hatası | `capture_*`, `watchdog_timeout`, `attack_lab_failed` |
| Güvenlik koşulu | `guard_unavailable`, `network_changed`, `npcap_unavailable` ve benzerleri |

Durdurma isteği trafik bittikten sonra gelirse neden referans günlüğünden okunur. Kanıt yoksa `attack_lab_done` kalır ve "nedeni kaydedilmemiş" yazar. Eski kayıtlar da böyle okunur. Güvenlik denetimleri değişmedi.

## Sayfa uzunluğu (G16, G17)

Aynı araç, kurgulanmış etkin oturum:

| Sayfa | UI-02B.1 | rc.1 | Hedef |
|---|---:|---:|---:|
| Komuta Merkezi, telefon | 2.235 | 1.724 px | 1.700, **24 px aşıldı** |
| Canlı trafik, telefon | 6.000 | 4.628 px | — |
| Canlı trafik, masaüstü | 5.389 | 3.884 px | 3.600, **284 px aşıldı** |
| Komuta Merkezi, tablet | 1.805 | 1.805 px | Değişmedi |

Telefonda durum ve ana sayılar ilk ekranda. İkincil tablolar kapalı bölümde ve başlıkta sayıları görünür. Çalışan laboratuvar koşusunda senaryolar açılır; Durdur düğmesi hiçbir bölümde gizlenmez.

## Testler

| Kontrol | Sonuç |
|---|---|
| TypeScript, ESLint, kontrast | Geçti |
| Vitest | 844/844 |
| Üretim derlemesi ve Windows standalone | Geçti |
| Windows arka ucu | 894 geçti, 19 atlandı |
| Araştırma ve sözleşme | 394 geçti |
| Kök testler, servis gerektirmeyenler | 693 geçti; 279 test seçilmedi |
| Yerleşim, 93 görüntü | Taşma, kesilme, üst üste binme, küçük hedef 0 |
| Paket | [Sürüm raporu](VERSION_2_RC1_REPORT.md) |

**Çalıştırılamadı:** Docker kapalıydı ve başlatılmadı. Tarayıcı E2E (önceki sonuç 187/187), PostgreSQL/Redis testleri ve şifreli geri yükleme testi bu kodla koşmadı. Geri yükleme testi Docker açıkken de güvenlik korumasına takılıyordu.

**Denenmedi:** gerçek telefon veya tablet, Firefox, Safari, ekran okuyucu, gerçek koşuda yeni bitiş nedenleri.

Yerleşim denetimi artık üst öğenin kestiği metni ve dedektör adıyla durumun çakışmasını da ölçer. Bu çakışma UI-02B.1'in telefon görünümünde vardı, orada raporlanmamıştı.

Önce/sonra görüntüleri *(görsel yerel arşivde)*
