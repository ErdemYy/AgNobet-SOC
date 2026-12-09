# AğNöbet v1.0 ana yürütme raporu

4 Aralık 2026 TRT · `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` · QA çalışma kimliği `a8e9f5e5bc4940b5bd71f1a36a4c405d`. Git index açılışta ve kapanışta boştu. Ham kanıt kökü `%LOCALAPPDATA%\AgNobet\v1-master-qa\a8e9f5e5bc4940b5bd71f1a36a4c405d`.

## Tamamlanan çalışmalar

| Alan | Sonuç | Doğrulama |
| --- | --- | --- |
| A · Kaynak kapsamı | 108/108 tarihsel overlay yolu ve SHA eşleşti. Açılıştaki 113 yol, bu matris ve 4Q'da eklenen beş rapordan oluşuyor. | `overlay-verification.json`, `initial-status.txt`, paketleyici yol kontrolü ve gerçek ardışık CLI çıkışı 3. |
| B · DLQ/ACK | Persister düzeltmesi uygulandı. | Önce 4 FAIL, düzeltme sonrasında 9 hedefli mock PASS. Üç değişen Python dosyasında Ruff, biçim kontrolü ve mypy PASS. |
| C, K · PostgreSQL | Gerçek, izole PostgreSQL 17.12 üzerinde kısmi kabul PASS. | `0011`, ayrı veritabanına restore, `0012`, GIN, transaction rollback, downgrade ve yeniden başlatma. 10 kalıcılık ve 4 correlator testi PASS. |
| D, E, G · Motor, tam lab, 4N | BLOCKED / NOT RUN. | Yerel Docker Linux daemon kapalı. 11 lab politika testi kurulumda aynı Docker erişim hatasıyla durdu. |
| F · SOC ve güvenlik | Kısmi PASS. | PostgreSQL'e bağlı ASGI testinde oturum, kapsam ve kanıt filtreleri. Hedefli Python grubu 101 PASS, bunların dokuzu ilk DLQ kapsamına dahildir. |
| H, I · Windows ve görünüm | Kısmi PASS. | İki PowerShell betiği sıfır parse hatası. Altı Vitest/jsdom dosyasında 143 PASS. Paketleme ve E2E kaynak politikası testlerinde 19 PASS. |
| J · Aday ve yayın | BLOCKED. | RC2 ZIP ve 951 üye doğrulandı. Kaynak kararı taslak ve nihai ZIP yok. |

## Kaynak ve koruma

- Açılışta Windows 11 host toplamı 15,25 GiB, kullanılabilir RAM 8,28 GiB, 16 mantıksal CPU yükü %12 ve C: boş alanı 178,87 GiB idi. İzole PostgreSQL örneklemesinde kullanılabilir RAM 7.810–8.008 MiB, CPU %5–23, en yüksek host commit 11,04 GiB ve commit limiti 21,54 GiB idi. QA PostgreSQL süreçlerinin en yüksek örneklenen toplam working set'i yaklaşık 155 MiB idi. Paylaşılan sayfalar toplama girebilir. Tüm çalışma için kesintisiz tepe sayaç kaydı bulunmuyor.
- Etkin Docker bağlamı `desktop-linux`, beklenen yerel Linux named pipe erişilemedi. `docker-desktop` WSL2 duruyordu. Docker kaynakları oluşturulmadı. Önceki envanterde 25 container, 24 ağ ve 48 volume vardı. Güncel daemon envanteri ile canlı PostgreSQL/Redis kimlikleri doğrulanamadı. Görev mevcut container, ağ, volume veya canlı servis bağlantısı üzerinde işlem yapmadı.
- RC2, Golden PCAP, sekiz model ve iki şifreli yedek açılış ve kapanışta 12/12 SHA eşleşmesi verdi. Golden yalnız bütünlük için okundu. Korunan rollback volume'lerinin güncel durumu daemon yokken ölçülemedi. Açılıştaki 1.058 kaynak dosyasının 1.056'sı byte düzeyinde aynı kaldı. Planlı iki değişiklik `streams.py` ve mevcut stream entegrasyon testi. Yeni DLQ testi ve istenen beş rapor ayrıca eklendi.
- İlk PostgreSQL provası Windows alt süreç çıkış yakalamada takıldı ve QA süreci sahipliği doğrulanarak durduruldu. İkinci provada, restore sonrası ham DDL metni CHECK ifadelerinin eşdeğer tür dönüşümü ve parantez yazımı nedeniyle farklı çıktı. Üçüncü provada yalnız gözlenen bu ifade biçimleri kanonikleştirildi. Katalog sayıları, veri özeti, indeks geçerliliği ve transaction davranışı ayrıca doğrulandı. QA cluster'ları durduruldu. Sentetik dump ve izole veri dizinleri kanıt olarak saklandı.

## Açık işler

4Q kayıtları üzerinden **11 P0 · 5 P1 · 3 P2** açık. Q08'in persister düzeltmesi hazır ve sunucu entegrasyonu bekliyor. Q07'nin izole PostgreSQL kanıtı güncel, canlı kesim ayrı onay bekliyor. Q09'un DB ve UI parçaları koşuldu, tek aday kimliğinde SOC zinciri eksik. Kapı kararları G1 UNVERIFIED, G2 BLOCKED, G3 BLOCKED, G4 BLOCKED, G5 UNVERIFIED, G6 BLOCKED, G7 UNVERIFIED, G8 BLOCKED.

[Kritik düzeltmeler](V1_CRITICAL_FIXES_AND_TEST_EVIDENCE.md) · [Çalışma zamanı ve SOC](V1_REAL_RUNTIME_AND_SOC_ACCEPTANCE.md) · [Aday manifesti](V1_FINAL_CANDIDATE_MANIFEST.md) · [GO/NO-GO](V1_FINAL_RELEASE_GO_NO_GO.md)
