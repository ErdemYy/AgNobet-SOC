"""MASTER-15B. The short Turkish report: what runs live, how to check it, and a page to speak from.

    python scripts/master15b_pdf.py <three models.png> <short check.png> <tests.json> <out.pdf>

``tests.json`` holds {"suites": [[name, result], ...], "note": text}. The page loads nothing."""

# ruff: noqa: RUF001, E501 - Turkish sentences, one paragraph a line

import json
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

from master14d_pdf import CHROME, STYLE, listed, p, table
from master15_pdf import MORE, shown


def page(three: Path, check: Path, tests: dict[str, object]) -> str:
    suites = [[escape(str(a)), escape(str(b))] for a, b in tests["suites"]]  # type: ignore[attr-defined]
    parts = [
        "<h1>AğNöbet 2.0<br>Üç modelin canlı puanı</h1>",
        '<p class="soft">MASTER-15B · 28 Aralık 2026 · Aday paket 2.0.0-rc.14</p>',
        '<p class="lead">Isolation Forest, LightGBM ve Autoencoder artık Deneysel canlı analiz ekranında gerçek hesapla, aynı anda puan verebiliyor. Gerçek ağda henüz denenmedi; izlemeyi siz başlatacaksınız.</p>',
        table(
            ["", "Isolation Forest", "LightGBM", "Autoencoder"],
            [
                [
                    "Canlı puan izni",
                    "7 Ocak 2027 sonuna kadar",
                    "7 Ocak 2027 sonuna kadar",
                    "7 Ocak 2027 sonuna kadar",
                ],
                ["Paketten, kurgulanmış trafikte puan", "Verdi", "Verdi", "Verdi"],
                ["Kayıtlı analizle aynı puan", "Evet", "Evet", "Evet"],
                [
                    "Gerçek ağda gözlenen puan",
                    "<b>Henüz yok</b>",
                    "<b>Henüz yok</b>",
                    "<b>Henüz yok</b>",
                ],
                ["Kabul durumu", "Kabul edilmedi", "Kabul edilmedi", "Kabul edilmedi"],
                ["Uyarılara etkisi", "Yok", "Yok", "Yok"],
            ],
        ),
        "<h3>Ekranda ne var?</h3>",
        listed(
            [
                "Üç modelin canlı puanı ve eşiği, trafik ve kural uyarıları aynı zaman ekseninde.",
                "Ölçülen sekiz trafik özelliği ve bu gösterimdeki olağan değerleri.",
                "Modellerin birbirleriyle ve sekiz kuralla karşılaştırması.",
                "<b>Kısa doğrulama:</b> puan sayısı, gecikme, bellek, işlemci ve paket kaybı.",
            ]
        ),
        "<h3>Unutmayın</h3>",
        p(
            "Modeller başka bilgisayarlarda öğrendi ve ağınızı tanımıyor. <b>Olağan trafikte de eşiği geçebilirler.</b> Eşiğin geçilmesi saldırı, geçilmemesi güvenlik kanıtı değildir. Uyarıları yalnız sekiz kural verir."
        ),
        "<section class=new><h2>Üç model canlı ekranda</h2>",
        f"<figure>{shown(three, 'Deneysel canlı analiz, üç model', 'half')}<p class=soft>Paketten alındı. Trafik kurgulanmıştır, gerçek ağ değildir. Puanları modeller o anda hesapladı.</p></figure></section>",
        "<section class=new><h2>Gerçek ağda kısa doğrulama</h2>",
        listed(
            [
                "Ağır programları kapatın; en az 4 GB boş bellek olsun. <i>AgNobet-kits\\MASTER-15B\\AGNOBETI_AC.cmd</i> ile açın, yönetici olarak girin.",
                "<b>İzlemeyi başlat</b> deyin, kendi ağınızı ve <b>15 dakika</b>yı seçin. Hazır gelen 5 dakika yetmez.",
                "Hemen Yapay zekâ → <b>Deneysel canlı analiz</b> → 15 dakika → onay kutusu → başlatın.",
                "Olağan biçimde gezinin. İlk puan yaklaşık 2. dakikada gelir, sonra 10 saniyede bir yenilenir.",
                "<b>İzlemeyi elle durdurmayın.</b> Kendi süresiyle bitince yakalamada kaybolan paket sayısı da gelir.",
                "Son gösterim → <b>Kısa doğrulama</b> tablosunu okuyun. Her modeli kendi satırından değerlendirin.",
            ],
            "ol",
        ),
        f"<figure>{shown(check, 'Kısa doğrulama tablosu', 'half')}<p class=soft>Aynı tablonun kurgulanmış trafikteki hali. Kaynak satırı bu yüzden “Tutmadı” diyor; öteki sekiz satır tamam.</p></figure>",
        p(
            "Dokuz satır da <b>Tamam</b> ise şunu söyleyebilirsiniz: “Üç model de bu ağda canlı puan üretti.” Bu, doğru karar verdikleri veya saldırı yakaladıkları anlamına gelmez."
        ),
        "</section>",
        "<section class='new speak'><h2>Sunum sayfası</h2>",
        "<h3>90 saniyelik konuşma</h3>",
        "<blockquote>AğNöbet, bu bilgisayarın ağ trafiğini izleyen bir savunma aracı. Uyarıları sekiz açık kural veriyor; her uyarının nedeni okunabiliyor.<br><br>Yanında üç yapay zekâ modeli denedim. Isolation Forest ve autoencoder bir bilgisayarın normal gününü öğreniyor, ondan uzaklaşınca puanı yükseliyor. LightGBM ise örneklerden, zararlı trafiğe benzerliği öğreniyor.<br><br>Şu an üçü de bu bilgisayarın trafiğini puanlıyor. Her on saniyede bir ölçüm geliyor, kesikli çizgi modelin eşiği. Altta aynı anda kuralların ne dediğini görüyorsunuz.<br><br>Bu bir deneme. Modeller başka bilgisayarlarda öğrendi, bu ağı tanımıyor; olağan trafiği de farklı bulabiliyorlar. Bu yüzden uyarı üretme yetkileri yok. Benim için en önemli sonuç şu: bir modelin çalışması, ona güvenilebileceği anlamına gelmiyor.</blockquote>",
        p(
            "Üçüncü paragrafı yalnız doğrulamada üç modelden de puan gördüyseniz söyleyin. Görmediyseniz kayıtlı analizi gösterin."
        ),
        "<h3>Öğretmen sorarsa</h3>",
        table(
            ["Soru", "Dürüst cevap"],
            [
                [
                    "Puan eşiği geçti, saldırı mı var?",
                    "Bunu göstermez. Model bu ağı tanımıyor; büyük bir indirme de puanı yükseltebilir. Uyarı kararını kurallar verir.",
                ],
                [
                    "0,65 puan yüzde 65 saldırı mı demek?",
                    "Hayır. Puan, modelin öğrendiğinden ne kadar farklı veya zararlı örneklere ne kadar benzer olduğunu söyler.",
                ],
                [
                    "Model neden uyarı üretmiyor?",
                    "Kabul koşullarını geçmedi; temiz trafikte de yanıldı. Bu yüzden yalnız süreli bir denemede gösteriliyor.",
                ],
                [
                    "Bu sayılar başarı oranı mı?",
                    "Hayır. Karşılaştırma tablosu yalnız aynı anda ne olduğunu sayar, kimin haklı olduğunu söylemez.",
                ],
            ],
        ),
        p(
            "<b>Sorun çıkarsa:</b> Kayıtlı analiz → Hide and Seek karışımı → Isolation Forest → 10x. Değişim yaklaşık bir buçuk dakikada gelir. Karışım yapaydır; bunu söyleyin. Önceki sürüm: <i>AgNobet-kits\\MASTER-15\\AGNOBETI_AC.cmd</i>. İki sürümü aynı anda açmayın.",
            "İzleme ve Cihazlar sayfaları gerçek adres gösterebilir; yansıtmadan önce bakın.",
        ),
        "</section>",
        "<section class=new><h2>Testler ve paket</h2>",
        p(
            "Hepsi hazır kayıtlarla veya kurgulanmış trafikle yapıldı. Hiçbiri gerçek ağ kanıtı değildir."
        ),
        table(["Denetim", "Sonuç"], suites),
        p(str(tests["note"])),
        "</section>",
    ]
    return f'<!doctype html><html lang="tr"><meta charset="utf-8"><title>AğNöbet MASTER-15B</title><style>{STYLE}{MORE}</style><body>{"".join(parts)}</body></html>'


def main(three: Path, check: Path, tests: Path, out: Path) -> None:
    told = json.loads(tests.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "rapor.html"
        source.write_text(page(three, check, told), encoding="utf-8")
        subprocess.run(  # noqa: S603 - fixed program, our own page
            [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={folder}/profile",
             f"--print-to-pdf={out.resolve()}", source.as_uri()],
            check=True, capture_output=True, timeout=90,
        )  # fmt: skip


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
