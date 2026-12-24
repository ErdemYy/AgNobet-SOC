# AğNöbet 2.0 — Sistem Mimarisi

Hedef: **AI-Powered Network Detection, Investigation & Response Platform**. Bu belge mevcut sistemi (v1.6.0) değiştirmeden üzerine kurulacak katmanları tanımlar. Uygulanan kısım yalnız V2-01'dir; V2-02…V2-08 **plandır**.

## 1. Katmanlar

```
┌──────────────────────────────────────────────────────────────────┐
│ Sunum  (apps/web, Next.js)                                        │
│  Command Center · modüller · AI Analyst paneli · SOAR onay ekranı │
├──────────────────────────────────────────────────────────────────┤
│ API ağ geçidi                                                      │
│  Ana: apps/api (FastAPI)   ·   Windows: deploy/professional-live  │
│  Ortak: oturum, CSRF, RBAC, denetim, sözleşme sürümü               │
├──────────────────────────────────────────────────────────────────┤
│ Analitik                                                           │
│  L1 Kurallar/imzalar → L2 ML (gölge/aday) → L3 LLM açıklama        │
│  detector · correlator · intel · ml                                │
├──────────────────────────────────────────────────────────────────┤
│ Veri                                                               │
│  ingest (Suricata EVE, Zeek, sensör mTLS) · canlı meta veri        │
│  (Npcap) · PostgreSQL / Redis Streams · yerel JSON (Windows)       │
└──────────────────────────────────────────────────────────────────┘
```

**Veri kaynağı ayrımı (zorunlu, her katmanda):** `real_live` · `isolated_lab` · `offline_replay` · `research`. Her kayıt, sinyal ve olay kaynağını taşır; arayüz kaynağı rozetle gösterir; farklı kaynaklar tek bir sayaçta toplanmaz. Canlı sözleşmede bu ayrım bugün `mode` + `capture.source` çapraz kontrolüyle uygulanıyor (`lib/live-network.ts`).

## 2. Üç katmanlı AI mimarisi

| Katman | Görev | Karar yetkisi | Mevcut durum |
|---|---|---|---|
| **L1 — Deterministik** | Suricata imzaları, davranış dedektörleri (eşik + pencere), korelasyon kuralları | Sinyal ve olay üretir | WORKING |
| **L2 — İstatistiksel/ML** | Akış sınıflandırıcı, host anomali taban çizgisi, drift | **Yalnız gölge**: doğrulama kapısını geçene kadar sinyal üretmez; geçince "aday" sinyal üretir, analist onayıyla etkinleşir | RESEARCH_ONLY |
| **L3 — LLM (AI Analyst)** | Olay özeti, kanıt açıklaması, araştırma önerisi, sorgu taslağı | **Yok.** Sinyal/olay oluşturamaz, kapatamaz, müdahale başlatamaz | NOT_IMPLEMENTED (V2-05) |

L3 ilkeleri:
1. Girdi yalnız sistemdeki kanıttır (olay, sinyal, kanıt referansları); her cümle bir kanıt kimliğine atıf yapar. Atıfsız iddia arayüzde gösterilmez.
2. Çıktı "öneri" olarak etiketlenir; model adı, sürümü, istem sürümü, zaman damgası denetime yazılır.
3. Ham paket yükü ve maskelenmemiş adresler LLM'e gönderilmez (analist rolü maskeli görür; LLM de maskeli görür).
4. Çevrimdışı/yerel model seçeneği; dış API kullanılacaksa yönetici açıkça etkinleştirir, veri sınıfı belirtilir.
5. İstem enjeksiyonu: telemetri alanları veri olarak işaretlenir (yapılandırılmış girdi), LLM araç çağrısı yapamaz.

## 3. Faz planları (V2-02 … V2-08)

### V2-02 — Topoloji ve veri kalitesi
* Ana API'ye `/api/v1/topology` (telemetri akışlarından host çiftleri; zaman aralığı parametreli). Windows'ta canlı anlık görüntüden zaten var.
* Canlı sözleşmeye `captureLoss` (kernel/arayüz düşüşleri) — API_CONTRACTS.md §2.3.
* `soc_api.py` sessiz boş yanıtların `capability: unsupported` ile değiştirilmesi.
* `server.py` tablo tabanlı yönlendirici (davranış değişmeden, sözleşme testleriyle).
* Kabul: topoloji modülü ana ve Windows profilinde gerçek veriyle; boş/kısıtlı durumlar; E2E.

