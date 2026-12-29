# Dedektör Sağlığı ve Kapasite Sayaçları · Arayüz Planı

22 Aralık 2026 · Plan. **UI-02A'da uygulandı**: [rapor](UI_02A_REPORT.md).

Amaç: kullanıcı, alarm olmamasının "sorun yok" mu yoksa "dedektör karar veremedi" mi olduğunu görebilsin.

## Mevcut durum

- Sayaçlar `GET /api/v1/windows/ids` içinde `liveCapture.pipeline.detectors` ve `GET /api/v1/windows/live` içinde `liveIds.detectors` altında geliyor.
- Çekimserlik gerekçeleri `engine.alerts.<kaynak>.abstentionReasons` içinde.
- `apps/web/src/lib/live-ids.ts` bu alanları tanımadığı için yok sayıyor. SSE akışı bunları taşımıyor.
- `/live` sayfasındaki `LiveAlerts` zaten `/windows/ids` yanıtını düzenli okuyor. Yeni istek veya SSE sözleşme değişikliği gerekmiyor.

## Adımlar

| # | İş | Yer |
|---|---|---|
| 1 | İsteğe bağlı `detectors` ve `abstentionReasons` ayrıştırıcısı. Alan yoksa veya şema tanınmıyorsa sonuç `null`; eski paket ve kayıtlar çalışmaya devam eder | `lib/live-ids.ts` |
| 2 | Arka uçta dedektör satırına düşük kalite nedenlerinin sayısı (`degradedReasons`). Eklemeli alan, karar değişmez | `live_ids.py` |
| 3 | "Dedektör sağlığı" tablosu | `components/windows-live/live-alerts.tsx`, sensör sağlığının yanında |
| 4 | Üç küçük düzeltme: kapanış sonrası eski sıfırlar yerine "bilinmiyor"; "0/3 sensör" yerine "kayıtlı sensör"; akış sınırı mesajında neden | Komuta Merkezi ve kenar çubuğu |

2. adım ürün motor dosyasını değiştirir; yeni paket ve yeni motor özeti gerektirir. Ayrı onay alınmalı. Onaylanmazsa tablo nedeni "ayrıntı yok" olarak gösterir.

## Tablo

Her dedektör bir satır. Sütunlar: ad, durum, incelenen pencere, düşük kaliteli pencere, kapasite kaybı, bekletilen sinyal.

| Durum | Koşul | Metin |
|---|---|---|
| Kapasite kaybı | `capacityEvents > 0` | "Kapasite doldu; bazı trafik değerlendirilmedi" |
| Sınırlı kalite | `degradedWindows > 0`, kapasite kaybı yok | "Bazı pencereler güvenilir değil" |
| Henüz veri yok | `windows = 0` | "Henüz pencere yok" |
| Çalışıyor | Diğer | "Kayıp gözlenmedi" |

Koşullar yukarıdan aşağıya denenir.

## Kurallar

- "Sağlıklı" veya "tehdit yok" yazılmaz; bu sayaçlar tespit başarısını göstermez.
- `null` değer sıfır olarak gösterilmez ("Ölçülmedi"). `beacon_periodicity` için `stateItems` her zaman `null`.
- `detailLimits` kararı etkilemez; kayıp sayılmaz, yalnız ayrıntıda görünür.
- Yakalama durduysa "Son oturum kaydı" yazılır. Lab ve fiziksel kaynak karıştırılmaz.
- Mevcut V2 bileşenleri ve renkleri kullanılır; durum yalnız renkle anlatılmaz. Metinler Türkçe ve İngilizce.

## Kabul

1. Birim testleri: tam yanıt, alanın olmadığı eski yanıt, tanınmayan şema, `null` değer, dört durumun her biri.
2. Bu kabuldeki gerçek sayaçlar test verisi olur: `udp_icmp_flood` 3/3 pencere "sınırlı kalite" görünür, "kapasite kaybı" görünmez.
3. Kapasite kaybı durumu yalnız sentetik veriyle denenir ve öyle etiketlenir.
4. TypeScript, ESLint, Vitest, production build; analist ve yönetici oturumuyla kontrol; dar ekran görüntüsü.
