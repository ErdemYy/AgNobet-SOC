# Hedefli regresyon planı

3 Aralık 2026 · Bu fazda komut yürütülmedi. Daha sonraki koşular aday kimliği, izin, süreç/ressource ve test fixture kapsamı belirlendiğinde kullanılabilir.

| Grup | Seçim ve fixture closure | Gelecek kabul |
| --- | --- | --- |
| A · Saf Python | `test_ingest_pcap.py::test_truncated_record_data`, `test_ingest_normalize.py::test_deterministic_ids` ve `::test_duplicate_lines_emitted_once`, `test_detectors.py::test_vertical_below_threshold_is_quiet`, `test_core.py::TestRelations::test_different_captures_never_meet`. Yalnız geçici dosya, arşiv parser örneği, config ve bellek fixture’ı beklenir. | İlk en küçük küme. Beklenen 5 düğüm, ağ/alt süreç ve servis fixture’sı olmadan raporlanır. Fixture graph ve dış plugin autoload önce yeniden denetlenir. |
| B · Mock/sentetik | `test_ingest_sequential.py`, `test_docker_sequential.py`, `test_docker_platform.py`, `test_runtime_preparation.py`. Dosya bazlı geniş koşu yerine seçili fake transport, handoff, CLI ve kota ret düğümleri. | Fake sonuç, gerçek lifecycle veya quota olarak etiketlenmez. İki prosesli lease QA bu kısa seçimden ayrı. |
| C · PostgreSQL | `test_ingest_persistence_integration.py`, correlator DB worker, RBAC/Incident/Visualization AuthKit. | Geçici DB, rollback/constraint ve exact membership. Migration roundtrip ayrı subprocess. |
| D · Redis | `test_ingest_streams_integration.py` ve detector worker C+D. Redis outage/backpressure düğümlerini fixture imzalarıyla tek tek sınıfla. | İzole ACL, iki grup PEL/DLQ, crash/replay. Test fixture’ları geçici key temizler. |
| E · Docker/motor | `test_ingest_real_engines.py`, motor-only sürüm düğümü ve gerçek PCAP akışı. Tam `test_fixture_through_real_engines` C+D+E. | Ayrı admission ve onay, digest, binary ve tam veri/işlem izi. |
| F · Browser/UI | Vitest sahte UI ve browser E2E ayrılır. Playwright full profile C+D+F; ayrı build, API, Next web server. | Final adayda aynı-origin BFF, scope, hata, context loss, manual AT. |
| G · Bağımsız Windows | 4G checklist ve hedef kabul. C+D+E+F bağımlılıkları ve farklı hedef. | RC2 ve final aday ayrı kanıt dosyaları. |

`AGNOBET_SKIP_INTEGRATION=1` bazı fixture’lar için ek korumadır. `live_settings` ortam/ayar okur, testlerde Redis cleanup ve bağlantı vardır; API ve Correlator fixture’larında migration subprocess çağrısı yer alır. Playwright config daha toplamada subprocess çalıştırır, build manifesti ister, global setup/teardown test hesabı ve servis kullanır. Bu nedenle collect-only veya geniş seçim saf denetim sınırı sayılmaz. Her A düğümünde autouse ve conftest üst zinciri, ortam yükleme, import yan etkileri ve dış pytest plugin’leri ayrıca kontrol edilir. 4M-A3.2-P’nin 2,5 GiB başlangıç, 1,5 GiB devam rezervi önceki profil; 19:12’deki tek 2,73 GiB ölçüm yeni koşu yetkisi değildir.

[Ingest fixtures](../../apps/ingest/tests/conftest.py) · [API fixtures](../../apps/api/tests/conftest.py) · [Correlator fixtures](../../apps/correlator/tests/conftest.py) · [Playwright config](../../apps/web/playwright.config.ts) · [4M-B test planı](V1_LOW_MEMORY_PYTHON_TEST_MATRIX.md) · [Bağımsız kabul](V1_INDEPENDENT_WINDOWS_ACCEPTANCE.md)

