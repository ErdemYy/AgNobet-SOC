# AğNöbet v1.0 GO/NO-GO

**AĞNÖBET v1.0 — MAXIMUM SAFE COMPLETION ACHIEVED / RELEASE NO-GO**

4 Aralık 2026 TRT · Yerel kaynak `main` / `899eb486c876b1bef73df699e1fc4a7079c294c5` ve persister düzeltmesi · QA `a8e9f5e5bc4940b5bd71f1a36a4c405d`. Yeni bir sürüm adayı oluşturulmadı. Production kararı ayrı kapsamda NO-GO.

| Kapı | Durum | Eldeki kanıt ve eksik koşul |
| --- | --- | --- |
| G1 · Kimlik ve bütünlük | **UNVERIFIED** | RC2'nin 951 üyesi, 108 overlay yolunun mevcut SHA'ları, iki lockfile özeti ve korunan 12 dosya doğrulandı. Final kaynak onayı, dondurulmuş kimlik ve final paket doğrulaması açık. |
| G2 · Kaynak ve izolasyon | **BLOCKED** | Windows kaynakları ölçüldü. Docker Desktop kapalı. Güncel daemon/guest envanteri, kota ispatı, bağımsız controller admission ve runtime sahipliği bekliyor. |
| G3 · Gerçek motor ve offline ingest | **BLOCKED** | Golden hash eşleşti. Motor pilotu, paralel Golden, normalizasyon ve queue handoff gerçek çalıştırılmadı. Ardışık giriş çıkış 3 ile kilitli. |
| G4 · Kalıcılık ve kurtarma | **BLOCKED** | İzole 17.12 PostgreSQL `0011/0012`, backup/restore, GIN, rollback ve restart PASS. Gerçek Redis/ACL, üretimle aynı 17.6 profilinde cross-store replay, DLQ/ACK ve ayrı canlı kesim açık. |
| G5 · Güvenlik ve SOC | **UNVERIFIED** | Gerçek DB üzerinde ASGI/API kapsamı, correlator ve güvenlik parçaları geçti. Gerçek PCAP → BFF/UI/Yörünge zinciri, iki Redis grubu, tarayıcı RBAC ve 4N kanıtı açık. |
| G6 · Bağımsız Windows | **BLOCKED** | Başlatıcı parse kontrolü PASS. Yetkili bağımsız Windows 11 hedefi ve kurulum izni yok. |
| G7 · Erişilebilirlik ve dayanıklılık | **UNVERIFIED** | 143 jsdom testi PASS. Final tarayıcı, WebGL/fiziksel cihaz, manuel erişilebilirlik ve kuyruk yük ölçümleri açık. |
| G8 · Yayın ve rollback | **BLOCKED** | QA PostgreSQL rollback ve restore kanıtı var. Final ZIP, aynı adayda tüm kabul, release rollback mutabakatı ve açık yayın onayı bekliyor. |

## Açık kayıtlar ve onay kapsamı

**11 P0, 5 P1, 3 P2.** Q01–Q11 açık. Q07, Q08 ve Q09 kısmi kanıt aldı. Q12–Q16 ile Q17–Q19 için ilgili final koşulları açık. Persister kusurunun mock düzeyindeki kapanışı, Q08'in gerçek Redis ve cross-store kabulünü tamamlamıyor. DB tarafında farklı stream'lerde aynı ID'nin hata satırı çakışması ile aynı event ID/farklı içerik ve detector DLQ tekrar davranışı ayrıca açık. [4Q'dan gelen kayıtlar](V1_REMAINING_EXECUTION_QUEUE.md) · [Fault matrisi](V1_CRITICAL_FIXES_AND_TEST_EVIDENCE.md)

- **Docker Desktop açılışı.** Geçmiş kanıt restart politikasının mevcut servisleri otomatik kaldırabildiğini gösteriyor. Ayrı açılış yanıtı bekleniyor. Sonraki QA kaynakları benzersiz sahiplik ile ve ilgili admission kapıları geçince kullanılabilir.
- **Canlı bakım.** Canlı PostgreSQL `0012`, canlı Redis değişikliği ve canlı backup/restore kesimi ayrı açık onay ve taze preflight gerektiriyor. Windows/WSL mount ve quota ayar değişiklikleri ayrı yetki gerektiriyor.
- **Kurulum ve yayın.** İkinci Windows hedefi veya yeni VM için ayrı kurulum yetkisi, paket için kaynak kapsamı onayı, Git commit/push/tag ve yerel v1.0 yayını için ayrı açık onay gerekli.

QA PostgreSQL penceresinde 7.810 MiB en düşük kullanılabilir RAM, yaklaşık 155 MiB en yüksek örneklenen QA PostgreSQL working set, %23 en yüksek örneklenen CPU ve yaklaşık 177,9 GiB boş disk ölçüldü. Docker kaynak işlemi yok. QA PostgreSQL durduruldu. Canlı sistemlere bağlanılmadı. Korunan RC2, Golden, sekiz model ve iki eski şifreli yedek başlangıç/bitiş SHA eşliğini sağladı. Rollback volume'lerinin yeni envanteri daemon kapalıyken okunamadı. Git index boş. [Yürütme raporu](V1_MASTER_COMPLETION_EXECUTION_REPORT.md) · [QA çalışma zamanı](V1_REAL_RUNTIME_AND_SOC_ACCEPTANCE.md) · [Taslak manifest](V1_FINAL_CANDIDATE_MANIFEST.md)
