# MASTER-15B · Ders gösteriminde canlı puan kararı

**Karar: Evet.** Proje sahibi, 28 Aralık 2026.

Isolation Forest, LightGBM ve Autoencoder (MASTER-13, genel sürümler) **Deneysel canlı analiz** ekranında gerçek ağ trafiğini puanlayabilir. **İzin 7 Ocak 2027 sonuna (23.59, Türkiye saati) kadar geçerlidir.** Sonra kod kendiliğinden kapatır; uzatmak yeni bir karar ister.

## Kararın sınırları

1. Yalnız bu üç model ve yalnız bu ekran. Kişisel modeller kapsam dışıdır, saklama süreleri değişmez.
2. Modeller uyarı, olay, bildirim veya engelleme üretmez. Sekiz kuralın kararları değişmez.
3. Ekran bunun deneme olduğunu her zaman yazar.
4. Bu bir **kabul değildir**. Üretim kabul ölçütleri, MASTER-13 ve MASTER-14 sonuçları ile 11 koşullu araştırma gösterimi olduğu gibi kalır.
5. Yeni eğitim, eşik ayarı veya uzun süreli kayıt yoktur. Puan ve ölçüm dosyaya yazılmaz.
6. Gerçek ağ izlemesini yalnız kullanıcı başlatır.

## Bilinen eksik

Modeller başka bilgisayarlarda öğrendi ve bu ağı tanımıyor. Temiz trafikte de eşiği geçebilirler. Eşiğin geçilmesi saldırı, geçilmemesi güvenlik kanıtı değildir.

## Koddaki karşılığı

`deploy/professional-live/ai_lesson_models.py` içindeki `PERMITTED`: üç satır, her birinde bu belge ve son kullanım anı. Tarihsiz satır geçersizdir. Kararı geri almak için satırlar silinir.
