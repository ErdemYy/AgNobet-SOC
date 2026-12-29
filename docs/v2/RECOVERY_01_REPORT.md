# RECOVERY-01 · Geri Yükleme Provası

23 Aralık 2026. **FULL_RESTORE: PASSED (yalnız sentetik veri, yalıtılmış Docker).** Gerçek kullanıcı veritabanı kullanılmadı.

`python -m scripts.v1_local_rehearsal --result <yeni dosya>` · iki koşu, ikisi de geçti. Sayılar: [restore-rehearsal.json](../evidence/master-ai03/restore-rehearsal.json).

## Başlatmadan önce

Betiğin yan etkileri okundu: rastgele adlı ayrı Docker projesi, sabitlenmiş yerel imajlar, indirme yok, çalışma klasörü geçici. Kaynak ve hedef ayrı sunuculardır. İş bitince kapsayıcı, birim ve ağların kalmadığı ayrıca kontrol edildi.

## Yedek alma ve geri yükleme

| Kontrol | Sonuç |
|---|---|
| Kaynak ve hedef farklı sunucu, hedef boş | Yazmadan önce doğrulandı |
| Yedek AES-256-GCM ile mühürlendi | Evet |
| 40 tablonun satır sayısı ve içerik özeti | Aynı |
| Migration `0012`; `0011`'e dönüş ve yeniden yükseltme | Aynı içerik |
| Yarıda kalan migration | Veri ve sürüm değişmedi |
| Denetim kaydı zinciri (5 kayıt) | Aynı özet |
| Kanıt PCAP'i, veritabanındaki SHA-256 ile | Aynı |
| Redis, AOF ve RDB'den ayrı ayrı | Aynı akış ve gruplar |
| Açık analist oturumu, yeniden başlatmadan sonra | Sürüyor |

## Reddedilmesi gerekenler

Yanlış anahtar, bir baytı değişmiş arşiv ve yarım arşiv **geri yükleme başlamadan** reddedildi; hedef boş kaldı.

## Bu görevde eklenen

Denetim zinciri, kanıt dosyası, ayrı sunucu denetimi ve üç ret testi betiğe eklendi. Hiçbir koruma gevşetilmedi.

## Açık kalan

- pytest içindeki `test_encrypted_synthetic_database_and_evidence_restore` **BLOCKED**: test koruması Docker'ı her koşulda yasaklıyor. Aynı karşılaştırmalar yukarıdaki provada yapıldı, test geçmiş sayılmaz.
- Windows yerel profilinin yedeği bu provanın kapsamında değil.
- Üretim boyutunda veri, ana bilgisayar kaybı ve başka makinede kurtarma denenmedi.
- İlk deneme Git Bash'ten başlatıldı ve `whoami` farkı yüzünden hiçbir şey oluşturmadan durdu. PowerShell'den çalıştırılmalı.
