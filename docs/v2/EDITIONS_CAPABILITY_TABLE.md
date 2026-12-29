# Windows ve Docker Sürümleri: Yetenek Tablosu

23 Aralık 2026 · Kaynak: gerçek rotalar (`deploy/professional-live/server.py`, `apps/api/src/agnobet_api/`). Tabloda geçen her rota otomatik testle koddan doğrulanır.

AğNöbet'in iki ayrı çalışma biçimi vardır. **Masaüstü kısayolu yalnız Windows sürümünü açar ve Docker istemez.** İkisi aynı web arayüzünü kullanır, ama aynı yeteneklere sahip değildir.

| Konu | Windows sürümü | Docker sürümü |
|---|---|---|
| Kim için | Tek bilgisayar, yerel kullanım ve sunum | Birden çok sensörlü kurulum; örnek yapılandırma |
| Sunucu | Python HTTP sunucusu, `127.0.0.1:47632` | FastAPI, `127.0.0.1:8000` |
| Kalıcı veri | Profil klasöründe JSON dosyaları | PostgreSQL 17 |
| Oturumlar | Bellekte; yeniden açınca tekrar giriş gerekir | PostgreSQL'de |
| Redis | Yok | Olay akışı ve hız sınırı |
| Canlı trafik izleme | Var: `/live/authorizations`, `/live/snapshot` | Yok; veri sensörlerden gelir |
| Canlı güncelleme | SSE (`/live/stream`), kopunca HTTP sorgusu | Yalnız HTTP sorgusu |
| V1 kural motoru | Aynı süreçte 8 dedektör | Ayrı işçi süreçlerinde dedektör ve ilişkilendirme |
| İzole laboratuvar | Var: yalnız loopback | Yok |
| Tabletten kullanma | Var: sahibinin Tailscale ağı üzerinden, bir kez kodla eklenen tablet (`/admin/tablet`). Eklenmediyse dışarıya kapalı | Yok |
| Suricata / Zeek | Yalnız kayıtlı dosyadan, canlı kapalı | Yalnız ağsız kapsayıcıda, kayıtlı dosyadan |
| Olaylar (incident) | `/incidents`: not, durum, atama | `/incidents`: aynısı, ayrıca önem ve sonuç alanı |
| Tehdit istihbaratı | **Yok.** `/intelligence/*` "bu sürümde yok" der (404) | Var: `/intelligence/indicators`, `/intelligence/matches` |
| Kapsam tablosu (13 sınıf) | Var: `/detections/coverage` | Yok |
| ML modelleri | Kayıt görüntülenir, onaylı model yok | Kayıt ve etkinleştirme kapıları; onaylı model yok |
| Gölge analiz | Yalnız kural; varsayılan kapalı | `/ml/shadow` durumu görüntülenir |
| Saklama ve denetim zinciri | Yalnız denetim günlüğü: `/admin/audit` | Ayrıca `/retention/preview`, `/audit/checkpoint` |
| Şifreli yedek ve geri yükleme | Yok; profil klasörü kapalıyken kopyalanır | Prova betiği: `scripts/v1_local_rehearsal.py` |
| Giriş koruması | Dakikada en çok 5 hatalı deneme, CSRF, Origin | Hesap başına Redis sınırı, CSRF, Origin |
| Yönetici hakkı | Gerekir (Npcap AdminOnly); web süreci hakları bırakır | Gerekmez |

## Üretim durumu

- **İkisi de üretim onaylı değildir.** Windows paketi imzalı değildir. Docker yapılandırmasının adı bu yüzden `production-example`.
- Bir sürümde olmayan yetenek arayüzde "yok" diye gösterilir, sıfır sonuç diye değil.
