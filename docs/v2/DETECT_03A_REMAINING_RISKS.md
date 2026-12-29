# DETECT-03A Kalan Riskler

22 Aralık 2026 · [Kabul raporu](DETECT_03A_ACCEPTANCE_REPORT.md)

| # | Risk | Etki | Kapatmak için |
|---|---|---|---|
| R1 | Kapasite yalıtımı çalışan uygulamada yük altında denenmedi | Çevrimdışı sonuç gerçek yakalamada farklı çıkabilir | Yük içeren, ayrıca onaylanan lab koşusu |
| R2 | Kendi bütçesini dolduran dedektör çekimser kalıyor | Çok hızlı tarama alarm üretmeyebilir; kayıp sayılır | Tasarım kararı |
| R3 | Çekirdek ve arayüz paket kaybı ölçülmüyor, pencere kalitesine girmiyor | Kayıplı yakalamada kalite olduğundan iyi görünebilir | Yakalama sayaçlarının bağlanması |
| R4 | Dedektör sayaçları arayüzde yok | Kullanıcı bir dedektörün sustuğunu göremez | [Arayüz planı](DETECT_03A_UI_INTEGRATION_PLAN.md) |
| R5 | Düşük kaliteli pencerenin nedeni dedektör satırında yok | Isınma süresi kapasite sorunu sanılabilir | Planın 2. adımı |
| R6 | Komuta Merkezi, kapanıştan sonra bazı eski değerleri sıfır olarak gösteriyor | "Olay yok" yanlış anlaşılabilir | Planın 4. adımı |
| R7 | Sahte kaynaklı UDP baskısında paket maliyeti yaklaşık %16, Muhstik'te %7 arttı | Yüksek hızda pay daralır | R1 koşusunda ölçmek |
| R8 | Normal cihazların düzenli bağlantıları periyodiklik sinyali verebilir | Fazladan alarm | Politika kararı |
| R9 | Dedektör sürüm numaraları motor değiştiği halde aynı | Yalnız sürüme bakan biri iki motoru ayıramaz | Manifestteki dosya özetleri; sonraki değişiklikte sürüm artırmak |
| R10 | Fiziksel ağda doğrulama yok | Gerçek trafikte davranış bilinmiyor | Ayrı onay |

## DETECT-02B

P21 (yeni motorla normal trafik kabulü) kapandı. Kalan koşullar: yürütme yolu (P19) ve O1, O2, O4, O7 izinleri. Durum **NOT_READY**. `final-2` mührü geçerli; [uyumluluk incelemesi](DETECT_02B_SEAL_IMPACT_REPORT.md) ayrı belgedir ve motor manifesti onun yerine geçmez.
