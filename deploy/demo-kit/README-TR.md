# AğNöbet Demo Kit (USB)

AğNöbet bitirme projesi sunumu için hazırlanmış, **çevrimdışı** kullanılabilen sunum paketidir. Sunum yolu internet ve gerçek ağ yakalaması gerektirmez; aynı adımlar her seferinde aynı sonucu verir.

> **Önemli:**
> - **Uygulama kitte yok:** Bu kit uygulamayı, Suricata'yı veya Zeek'i USB'den **çalıştırmaz**. AğNöbet Windows paketi sunum bilgisayarında ayrıca kurulu olmalıdır.
> - **Kayıtlı sonuçlar etiketlidir:** Motorlar kurulu değilse Demo Studio önceden kaydedilmiş analiz sonuçlarını **açıkça bu etiketle** gösterir.
> - **Gizli veri yok:** Kitte parola, token, kullanıcı profili veya gerçek SOC verisi yoktur.

## Başlarken

1. **Kiti doğrulayın.** Sonuç `Sorunlu: 0` olmalıdır:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
   ```
2. **Bilgisayarı kontrol edin.** Bu kontrol salt okunurdur ve hiçbir şeyi başlatmaz:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
   ```
3. **Sunum rehberini okuyun:** `docs/SUNUM-REHBERI-TR.md` (10–15 dakikalık akış) ve hocanın önünde test için `presentation/HOCA_SUNUM_ADIMLARI_TR.md`.

## Uygulamanın kurulumu (v1.4.0)

USB'de kit klasörünün yanında `Agnobet-SOC-Delivery-v1.4.0-Windows.zip` ve SHA-256 dosyası bulunur.

1. ZIP'in hash'ini kontrol edin; değer `evidence/Agnobet-SOC-Delivery-v1.4.0-Windows.zip.sha256` ile aynı olmalıdır:
   ```powershell
   Get-FileHash .\Agnobet-SOC-Delivery-v1.4.0-Windows.zip -Algorithm SHA256
   ```
2. ZIP'i yerel diske açın (USB'den çalıştırmayın).
3. Masaüstü kısayolu için açılan klasörde bir kez çalıştırın:
   ```powershell
   .\Agnobet-Professional-SOC.cmd --install-shortcut
   ```
4. **AgNobet SOC** kısayoluyla açın. Parolalar yalnız ilk açılışta bir kez gösterilir; unutulursa `--reset-password admin`.

## Tablet ile takip (isteğe bağlı)

USB'de `AgNobet-Tablet-v1.4.0.apk` de bulunur; hash'i `evidence/AgNobet-Tablet-v1.4.0.apk.sha256` dosyasındadır. Tablet, bilgisayardaki arayüzün aynısını Özel Wi-Fi üzerinden şifreli ve **yalnız izleme** amaçlı gösterir.

1. APK'yı tablete kopyalayıp kurun (bilinmeyen kaynaklardan yükleme izni gerekir).
2. Bilgisayarda Yönetim → **Tablet ile takip** → **Köprüyü aç**. Windows Güvenlik Duvarı sorarsa yalnız **Özel ağlar** için izin verin.
3. Tablette uygulamayı açın, ekrandaki **adres** ve **sertifika kodunu** girin.
4. Bilgisayarda **Eşleştirme kodu oluştur**; 8 haneli kodu tablette girin. Ardından tablette analist hesabıyla oturum açın.

Köprü yalnız Windows'un Özel olarak işaretlediği ağda açılır; okul veya kampüs gibi Ortak ağlarda açılmaz. Orada kendi telefonunuzun etkin noktasını kullanın.

## İçerik

| Yol | İçerik |
|---|---|
| `docs/SUNUM-REHBERI-TR.md` | Adım adım 10–15 dakikalık sunum akışı (HTML kopyası da var) |
| `docs/DEMO-STUDIO-KULLANIM-TR.md` | Demo Studio bölümleri (A–G) ve kullanım talimatı |
| `docs/KAYIT-VE-SENARYO-KATALOGU-TR.md` | 10 senaryo ve 5 kayıt; hash, boyut, kaynak ve kitte olup olmadığı |
| `docs/GERCEK-VE-KAYITLI-ANALIZ-TR.md` | Gerçek analiz, kayıtlı analiz, offline replay ve Shadow Mode farkları |
| `docs/LISANS-VE-VERI-KAYNAKLARI-TR.md` | Lisans ve veri kaynakları; CIC-IDS2017 atfı ve neden kitte PCAP olarak bulunmadığı |
| `pcap/` | `RECORDINGS.json` (5 kaydın pinleri ve metadata'sı), CIC-IDS2017 atıf metni ve izinli PCAP dosyaları |
| `scenarios/scenarios.json` | Senaryo tanımları (makine okunur) |
| `fallback/` | Hash ile sabitlenmiş kayıtlı analiz sonuçları ve SHA-256 değeri |
| `evidence/` | v1.4.0 paket ve tablet APK hash'leri, derleme özeti, izole lab kabulü (22/22), gerçek ağda durdurma yolları, rc2 paket kapıları |
| `presentation/` | Ayrıntılı Demo Studio rehberi, soru-cevap ve hoca sunum adımları (Markdown ve HTML) |
| `reports/` | İlgili faz raporları |
| `scripts/` | `verify-kit.ps1` (hash kontrol aracı), `check-readiness.ps1` (salt okunur hazırlık kontrolü) |
| `MANIFEST-SHA256.txt` | Kitteki her dosyanın SHA-256 değeri |

## Kayıtlar hakkında kısa not

- **Sentetik lab kayıtları:**
  - Projenin kendi deterministik üreteçleriyle oluşturulmuştur.
  - **Gerçek saldırı kaydı değildir.**
  - Kitte PCAP olarak vardır.
- **CIC-IDS2017 kesitleri:**
  - Kamu veri setinden alınmıştır.
  - Yayıncı sayfası atıf istiyor ancak yeniden dağıtım hakkında bir ifade içermiyor. Bu nedenle kitte **yalnız hash ve atıf bilgisi** vardır.
  - Yeni Windows paketine de konmaz; uygulamada "Dağıtıma dahil değil" olarak görünür ve replay düğmeleri pasiftir. Suricata/Zeek analizi gibi sunulmaz.
- **UDP/ICMP flood:** PCAP'i yoktur; yalnız pencere değerlendirme kanıtı vardır.
- **İzole canlı PortScan:** Gerçek loopback yakalamasıyla doğrulandı (`evidence/lab-acceptance.json`, 22/22), ancak paket diske yazılmadığı için PCAP'i yoktur.

`reports/` klasöründeki faz raporları yazıldıkları tarihin kaydıdır ve değiştirilmemiştir. Lisans konusunda güncel ve bağlayıcı açıklama `docs/LISANS-VE-VERI-KAYNAKLARI-TR.md` belgesidir.
