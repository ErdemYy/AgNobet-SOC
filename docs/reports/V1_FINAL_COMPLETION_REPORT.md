# AĞNÖBET v1.0 — MAXIMUM VERIFIED COMPLETION / REMAINING RELEASE BLOCKERS

**4 Aralık 2026 · Yerel v1.0 NO-GO · Production NO-GO**

PostgreSQL 17.6 üzerinde yeni bir `0012` veritabanından `pg_dump` alındı ve bağımsız bir QA instance’ına geri yüklendi. Restore sonrasında 40 tablonun içerik özetleri, 41 doğrulanmış FK, GIN indeksi ve gözlem–kanıt ile hata–audit ilişkileri eşleşti. Redis 8.4.8’de restore edilen PostgreSQL’e aynı gözlemin yeniden teslimi veriyi çoğaltmadı. Çelişkili teslim kayda alındı, tek DLQ girdisi oluşturdu ve pending sıfır kaldı. [Teknik kabul](V1_FINAL_TECHNICAL_ACCEPTANCE.md)

Gerçek PostgreSQL ve Redis ile 11 hedefli API güvenlik testi geçti. Yerel Windows Chrome’da 5 açık landing erişilebilirlik testi ve 91 Web bileşen testi geçti. Windows launcher ve kısayol betikleri statik olarak doğrulandı. [Test matrisi](V1_FINAL_TECHNICAL_ACCEPTANCE.md)

Adaptif kaynak politikası ayrı Windows ve WSL ölçümlerinden aşama bütçesi çıkarır. Gerçek PostgreSQL/Redis QA’ı 6 GiB’ın altında başlatıldı. Bir önceki koşuda host paging eşiği aşıldığında QA durdu ve geçici kaynaklar temizlendi. Docker veri diskinin ext4 mount’u `noquota` raporladı. Motor çıktısı için doğrulanmış ext4/XFS hard kota bulunamadığından motor ve Golden PCAP kabulü başlatılmadı. [Adaptif kaynak kabulü](V1_ADAPTIVE_RESOURCE_ACCEPTANCE.md)

QA sonunda 25 önceki container tam kimlikleriyle ve 48 önceki volume adlarıyla eşleşti. Koşu etiketli container kalmadı. 24 ağ içindeki tek kimlik farkı varsayılan Docker bridge idi. Eski AFET360 referansı hâlâ katalog dışında ve `INVENTORY_DELTA_UNRESOLVED` açık. Başlangıçtaki 1.076 dosya, Git index ve korunan 12 artefaktın SHA-256 değerleri eşleşti. [Temizlik ve karşılaştırma](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/final-comparison.json) · [Korunan artefaktlar](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70/protected-after.json)

| Sürüm işini durduran kabul | Neden | Aynı makinede durum |
| --- | --- | --- |
| Final aday kimliği, Windows ZIP ve installer smoke | Kesin kaynak ve SHA-256 izin listesi onaylanmadı. | Onaylı seçkiyle izole dizinde üretilebilir. |
| Suricata, Zeek, Golden ve PCAP’tan başlayan SOC zinciri | Motor çıktısı için hard kota, guest attester ve motor lease kabulü açık. | Doğrulanabilir ayrı kota alanı sağlanırsa yeniden değerlendirilebilir. |
| Tam 4M ve 4N | Legacy kabulü eksik. 4N çalıştırma onayı açık. | Kaynak, çıktı ve kapsam kapıları karşılanırsa değerlendirilebilir. |
| Bağımsız Windows 11 kurulumu | Ayrı yetkili PC veya VM mevcut koşuda yoktu. | Aynı Windows oturumunda bağımsızlık ölçütü karşılanmaz. |
| Canlı bakım, dayanıklılık ve sürüm kararı | Canlı bakıma yetki, aday rollback’i, AT/fiziksel cihaz ve yayın onayı açık. | Her işlem kendi kabulü ve yetkisiyle yürütülür. |

Final aday yolu ve SHA-256 oluşmadı. Sonraki kullanıcı kararı, final Windows adayının kaynak seçkisi. İki seçenek ve bekleyen paket kapıları karar belgesinde. [Sürüm kararı](V1_FINAL_RELEASE_DECISION.md)

Ham kanıtlar [izole QA dizininde](C:/Users/Erdem/AppData/Local/AgNobet/v1-final-qa-81e79187dd934e8d9dcf44d97a46ab70).
