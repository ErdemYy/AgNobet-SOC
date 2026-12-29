# LIVE-03 Hazırlık Durumu

22 Aralık 2026, RC1 entegrasyonu sonrası · **NOT_READY: kullanıcı onayları eksik; Docker açıkken RAM sınırın altında.** Bu belge izin vermez; fiziksel yakalama yapılmadı.

**Gözlem 23 Aralık'ta yapıldı: [LIVE-03 raporu](LIVE_03_REPORT.md).** Aşağısı 22 Aralık kaydıdır.

Kapsam: kullanıcının kendi ağında tek, 5 dakikalık pasif gözlem. İşaretlenecek liste: [kabul kartı](LIVE_03_ACCEPTANCE_CARD.md).

## Bugünkü durum (salt okunur)

| Konu | Durum | Değerlendirme |
|---|---|---|
| Paket | rc.1 normal loopback kabulünü geçti: [PASS](RC1_ACCEPTANCE_REPORT.md) | Hazır |
| Windows yetkisi | Yönetici terminali var; ürün yetkiyi yalnız yakalama tarafında tutuyor | Hazır |
| RAM | Docker kapalıyken 7,0 GiB; açıkken **5,98 GiB** | Gözlemden önce Docker Desktop kapatılmalı; o gün yeniden ölçülür |
| Disk | 32,4 GiB boş | Hazır |
| Npcap | Çalışıyor, AdminOnly açık | Hazır |
| Bağdaştırıcı | Yalnız Wi-Fi bağlı; ürün "Hazır" gösteriyor. Ethernet bağlı değil | Hazır |
| Tailscale | Kurulu, trafiği yok | Gözlemde seçilmez |
| Ağ kategorisi | Wi-Fi şu an **Private**; önceki kayıtta Public idi | Kullanıcı doğru ağ olduğunu teyit etmeli. Ayarı ben değiştirmedim |
| Güvenlik duvarı | Üç profil açık | Hazır |
| Fiziksel izleme ayarı | Kapalı | Kullanıcı açar |
| Gizlilik | 128 bayt başlık, içerik ve ham PCAP yok, etiketler maskeli | Hazır |
| Saklama | Profil yolu ve süre belirlenmedi | **Eksik** |

## Engeller

| # | Gereken | Kim |
|---|---|---|
| L1 | Tek gözlem için açık onay: ağın sahipliği veya yazılı izin, ağdaki kişilerin bilgilendirilmesi, süre | Kullanıcı |
| L2 | Yeni profil yolu ve saklama süresi | Kullanıcı |
| L3 | Üründe fiziksel izleme ayarı ve onay kutuları; kullanıcı adına işaretlenmez | Kullanıcı |
| L4 | Ağ yetkisi ve tek kullanımlık başlatma izni | Kullanıcı |
| L5 | Bağlı ağın doğru ağ olduğunun teyidi | Kullanıcı |
| L10 | rc.1 paketinin seçilmesi (önerim) | Kullanıcı |

L6 (RAM) Docker kapalıyken karşılanıyordu, başlamadan önce yeniden ölçülür. L7–L9 (yetki ayrımı, durdurma planı, beklenmeyen alarm kuralı) hazır.

[RC2 listesindeki](RC2_BACKLOG.md) arayüz bulguları gözlemi engellemez.

## Önerilen gözlem

Tek oturum, **5 dakika**, yalnız bu bilgisayarın trafiği, promiscuous kapalı. Önceki 60 saniye önerisi düzeltildi: arayüzdeki en kısa süre 5 dakika. Bu süre UDP/ICMP ısınmasının bitişini de gösterebilir.

**Bakılacaklar:** iki yön, sayaç sürekliliği, dedektör tablosunun API eşliği, bellek ve CPU, süre sonunda durma ve bitiş nedeni, ekranda adres görünmemesi.

**Durdurma:** süre sonu, elle durdurma, ağ değişimi, 15.000 paket/sn aşımı.

**Alarm olursa:** kaydedilir, eşik değişmez, etiket olmadan "yanlış alarm" denmez.

## Bilinen riskler

- Düzenli bağlantı kuran normal cihazlar periyodiklik sinyali verebilir; politika kararı açık.
- Çekirdek ve arayüz paket kaybı ölçülmüyor; kayıpsızlık söylenemez.
- Sonuç tespit başarısını, yanlış alarm oranını veya bütün LAN'ı temsil etmez ve DETECT-02B örneklemine girmez.
