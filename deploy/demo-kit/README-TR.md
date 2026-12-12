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
3. **Sunum rehberini okuyun:** `docs/SUNUM-REHBERI-TR.md` (10–15 dakikalık akış).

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
| `evidence/` | Windows rc2 kabulünden kanıt manifestleri (paket hash'i, temiz kurulum, paket kapıları) |
| `presentation/` | Ayrıntılı Demo Studio rehberi ve soru-cevap (Markdown ve HTML) |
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
- **UDP/ICMP flood ve izole canlı PortScan:** Bu senaryoların PCAP'i yoktur.

`reports/` klasöründeki faz raporları yazıldıkları tarihin kaydıdır ve değiştirilmemiştir. Lisans konusunda güncel ve bağlayıcı açıklama `docs/LISANS-VE-VERI-KAYNAKLARI-TR.md` belgesidir.
