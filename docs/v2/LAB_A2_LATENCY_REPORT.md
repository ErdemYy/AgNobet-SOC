# A2 Gerçek Doğrulama, Gecikme Altyapısı ve Faz 2 Denetimi

22 Aralık 2026 · Dal `integration/v2` · Başlangıç HEAD `d9da5e8`

| Konu | Sonuç |
|---|---|
| A2, işlem ortasında durdurma | **OBSERVED** · 3. koşuda; onaylanan 6 koşunun 3'ü kullanıldı |
| Gecikme altyapısı | **Kod tamam, çevrimdışı doğrulandı.** Gerçek alarmla ölçülmedi |
| Mühür `final-2` | **Bozulmadı.** Mühürlü hiçbir dosya değişmedi |
| Faz 2 | **Hazır değil** (§4) |

Saldırı trafiği, fiziksel yakalama, Docker ve model işi yok. DETECT-02B başlatılmadı.

## 1. A2: gerçek koşu

SEAL-V2 paketi, yeni `SEAL-V2\stop-profile` klasörü, yalnız `normal`, yalnız Npcap loopback. [Kanıt](LAB_A2_STOP_EVIDENCE.json).

| Koşu | Durdurma (UTC) | Trafik başından | Önce biten | Süren | Sonra başlayan | Trafik sonu |
|---|---|---|---|---|---|---|
| 1 | 09:21:12.855 | 3002,9 ms | 4 web, 2 DNS | – | 0 | +212 ms |
| 2 | 09:21:25.797 | 3004,3 ms | 4 web, 2 DNS | – | 0 | +211 ms |
| 3 | 09:21:38.655 | 3008,3 ms | 3 web, 2 DNS | **1 web** | 0 | +219 ms |

- Üç koşu da `cancelled`; 200 KB'lık aktarım hiç başlamadı, alarm yok.
- Durum yakalanınca test planlandığı gibi bitti; kalan 3 deneme kullanılmadı.
- **Nasıl belirlendi:** Ürün her işlemin başlangıcını ve bitişini, durdurma anını da aynı `perf_counter` saatiyle okur. "Süren", başlangıç ≤ durdurma < bitiş demektir. Arşiv bu okumaların kendisini değil, sınıflandırılmış sayıları ve durdurma zamanını saklar.
- **Kapsam:** Gerçek koşuda görülen tür tek bir web isteği. DNS sorgusu ve dosya parçası ortasında durdurma yalnız çevrimdışı doğrulandı.
- Zincirler geçerli, kayıtlar `final-2` özetini taşıyor. Okuyucu üçünü de `run_cancelled` ile reddetti; Faz 2 örneklemine giremezler.
- Yetki ayrımı korundu: API yüksek, web sunucusu, sürücü ve tarayıcı orta düzeyde. İki süreç de 0 koduyla kapandı.
- Npcap ayarı, 574 Firewall kuralı, ProfessionalLive profili ve önceki kanıtlar aynı. Boş RAM önce 7,43, sonra 7,28 GiB.

## 2. Gecikme altyapısı

| Aşama | Kaynak | Durum |
|---|---|---|
| Sensör gözlemi | `latency.observed`: karara yol açan paketin okunduğu an ve pcap zamanı | **Yeni** |
| Dedektör kararı | `latency.decision` | Vardı |
| Alarm kaydı | `latency.persisted`: kaydın oluştuğu an. `latency.stored`: dosyanın yazıldığı an | `stored` **yeni** |
| API yanıtı | `timing` (`alert_served`); satırda artık monotonik değeri ve saat alanı da var | Tamamlandı |
| Arayüzde görünme | Satırın sayfaya ilk eklendiği an | Düzeltildi |

- **Düzeltilen hata:** Kaynak düğmesiyle gidip gelince aynı alarm yeniden damgalanıyor, gecikme olduğundan uzun görünüyordu. Artık ilk damga korunuyor.
- **İz üretici:** `research/validation/latency_traces.py`, kayıtlardan mühürlü sözleşmenin beklediği izleri üretir. Tamamlanan her saldırı koşusu için tam bir iz yazar.
- **Okuyucu:** `scripts/lab_session/latency-export.cjs`, açık sayfadaki damgaları okur. Hiçbir şey başlatmaz.

| Durum | Sonuç |
|---|---|
| Saat belirsizliği | Sunucu ile tarayıcı arası ± 20 ms, sonuca eklenir. Aynı süreçte monotonik saat |
| Eksik ya da bozuk damga | `stage_missing`; tahmin edilmez |
| Arka plandaki sekme | Geçersiz; sonradan görünür olsa da |
| Saat adımı | UTC ve monotonik fark 50 ms'yi aşarsa geçersiz |
| İmkânsız sıra | Kayıttan önce görünme gibi; geçersiz |
| Başka makinedeki tarayıcı | Geçersiz |

