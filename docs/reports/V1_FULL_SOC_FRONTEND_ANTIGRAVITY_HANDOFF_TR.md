# AğNöbet — Full SOC frontend kabulünden Antigravity'ye backend devir notu

8 Aralık 2026. Bu notu Claude CLI frontend kabulü sırasında yazdı. Backend, PCAP çıkarıcıları, modeller ve Windows paketleme kaynaklarında hiçbir değişiklik yapılmadı. Aşağıdaki maddeler yalnız backend tarafında düzeltilebilir. Frontend her durumu API'den geldiği gibi gösteriyor.

İncelenen kaynak: `deploy/professional-live/` (paketteki `windows-full-soc-20261207\extracted\app` ile bayt düzeyinde aynı: `showcase.py`, `server.py`, `soc_engine.py`, `ddos_relative_window.py`, `soc_contract.py`, `model_runtime.py`).

## B1 · Uzun DDoS replay tepe skoru: 5,6976 ↔ 5,7293 (öncelik: orta)

**Bulgu.** İki koşu da aynı tepe pencereyi buluyor (`2017-07-07T19:01:55Z`), 12 ısınma, 69 değerlendirme ve 64 aday sayıları da aynı. Fark yalnız skordaki protokol kayması teriminden geliyor:

- `statistical_rule_score` → `0,50 × log_pps_ratio + 0,30 × tup_term + 0,20 × log1p(pps_over_p90) + 0,50 × proto_drift`
- Paketteki `showcase/ddos_friday_extended.json` (SHA-256 `cedee367…200b`) pencerelerinde `protocol_packets` alanı yok. Bu yüzden `_proto_shares()` hem baseline hem değerlendirmede `(0, 0, 0)` döndürüyor ve `proto_drift` her pencerede 0 oluyor.
- Fark 5,7293 − 5,6976 = 0,0317 = 0,50 × 0,0634. Önceki kabuldeki (`multinet-acceptance-20261207/ddos-shadow-offline-replay-acceptance.json`) tepe penceredeki protokol kaymasının 0,0634 olduğu anlamına geliyor.

**Ek alan adı uyumsuzluğu.** Aynı dosyada pencereler `incomplete_headers` ve `visible_sources` adlarını kullanıyor. `TargetBaseline.update()` ve `extract_relative()` ise `incomplete_transport_headers`, `flow_limit_hit` ve `source_limit_hit` alanlarını okuyor. Sonuç olarak dedektördeki eksik başlık kapısı bu replay'de hiç çalışmıyor. `showcase.replay()` yalnız ekrana dönen son 12 pencereyi normalleştiriyor, dedektöre giden pencereleri değil.

**Salt okunur yeniden üretim:** Paketteki dedektör ve girdiyle `freeze`/`force_benign_warmup` varyasyonlarının üçü de 5,6976 verdi. Tepe pencere, aday sayısı ve `reliability: warmup_minimal` değişmedi.

**Önerilen düzeltme (birini seçin):**
1. Uzun replay girdisini `protocol_packets` ve kanonik alan adlarıyla (`incomplete_transport_headers`, `visibly_distinct_sources`) yeniden üretin. Ardından `index.json` içindeki `sha256` değerini güncelleyin ve kabul beklentisini 5,7293 olarak sabitleyin.
2. Girdiyi korumak istenirse `showcase.replay()` dedektöre vermeden önce alan adlarını normalleştirsin. `protocol_packets` yoksa raporlarda tepe skor 5,6976 olarak, protokol terimi devre dışı açıklamasıyla belgelensin.

**Kabul testi:** `POST /api/v1/windows/replay {"case":"ddos_friday_extended"}` → `ddosShadow.maxScore`, seçilen yolun beklenen değerine eşit olmalı. `evaluatedWindows: 69`, `aboveThresholdCandidates: 64`, `alertsGenerated: 0`, `incidentsGenerated: 0` korunmalı. Frontend skoru API'den okuyor; frontend değişikliği gerekmiyor.

## B2 · `PATCH /admin/sensors/{id}` doğrulama ve kilit sorunları (öncelik: orta)

`soc_engine.py` `sensor_patch()`:

1. **Kısmi değişiklik:** `name` alanı `s["name"] = name` ile yazılıyor, ardından `network_scope` 422 dönerse bellek içi kayıt geri alınmıyor. Kalıcı dosyaya yazılmıyor, ancak süreç açık kaldıkça API değişmiş adı döndürüyor. Önce tüm alanlar doğrulanmalı, sonra uygulanmalı.
2. **Ad tekilliği:** Oluşturma `409 sensor_exists` döndürüyor, yeniden adlandırma ise tekillik kontrolü yapmıyor.
3. **`hostname` doğrulaması:** Oluşturmada `HOST_RE` uygulanıyor, güncellemede uygulanmıyor.
4. **İsteğe bağlı iyimser kilit:** `expected_updated_at` gönderilmezse sürüm kontrolü atlanıyor. Frontend her zaman gönderiyor, ancak API zorunlu tutmalı.
5. **Hata kodu uyumu:** Ana API eski sürüm için `sensor_changed`, ad çakışması için `sensor_conflict` döndürüyor. Windows API eski sürüm için `sensor_conflict` döndürüyor. Frontend iki profili de doğru ayırıyor (`isStaleSensorUpdate`). Sözleşme birliği için Windows API'nin eski sürümde `sensor_changed` döndürmesi önerilir.

**Kabul testi:** Eski `expected_updated_at` → 409, kaydın hiçbir alanı değişmez. Geçersiz `network_scope` ile birlikte gönderilen yeni ad → 422, `GET /sensors/{id}` eski adı döndürür. Var olan bir ada yeniden adlandırma → 409 `sensor_exists`.

## B3 · Kopan istemci bağlantısında gereksiz hata izi (öncelik: düşük)

İstemci isteği iptal ettiğinde (`ConnectionAbortedError`, bir `OSError`) `do_GET` içindeki `except (ValueError, OSError)` bloğu kapanmış sokete `503 local_evidence_unavailable` yazmaya çalışıyor ve konsola iki katmanlı traceback düşüyor. Kabul koşularında `/ml/health` için görüldü. İşlevsel etki yok. Ağ yazma hataları ayrı yakalanıp sessizce bırakılabilir.

## Frontend tarafında açık bir bağımlılık yok

Yukarıdaki maddelerin hiçbiri frontend değişikliği gerektirmiyor. B1 düzeltilirse yeni Windows paketi hazırlanmadan önce `POST /api/v1/windows/replay` kabulü yeni beklenen skorla tekrar çalıştırılmalı.
