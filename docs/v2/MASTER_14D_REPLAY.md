# MASTER-14D · Kayıtlı trafiği gerçek zamanlı oynatma

28 Aralık 2026. **Çalışıyor**, rc.12 paketinde de denendi. Yeri: **Yapay zekâ → Kayıtlı analiz**.

## Ne yapar?

Hazır bir trafik kaydı kendi hızında ilerler. Üç model, karşılaştırma için bir basit istatistik ve sekiz kural, her on saniyelik dilimi o anda hesaplar. **Önceden yazılmış veya rastgele puan yoktur**; bir dilim bitmeden puanı görünmez.

Ekranda her zaman **"Kayıtlı trafik · Gerçek model analizi"** ve "Şu anki trafiğiniz değil" yazar. Ağa paket gönderilmez, uyarı üretilmez, yakalama başlatılmaz.

| İstenen | Nasıl |
|---|---|
| Oynat, Duraklat, Durdur, Baştan başlat | Dört düğme; klavyeyle de çalışır |
| Hız | 1x, 2x, 5x, 10x. Seçilen hız başka kayda geçince korunur |
| Zaman çizelgesi | Tıklayın veya ok tuşlarını kullanın. **Yalnız ileri** gider; atlanan bölüm de tam hesaplanır. Geri dönmek için baştan başlatın |
| Model seçimi | Bütün modeller aynı anda hesaplanır; seçim yalnız görüneni değiştirir, sonuçlar karışmaz |
| Puan, eşik, grafik | Puan olasılık veya yüzde değildir; ekran bunu yazar. Eksik ölçüm boşluktur, sıfır çizilmez |
| Kurallarla karşılaştırma | Yan yana iki şerit ve üç sayı: ikisi de, yalnız model, yalnız kural. Aynı olay bir kez sayılır |
| Açıklama | En çok iki davranış cümlesi, örneğin "Verinin alışılmıştan büyük bölümü bilgisayardan dışarı gitti." Altında: "Bu davranış olağan dışı görünüyor, ancak tek başına saldırı olduğunu kanıtlamaz" |
| Teknik ayrıntı | Kapalı bölümde: üç ölçüm ve payları, işlem süresi, bellek, kullanılamayan ölçümler ve nedeni |

Davranış cümlesi yalnız ölçülmüş ve açık bir fark varsa yazılır; yoksa ekran neden belirtemediğini söyler. Bu cümleler [ayrı bir araştırma sonucudur](MASTER_14D_EXPLAINABILITY.md) ve canlı gösterimin 6. koşulunu geçirmez.

## Kayıtlar

| Kayıt | İçerik |
|---|---|
| Normal ofis trafiği 1, 2 | Temiz ofis bilgisayarı. Modellerin burada da yanıldığı görülür |
| Hide and Seek, Mirai, Hakai karışımları | Aynı temiz trafiğe 15. dakikadan sonra **sonradan eklenmiş** zararlı trafik. Yapaydır; ekran yazar |

Modeller ve kayıtlar **pakette yoktur**, bu bilgisayarda durur ve özetleriyle denetlenir. Başka bilgisayarda oynatma açılmaz ve nedeni yazılır.

## Hız sonucu değiştiriyor mu?

**Hayır.** Hız yalnız beklemeyi değiştirir, hesabı değil.

| Denetim | Sonuç |
|---|---|
| 5 kayıt × 4 model; hız değişimi, duraklatma ve atlamalarla | Tek seferde hesaplanan sonuçla **birebir aynı** |
| Rastgele kumanda dizileri, yapay kayıtta | Aynı |
| rc.12 paketinde iki kayıt, dört model, komut satırıyla | Aynı |
| Gerçek hız, 30 saniye | 1x: 1,000 · 2x: 1,999 · 5x: 4,999 · 10x: 10,2 |

Hiçbir kayıt 1x hızda 45 dakikanın tamamı boyunca duvar saatiyle oynatılmadı; eşlik, test saatiyle ve hızlı oynatmayla gösterildi.

## Güvenlik ve dayanıklılık

- Ayrı, yetkisi kısıtlı bir süreçte çalışır; ağ kullanmaz, dosya yazmaz, dosya yolu kabul etmez.
- Oturum kapanınca oynatma biter ve sonucu silinir. Başka kullanıcı sonucu göremez, yalnız "meşgul" yanıtı alır. Tablet yalnız bakabilir.
- Bir model hata verirse ötekiler sürer. Süreç çökerse uygulama açık kalır ve neden ekranda yazar.
- Aynı anda tek oynatma. 30 dakika duraklatılırsa veya toplam 2 saat olursa kapanır.

## Yük

| Ölçü | Değer |
|---|---|
| En yüksek bellek, 5 kayıt | 48–51 MB (sınır 160 MB) |
| Bir dilim, bütün modeller ve kurallar | Ortanca 6–23 ms, %95'i 33–124 ms altında; dilim on saniyede bir oluşur |
| 45 dakikalık kaydın tamamı, beklemeden | 6–12 saniye |

**Boş bellek önemli.** Windows'ta yaklaşık 2 GB'tan az boş bellek kalınca AğNöbet kendini korumak için oynatmayı başlatmaz, daha da azalırsa kapanır. Denemelerde bu, arka planda Unreal Engine açıkken birkaç kez oldu. Sunumdan önce ağır programları kapatın.

## Kod ve testler

`ai_replay.py`, `ai_replay_worker.py`, `ai_replay_run.py` (`deploy/professional-live`), `components/ml/replay.tsx`. Testler: `test_ai_replay.py`, `replay.test.tsx`, `e2e-windows/replay.spec.ts`; paket: `scripts/lab_session/states.py … replay`; hız: `scripts/lab_session/replay_pace.py`.