Geçersiz izler atılmaz, gerekçesiyle "ölçülmedi" sayılır.

**Sınırlar:** Görünme anı satırın sayfaya eklenmesidir; ekrana çizilmesi en çok bir kare sonradır. Satırın kaydırma alanında görünür olduğu denetlenmez. `stored`, diske ancak bir sonraki yazmayla geçer; API'de hemen vardır. Alarm yazımı başarısız olursa `stored` bulunmaz.

## 3. Mühür ve tutarlılık

- `final-2` özeti `dec47a54…f60df4a9`; `seal_problems()` boş. Altı mühürlü dosya aynı.
- 180 kurmaca kayıt arşiv, referans günlüğü, iz üretici ve mühürlü değerlendirmeden geçirildi: görünür sekmede `TARGETS_MET`, arka plandaki sekmede `TARGETS_NOT_MET`. Bu, kodların uyumunu gösterir; tespit başarısı değildir.

**Mühürle çelişki yok, ama üç sınırlılık var.** Hiçbiri için `final-3` açılmadı:

1. **Birleşen alarmlar ölçülemez.** Aynı alarm 300 saniye içinde yinelenirse yeni satır açılmaz. Mühürlü sıranın benzetiminde 84 saldırı koşusunun yalnız **28–38**'i yeni satır açtı (koşular arası 8–30 sn). Diğerleri "ölçülmedi" sayılır. Aralık için 6 ölçüm yettiğinden değerlendirme yapılabilir, ama medyan yalnız bu alt kümeyi temsil eder. Recall etkilenmez; o, koşunun sinyallerinden okunur.
2. **Ölçüm sayısı için alt sınır yok.** Mühürlü kural, kaç izin ölçülmüş olması gerektiğini söylemiyor. Raporda ölçülen ve ölçülmeyen sayısı birlikte verilmeli.
3. **İzler koşuya bağlanmıyor.** `assess_study()` kendisine verilen izlerin hangi koşudan geldiğini denetlemez. İzler yalnız `latency_traces.build()` ile üretilmeli ve dışa aktarım dosyaları commit edilmeli.

## 4. Faz 2 hazırlık denetimi (salt okunur)

| Konu | Durum |
|---|---|
| Ön kayıt, sıra, geçersiz kayıt kuralı | ✓ |
| Referans günlüğü, arşiv, okuyucu | ✓ Arşiv sınırı 5.000 koşu |
| Oturum süresi | ✓ 30 koşu için kabaca 20–30 dk; giriş süresi 60 dk |
| Gecikme izi üretimi | ✓ Çevrimdışı |
| **Windows paketi** | ✗ SEAL-V2 yeni damgaları içermiyor. Yeni aday gerekir |
| **Gecikme damgaları gerçek bir alarmla** | ✗ Hiç görülmedi. `normal` koşusu alarm üretmediği için ancak Faz 2'de görülebilir |
| **180 koşunun yürütülmesi** | ✗ Mühürlü sırayı izleyen araç yok. İstendiği gibi yazılmadı |
| **O1, O2, O4, O7** | ✗ Verilmedi |

180 koşu elle de yürütülebilir, ama tek bir sıra hatası çalışmayı `NOT_EVALUABLE` yapar.

## 5. Önceki sürümle karşılaştırma

| | `d9da5e8` | Bu sürüm |
|---|---|---|
| A2 | Yalnız çevrimdışı | Gerçek koşuda OBSERVED |
| Gecikme aşamaları | Gözlem ve dosya yazımı damgası yok | Beş aşamanın hepsi |
| İz üretimi | Yok | Var, çevrimdışı doğrulandı |
| Ön kayıt | `final-2` | `final-2`, aynı |
| Eşik, dedektör kararı, alarm politikası, üreteç | – | Aynı |
| Windows adayı | SEAL-V2 | SEAL-V2; yeni paket yapılmadı |

## 6. Kontroller

| Kontrol | Sonuç |
|---|---|
| Windows arka ucu | 842 geçti, 19 atlandı |
| Araştırma | 251 geçti |
| Vitest | 803 geçti |
| TypeScript, ESLint, production build; araştırma ruff ve mypy; `git diff --check` | Temiz |

Atlanan testler gerçek IDS motoru ya da yerelde olmayan veri ister. Dışa aktarım okuyucusu gerçek tarayıcıda, sabit bir sayfayla denendi.
