# LIVE-04A · Regresyon

23 Aralık 2026 · Docker kapalıydı, başlatılmadı.

| Denetim | Sonuç | rc.2 |
|---|---|---|
| TypeScript, ESLint | Geçti | Geçti |
| Vitest | **891 / 891** | 876 |
| Üretim derlemesi (standart ve Windows) | Geçti | Geçti |
| Windows arka uç | **909 geçti, 19 atlandı** | 894 + 19 |
| Araştırma ve sözleşme | **394 / 394** | 394 |
| Betikler | 58 / 58 | 58 |
| Yerleşim, 94 görüntü, 360–1920 piksel, TR ve EN | Taşma, kesik metin, küçük dokunma hedefi: 0 | 0 |
| Sır taraması | Geçti | Geçti |
| `final-2` mührü (`dec47a54…`) | Sağlam | Sağlam |

Windows arka uç takımı API geriye uyumluluğunu, SSE'yi, yetkilendirmeyi ve maskelemeyi de kapsar.

## Dedektör karar eşliği

`live_ids.py` ve `live_alerts.py` rc.2 ile bayt bayt aynı. Eşik, kural ve alarm politikası değişmedi. Eşlik testleri geçti.

## Koşmayan

| Test | Neden |
|---|---|
| Playwright E2E (rc.2'de 187/187) | Docker'daki veritabanlarını ister |
| Python hizmetleri ve ML API takımı | Aynı neden. Bu hizmetlerin kodu değişmedi |
| Gerçek yakalama, laboratuvar koşusu | Kapsam dışı |

Bir sonraki paketten önce E2E koşmalı; arayüz metinleri değişti.

## Kalıcı testler

| Bulgu | Test |
|---|---|
| B9 | `session-bar.test.tsx`: test başlayınca bölüm kapanır, yeniden açılabilir |
| B10 | `session-bar.test.tsx`: yakalama durumu tazelenmeden "İzleme sürüyor" yazmaz |
| B11 | `test_live04a.py`, `live-04a.test.ts`, `command-center-view.test.tsx` |
| B12 | `traffic-window.test.ts`, `command-center-view.test.tsx`, `states.cjs` |
| B13 | `test_live04a.py`: pay, sınır, neden sayacı, saat, iş parçacığı |
| B14 | `test_live04a.py`: mevcut kuralın ayıramadığı durumlar |

## Değişen beklentiler

Beş eski test, değiştirilmesi istenen davranışı bekliyordu ve güncellendi: "Boşluk" metni, henüz gelmeyen saniyelerin eksik sayılması, "Gerçek bir saldırı yoksa…" cümlesi, telefonda çift durdurma notu, ekranda görünen hata kodu. Başka beklenti gevşetilmedi.

## Yerleşim denetimi nasıl yapıldı

rc.2'nin geçici klasördeki bir kopyasına yeni kod konuldu. Bu bir ürün paketi değildir, teslim edilmez. Veriler bellekte kuruldu; adaptör açılmadı, laboratuvar trafiği üretilmedi. Tarayıcı ile uygulama bilgisayarın kendi içinde konuştu.
