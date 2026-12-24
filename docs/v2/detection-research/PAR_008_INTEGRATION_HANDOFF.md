# PAR-008 Foundation entegrasyon notları

## Git durumu

| Referans | SHA |
|---|---|
| Ortak ata, `git merge-base` | `f70a691f8bd1d1704761b5dc66ae3113315721b2` |
| PAR-008 başlangıcı | `c20fb42cb260470ccf968681202cf540c6479532` |
| PAR-008 kaynak teslimi | `1b9d6decb84beac3215fde9e221cac7b5e8b3475` |
| Foundation önceki uç | `d8fbb59ec7b323c4ea28b78a4d62f4f857dd58c1` |
| V2-01B | `69bea9ad05fb61f50f0c2f30e9f2103fba247352` |
| İncelenen yerel v2/foundation | `5ca9108bbe1d2404bc99691911b92198e384dc1b` |

V2-01B ve ardından gelen rapor commit'i salt okunur incelendi. Ortak atadan Foundation'a 61 yol, önceki Foundation ucundan itibaren 37 yol değişmiş. Ortak atadan araştırma dalı kaynak teslimine 37 yol ve bu teslimatta beş yeni belge var. Yol kesişimi boş. Bu inceleme değişikliklerin birlikte çalıştığını kanıtlamaz. Merge, push veya Claude'un çalışma ağacına yazma yapılmadı. Araştırma dalı yerelde hâlâ `origin/main` izliyor. Varsayılan push hedefi olarak kullanmayın.

```powershell
$base = git merge-base HEAD v2/foundation
$foundation = @(git diff --name-only $base v2/foundation)
git diff --name-only $base HEAD | Where-Object { $_ -in $foundation }
```

## Birlikte kararlaştırılacak alanlar

1. **V1 ve kalite.** Foundation `docs/v2/API_CONTRACTS.md` §2.3 ve `apps/web/src/lib/command-center.ts` ile eşleştirin. V1 tüketicisinin sıkı doğrulaması korunmalı. `LabServer.runtime_quality()` yalnız iç erişim sunar. `agnobet-runtime-quality-v1` ile içindeki `agnobet-capture-quality-v1` ayrı sürümlerdir. Yeni bir sürüm veya uzlaşılan yetenek seçimiyle HTTP snapshot ve SSE aynı örneği kullanmalı. Eski istemciye alan zorlanmamalı.
2. **Kayıp.** Önerilen `session.captureLoss` için iki uygulama sayacı da mevcutsa `featureCapacityDrops`, `flowTableEvicted`, nullable `kernelDropped`, nullable `interfaceDropped` ve ISO UTC `measuredAt` hazır. Eksik uygulama sayacında nesne null. Arayüz null, ölçülmüş sıfır ve süresi geçmiş değeri ayırmalı. Her örnekte oturum durumu ve ölçüm zamanı birlikte ele alınmalı. Kapanıştaki son değer canlı gösterilmemeli.
3. **Yetki ve kaynak.** Başlatma kararı için sunucunun `authorization.canStart` değeri kullanılmalı. Kalite görünürlüğü izin sağlamaz. `live` → `real_live`, `lab_live` → `isolated_lab` yalnız uygun oturum bağlamında eşlenmeli. Boşta, tarihsel, offline ve bilinmeyen durumlar fiziksel canlı sayılmamalı. Foundation `scripts/v2_fixture_proxy.mjs` ve `AGNOBET_TEST_FIXTURE` işaretli örnekleri ayrı tutun. Kategori açıklamalarını `SUPPORTED_CATEGORIES` ile birlikte gözden geçirin. Politika değişikliği için kullanıcı kararı gerekli.
4. **Ölçüm.** Mevcut `ValidationStore.public_report` V2 kalır. Ayrı sürümlü, yetkili, salt okunur V3 sunumunda `measurement_v3(report, detector)` ile tek dedektörün izinli alanları dönmeli. Dedektör adı sunucudaki kayıtlı listeden seçilmeli. `coverageUncertain` varsa nominal pencere toplamını gözlem süresi yerine koymayın. Bağımsız inceleme, etiket kapsamı ve incelenmiş saat paydası olmadan doğrulanmış yanlış alarm oranı göstermeyin.
5. **ML.** `research_model_v1` yalnız Windows araştırma profili içindir. Eksik artefakt bilgisi bilinmiyor olarak kalır. Doğrulanmış dosya özeti araştırma doğruluğu veya operasyonel onay sağlamaz. Model sağlığı ve mevcut aktivasyon kapıları esas alınmalı. Ana backend durumları için bu yardımcıyı genellemeyin.
6. **Sözleşme testi.** `research/detection/tests/fixtures/par008.json` boş sensör, eksik model, araştırma modeli ve V3 örneği sunar. `test_par008.py` kesinti, sayaç kaybı, V1 SSE/HTTP uyumu, yetkisiz okuma, rol ve CSRF denetimini sınar. Foundation tarafında bu örneklere eksik ve bilinmeyen sürüm, yetki iptali, bağlantı yenileme ve son örneğin bayatlaması eklenmeli.

## Birleşim öncesi

Yeni API alanları, erişim rolleri, saklama süresi ve sürüm geçişi birlikte onaylanmalı. Yeni frontend çıktısıyla tam paket yeniden doğrulanmalı. Mevcut rol ve kaynak testleri, motor kota etkisi ve gerçek süreç kapanışı birlikte kontrol edilmeli. Fiziksel doğrulama ayrı kullanıcı iznine bağlı. Ayrıntılar [Windows paketi](WINDOWS_PACKAGE_VALIDATION.md) ve [fiziksel kabul](PHYSICAL_NETWORK_READINESS.md) belgelerinde.
