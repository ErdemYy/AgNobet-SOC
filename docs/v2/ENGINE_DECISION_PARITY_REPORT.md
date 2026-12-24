# Motor Karar Eşliği

22 Aralık 2026 · **Sonuç: kararlar birebir aynı.** Eski motor `3ee89d5`, yeni motor `b7b7af7`. Sayısal kanıt: [engine-parity.json](../evidence/ui-02b2/engine-parity.json).

| Girdi | Paket | Sinyal | Sonuç |
|---|---:|---:|---|
| hide_and_seek | 1.686.291 | 286 | Aynı |
| muhstik | 496.959 | 1.435 | Aynı |
| hakai | 23.623 | 256 | Aynı |
| torii | 50.156 | 0 | Aynı |
| mirai | 233.865 | 27 | Aynı |
| hue_bridge | 21.664 | 3 | Aynı |
| echo_dot | 398.312 | 0 | Aynı |
| connection_spray (kapasite baskısı) | 390.000 | 3 | Aynı |
| spoofed_udp (kapasite baskısı) | 400.000 | 4 | Aynı |
| pressure_then_quiet (kapasite baskısı) | 428.000 | 40 | Aynı |

Karşılaştırılanlar: kanıt kimliği, tekrar anahtarı, pencere başlangıcı, kural, kalite bayrakları, alarm kararı, çekimserlik, sıra ve kapasite kaybı. 23 kurgulanmış laboratuvar girdisinde sinyallerin tamamı aynı. Birim testi yeni motorda tek ek alanın `ownTable` olduğunu ayrıca denetler.

## Hız

Paket başına süre, iki tur (µs):

| Girdi | Eski | Yeni |
|---|---|---|
| muhstik | 54,2 · 53,3 | 53,7 · 53,3 |
| connection_spray | 53,1 · 97,0 | 97,7 · 96,5 |
| spoofed_udp | 70,9 · 44,9 | 81,5 · 50,4 |
| pressure_then_quiet | 61,9 · 83,7 | 61,4 · 62,0 |

Aynı motorun iki turu bile neredeyse iki kat farklı çıktı. Bu ölçüm küçük bir yavaşlamayı dışlayamaz. Koddaki dayanak daha güçlü: yeni alan paket yolunda çalışmaz, yalnız durum okunurken tablonun uzunluğunu verir. Tepe bellek 1 MiB içinde aynı. Bunlar canlı yakalama kapasitesi değildir.

## Özetler

Pakette teslim edilen baytlar, SHA-256:

| Dosya | Eski | Yeni |
|---|---|---|
| `live_ids.py` | `9ff185a6c6fb6d529fa72f60decd82a0d7ba2c3b553fb4c0bd9339ac5e3278e1` | `96598879b9f63008ca3e4b7adc4889e860f17818423138a7d2021c65dc8e6ed0` |
| `server.py` | `da46a1b058843d7ddddeb6b86ad30f9ed7c288fbd40c40050f361c3ba3edad45` | `da17d2938410ddd3e30cbb1a567669a67218ce1bc42b37ae216d5278f35cfc54` |
| `launch.py` | `d3ee63142e029ac3b2f79055e909581d3df3028fd6988d77e735343fc836feb4` | `78e4ada71b9677558325bdb140f686badf4d3b9885977b086bdb84cd36703204` |

`live_alerts.py`, `capture.py`, `attack_lab.py` ve eşikler değişmedi. Tam liste: [motor manifesti](RC1_ENGINE_MANIFEST.json).

Kayıtların bağımsız etiketi yok. Bu rapor eşit davranışı gösterir, tespit başarısını değil.