### V2-03 — Tespit motoru ve tehdit avcılığı
* Kural/dedektör kataloğu salt-okunur ekranı (kapı durumu, son çalışma, yanlış pozitif oranı).
* Av sorguları: kayıtlı sorgu → telemetri araması (parametreli, SQL değil; izin listeli alanlar).
* Dedektör eşik değişikliği yalnız admin + denetim + geri alma.

### V2-04 — ML doğrulama hattı
* ML_VALIDATION_PLAN.md protokolünün otomasyonu; model kartı + kapı raporu CI artefaktı.
* Gölge çıkarım kaydı (tahmin, gerçek etiket geldiğinde karşılaştırma). Sinyal üretimi kapalı.

### V2-05 — AI Analyst (L3)
* Olay özeti uç noktası `/api/v1/incidents/{id}/analysis` (POST, admin/analyst, hız sınırı, denetim).
* Atıf doğrulayıcı (çıktıdaki her kanıt kimliği gerçekten olayda mı).
* Command Center AI paneli bu uç nokta yoksa bugünkü "etkin değil" durumunu korur.

### V2-06 — SOAR Lite
* Playbook = bildirimsel adımlar (bildir, etiketle, bilet aç, **önerilen** engelleme).
* Ağ engelleme varsayılan **kapalı**; etkinleştirmek için: `responder` rolü öneri, `approver` rolü onay (dört göz), kapsam kontrolü (yalnız yetkili alt ağlar), süre sınırlı kural, otomatik geri alma zamanlayıcısı, denetim. Ayrıntı: SECURITY_REQUIREMENTS.md §3.
* Kuru çalıştırma (dry-run) her playbook için zorunlu ilk adım.

### V2-07 — Benchmark, rapor, sistem sağlığı
* Rapor: olay/sinyal dönemsel özeti (PDF/Markdown), yalnız gerçek veriden; kaynak ayrımı korunur.
* Sistem sağlığı: servis hazırlığı, kuyruk gecikmesi, yakalama kaybı, disk.
* Benchmark: tekrarlanabilir PCAP replay seti ile dedektör ölçümü (offline_replay etiketi).

### V2-08 — Ayarlar ve sertleştirme
* Ayarlar ekranı (yalnız admin), gizli değerler asla arayüze dönmez.
* Inter / JetBrains Mono kendi barındırma, bağımlılık denetimi, Windows CI işi.

## 4. Frontend mimarisi (V2-01 itibarıyla)

| Parça | Dosya | Sorumluluk |
|---|---|---|
| Bilgi mimarisi | `src/lib/navigation.ts` | Gruplar, modüller, RBAC/Windows görünürlüğü, planlanan modüller, arama |
| Kabuk | `components/shell/app-navigation.tsx` | Kenar çubuğu (daraltılabilir), mobil çekmece, üst çubuk |
| Üst çubuk araçları | `components/shell/topbar-tools.tsx` | Modül arama (Ctrl+K), veri kaynağı rozeti, zaman aralığı, bildirimler |
| Kabuk durumu | `components/shell/shell-state.tsx` | Zaman aralığı (URL `?range=` ile senkron) |
| Saf mantık | `src/lib/command-center.ts` | Aralık, sıralama, kaynak çözümleme, topoloji yerleşimi, zaman çizelgesi birleştirme |
| Ekran | `components/command-center/*` | Paneller, tehdit listesi + çekmece, AI paneli |
| Stil | `src/app/v2.css` | `.cc-app` token'ları ve bileşen sınıfları |

Veri akışı: ekran yalnız mevcut `lib/*` istemcilerini (`getDetectionSummary`, `listSignals`, `getIncidentSummary`, `listSensors`, `getMlHealth`, `getTelemetrySummary`, `getLiveSnapshot`/`subscribeLive`) kullanır. Yeni sunucu uç noktası eklenmedi.
