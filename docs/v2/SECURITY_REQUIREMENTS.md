# AğNöbet 2.0 — Güvenlik Gereksinimleri

## 1. Korunan mevcut mekanizmalar (gerekçesiz kaldırılamaz)

| Mekanizma | Konum |
|---|---|
| Nonce CSP, `strict-dynamic`, `frame-ancestors 'none'`, `object-src 'none'` | `apps/web/src/lib/csp.ts` |
| CSRF başlığı `X-CSRF-Token` (güvensiz yöntemler) | `apps/web/src/lib/api.ts`, API doğrulaması |
| `__Host-` oturum çerezi, HttpOnly, Secure, SameSite=Strict | `lib/safe-redirect.ts`, `server.py:633` |
| Açık yönlendirme koruması | `lib/safe-redirect.ts` |
| Sunucu tarafı sayfa koruması (`guardPage`) | `lib/server-session.ts` |
| Host başlığı izin listesi (DNS rebinding) | `server.py:643` |
| Yönetici uç noktaları 403 + denetim | `server.py:794` |
| Canlı yakalama yetkilendirme sihirbazı, süre sınırı, adres maskeleme, akış/hız sınırları | `live_network.py` |
| Canlı Suricata/Zeek kapalı | `restrictions` |
| Denetim günlüğü + kontrol noktası zinciri | `apps/api/.../audit*.py` |

V2-01 bunların hiçbirini değiştirmedi. `/command-center` korumalı önek listesine eklendi (`lib/safe-redirect.ts`) ve sayfa `ProtectedFrame` ile sunucu tarafında korunur.

## 2. Ağ etiği

* Yetkisiz ağlarda tarama, saldırı, trafik yakalama veya müdahale yapılmaz.
* Canlı yakalama yalnız yönetici, yazılı yetkilendirme onayları ve özel ağ kategorisiyle başlar; otomatik başlatma yoktur.
* Saldırı simülasyonu yalnız izole laboratuvarda (`isolated_lab`) ve LAB etiketiyle.

## 3. Müdahale (SOAR Lite, V2-06) zorunlulukları

1. **Varsayılan kapalı:** otomatik ağ engelleme hiçbir kurulumda varsayılan değildir; yapılandırma bayrağı + yönetici onayı gerekir.
2. **RBAC:** yeni roller `responder` (öneri hazırlar) ve `approver` (onaylar). Aynı kişi kendi önerisini onaylayamaz (dört göz).
3. **Kapsam kontrolü:** hedef yalnız yöneticinin tanımladığı yetkili alt ağlarda olabilir; ağ geçidi, DNS, yönetim adresleri ve oturum açan kullanıcının adresi kalıcı izin listesinde (engellenemez).
4. **Süre sınırı ve geri alma:** her engelleme TTL taşır (varsayılan 15 dk, en çok 24 sa); süre dolunca otomatik geri alınır; elle geri alma tek tıktır ve onay gerektirmez.
5. **Kuru çalıştırma:** her playbook önce dry-run sonucu gösterir; onay ekranı dry-run çıktısını içerir.
6. **Denetim:** öneri, onay, ret, uygulama, geri alma; kim, ne zaman, hangi kanıta dayanarak, hangi kural kimliği.
7. **LLM yetkisizliği:** AI Analyst müdahale öneremez ya da yalnız "araştırma önerisi" verebilir; hiçbir LLM çıktısı doğrudan eylem tetiklemez.

## 4. AI/LLM güvenliği (V2-05)

* LLM'e yalnız maskelenmiş, yapılandırılmış kanıt gider; ham yük ve kimlik bilgileri asla.
* Telemetri içeriği istem içinde veri bloğu olarak ayrılır; LLM'e araç yetkisi verilmez.
* Çıktı atıf doğrulamasından geçmezse gösterilmez.
* Dış sağlayıcı kullanımı yönetici tarafından açıkça açılır; veri işleme sözleşmesi belgelenir.

## 5. Ön yüz kuralları

* Yeni bileşenler `dangerouslySetInnerHTML` kullanmaz; satır içi `<script>` yok. (`style=` öznitelikleri CSP `style-src-attr` altında, yalnız sayısal genişlik/renk için.)
* Tüm durum değiştiren çağrılar mevcut `request()` üzerinden (CSRF).
* Analist rolü maskeli adres görür; ön yüz maskeyi kaldırmaya çalışmaz.
* Yeni bağımlılık: lisans, bakım, bilinen açık (`pnpm audit`), boyut kontrolü sonrası ve gerekçesiyle.

## 6. Doğrulama

* Auth/RBAC regresyonu: `site-header.test.tsx` (rol bazlı menü, CSRF'li çıkış), `navigation.test.ts` (yönetici modülleri analistte yok), `command-center-view.test.tsx` (403 → restricted).
* E2E `apps/web/e2e/auth.spec.ts`, `soc.spec.ts` — Docker (PostgreSQL/Redis) gerektirir, bu fazda çalıştırılamadı.
