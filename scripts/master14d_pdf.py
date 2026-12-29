"""MASTER-14D. The printed Turkish report: one HTML page with charts, printed to PDF by the browser.

    python scripts/master14d_pdf.py <playback result.json> <screenshot.png> <tests.json> <out.pdf>

``tests.json`` holds {"suites": [[name, result], ...], "note": text}. The page loads nothing."""

# ruff: noqa: RUF001, E501 - Turkish sentences, one paragraph a line

import base64
import json
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

import master14d_charts as charts

CHROME = "C:/Program Files/Google/Chrome/Application/chrome.exe"
STYLE = """
@page{size:A4;margin:17mm 16mm 16mm}
*{box-sizing:border-box}
body{font:10.6pt/1.5 "Segoe UI",sans-serif;color:#191919;margin:0}
h1{font-size:25pt;font-weight:600;line-height:1.15;margin:0 0 4mm;letter-spacing:-.01em}
h2{font-size:15pt;font-weight:600;margin:0 0 3mm;break-after:avoid}
h3{font-size:11pt;font-weight:600;margin:5mm 0 1.5mm;break-after:avoid}
p{margin:0 0 2.6mm;max-width:165mm}
section{margin-top:9mm}section.new{break-before:page;margin-top:0}
.lead{font-size:12.5pt;color:#444}
.soft{color:#666;font-size:9.4pt}
ul,ol{margin:0 0 3mm;padding-left:5.5mm}li{margin-bottom:1.3mm;max-width:160mm}
table{width:100%;border-collapse:collapse;margin:1mm 0 4mm;font-size:9.7pt}
th{text-align:left;font-weight:600;color:#666;border-bottom:1px solid #bbb;padding:1.4mm 3mm 1.4mm 0}
td{border-bottom:1px solid #e4e4e4;padding:1.7mm 3mm 1.7mm 0;vertical-align:top}
tr{break-inside:avoid}
figure{margin:3mm 0 5mm;break-inside:avoid}figure svg{width:100%;height:auto;display:block}
figcaption{font-weight:600;margin-bottom:2mm}
figure .soft{margin-top:1.5mm}
img{width:100%;border-radius:2mm;display:block}
"""


def p(*lines: str) -> str:
    return "".join(f"<p>{x}</p>" for x in lines)


def table(head: list[str], rows: list[list[str]]) -> str:
    top = "".join(f"<th>{h}</th>" for h in head)
    body = "".join("<tr>" + "".join(f"<td>{c}</td>" for c in r) + "</tr>" for r in rows)
    return f"<table><thead><tr>{top}</tr></thead><tbody>{body}</tbody></table>"


def figure(title: str, drawing: str, note: str) -> str:
    return f'<figure><figcaption>{title}</figcaption>{drawing}<p class="soft">{note}</p></figure>'


def listed(items: list[str], tag: str = "ul") -> str:
    return f"<{tag}>" + "".join(f"<li>{i}</li>" for i in items) + f"</{tag}>"


def page(playback: Path, shot: Path, tests: dict[str, object]) -> str:
    image = base64.b64encode(shot.read_bytes()).decode()
    suites = [[escape(str(a)), escape(str(b))] for a, b in tests["suites"]]  # type: ignore[attr-defined]
    parts = [
        "<h1>AğNöbet 2.0<br>Yapay zekâ geliştirme raporu</h1>",
        '<p class="soft">MASTER-14D · 28 Aralık 2026 · Aday paket 2.0.0-rc.12</p>',
        '<p class="lead">Kayıtlı trafik artık uygulamada gerçek hızında oynuyor ve modeller onu o anda çözümlüyor. Canlı yapay zekâ puanı ise bugün gösterilemez: hiçbir model kabul koşullarının hepsini geçmedi.</p>',
        "<h3>Ne tamamlandı?</h3>",
        listed(
            [
                "<b>Kayıtlı oynatma.</b> 1x’ten 10x’e hız, duraklatma, ileri gitme, model seçimi, kurallarla karşılaştırma ve kısa Türkçe açıklama.",
                "<b>Açıklama sorununun nedeni.</b> İlk kişisel model başarısız kaldı. Daha kolay açıklanan ikinci bir aday hazır; kararı yeni bir günlük kayda bağlı.",
                "<b>Üç modelin ayrı incelemesi,</b> kısa olaylar için yedi okuma yolu ve sekiz kuralla birlikte kullanım.",
                "<b>Dördüncü gün düğmeleri.</b> Kaydı yalnız siz başlatırsınız.",
            ]
        ),
        "<h3>Ne tamamlanmadı?</h3>",
        listed(
            [
                "Canlı gösterimin 11 koşulundan 9’u tamam. Açıklama koşulu kaldı; bir saatlik gerçek ölçüm bu yüzden açılamadı.",
                "Modellerin gerçek saldırılarda kurallara katkısı gösterilemedi.",
                "MASTER-12 (cihazlar) ile birleştirme yapılmadı ve denenmedi.",
            ]
        ),
        p(
            "Uyarıları bugün de yalnız sekiz açık kural veriyor. Yapay zekâ hiçbir alarm kararını değiştirmiyor."
        ),
        "<h3>Sınırlar</h3>",
        listed(
            [
                "Model karşılaştırmalarının hepsi daha önce görülmüş veridedir; yol gösterir, bağımsız başarı değildir.",
                "Karışımlar yapaydır. Bağımsız gerçek kayıt tek laboratuvardan iki sanal bilgisayardır.",
                "Canlı ağda hız ve paket kaybı ölçülmedi.",
            ]
        ),
        "<section class=new><h2>Yeni ekran: kayıtlı analiz</h2>",
        p(
            "Bir kayıt seçilir ve <b>Oynat</b> denir. Üç model, karşılaştırma için basit bir istatistik ve sekiz kural her on saniyelik dilimi o anda hesaplar. Önceden yazılmış puan yoktur. Ekranda hep “Kayıtlı trafik · Gerçek model analizi” yazar."
        ),
        figure(
            "Isolation Forest, Hide and Seek karışımı",
            charts.playback(playback),
            "Puan, 15. dakikadan sonra eklenen zararlı trafikle birlikte eşiği geçiyor. Karışım yapaydır; bu bir yakalama oranı değildir. Puan olasılık veya yüzde değildir.",
        ),
        p(
            "Hız sonucu değiştirmiyor: beş kayıt ve dört modelde, hız değişimi, duraklatma ve atlamalarla elde edilen puanlar tek seferde hesaplananla birebir aynı. Otuz saniyelik ölçümde hızlar 1,00x, 2,00x, 5,00x ve 10,2x çıktı. Süreç en çok 51 MB bellek kullandı."
        ),
        f'<figure><figcaption>Uygulamadaki ekran</figcaption><img src="data:image/png;base64,{image}" alt="Kayıtlı analiz ekranı"></figure></section>',
        "<section class=new><h2>Açıklama sorunu</h2>",
        p(
            "Bir modelin puanı yükseldiğinde ekran en çok üç ölçüm söyler. Koşul şuydu: bu üçü olağan değerine çekilince artışın en az %40’ı kaybolmalı."
        ),
        figure(
            "Üç ölçüm artışın ne kadarını anlatıyor?",
            charts.explanation(),
            "707 işaretli dilim, iki ofis kaydı. İkinci adayın sonucu daha önce görülmüş veridedir ve kabul sayılmaz.",
        ),
        "<h3>Neden?</h3>",
        listed(
            [
                "Puanı birbirine benzeyen 22 ölçüm birlikte yükseltiyor. 1.540 olası üçlünün en iyisi bile %36,1’de kalıyor; hesapta hata yok.",
                "Model ev bilgisayarını öğrendi, sınama ofis kayıtlarındaydı. Orada 22 ölçümün ortalama 6,7’si modele yabancıydı.",
            ]
        ),
        "<h3>Ne yaptık?</h3>",
        p(
            "Birbirine benzeyen ölçümleri çıkarıp 10 ölçümlü ikinci bir aday eğittik. Açıklaması çok daha açık, ama daha az şey görüyor: 40 yapay karışımda 21 yerine 16. Planı ve sınırları sınamadan önce kaydettik; %40 sınırı değişmedi. Karar için modelin hiç görmediği yeni bir gün gerekiyor."
        ),
        p(
            "Ayrı bir denemede “iki davranış” anlatmak (örneğin “verinin çoğu dışarı gitti”) üç tek ölçümden daha çok şey açıkladı. Uygulamadaki kısa cümleler buradan geliyor; koşulun yerine geçmez."
        )
        + "</section>",
        "<section class=new><h2>Hangi model neyde iyi?</h2>",
        table(
            ["Model", "İyi olduğu yer", "Zayıf yanı"],
            [
                [
                    "LightGBM",
                    "Tanıdığına benzeyen zararlı trafik, en az yanlışla (saatte 0,5)",
                    "Benzemeyeni kaçırıyor; “torii” türünde neredeyse şans düzeyi",
                ],
                [
                    "Isolation Forest",
                    "Bir bilgisayarın kendi olağanını öğrenmek",
                    "Eşiği tek bir sıra dışı güne duyarlı; başka ağa taşınmıyor",
                ],
                [
                    "Autoencoder",
                    "Öne çıktığı yer yok",
                    "Yanlış işaretlerin %68’i tek bir ölçümden; basit istatistik daha iyi",
                ],
            ],
        ),
        figure(
            "Kurallarla birlikte: 120 yapay karışım",
            charts.together(),
            "Üç tekrarın en kötüsü. Aynı olay bir kez sayıldı, puanların ortalaması alınmadı. Bütün veriler daha önce görülmüştü.",
        ),
        p(
            "Tek değerli birleşim, en az iki modelin aynı anda işaret verdiği olayları kurallara eklemek. <b>Gerçek saldırılı kayıtta ise hiçbir model kurallara yeni bir saldırı eklemedi.</b> Bu yüzden birleşim yalnız araştırma kodunda duruyor."
        )
        + "</section>",
        "<section class=new><h2>Kısa olaylar</h2>",
        p(
            "Uygulama son 60 saniyenin ortalamasına bakar; on saniyelik bir olay bunun içinde kaybolabilir. Aynı puanları yedi farklı biçimde okuduk."
        ),
        figure(
            "Isolation Forest, 10 saniyelik yapay olaylar",
            charts.short_events(),
            "Sol üst köşe en iyisidir. Altı ofis bilgisayarı. “Son üçün ikisi” zamanın daha dar bir bölümünde konuşabiliyor (%63 yerine %54).",
        ),
        p(
            "“Son üç dilimin ikisi” daha çok olay gördü ve yanlış işareti artırmadı. Gerçek kısa saldırılarda ise hiçbir okuma belirgin yardımcı olmadı: o on saniyeler elimizdeki ölçümlerde olağandan farklı görünmüyor. Eksik olan pencere değil, bilgi. Uygulamadaki okuma bu yüzden değişmedi."
        )
        + "</section>",
        "<section class=new><h2>Canlı gösterim için ne gerekiyor?</h2>",
        listed(
            [
                "<b>Yeni bir günlük kayıt.</b> 7 Ocak’a kadar, bir günde 5–6 saat olağan kullanım. <i>AgNobet-kits\\MASTER-14D\\1_DORDUNCU_GUN_KAYDI.cmd</i>",
                "<b>Tek sınama.</b> <i>2_KAYITTAN_SONRA_SINA.cmd</i>. Sonuç ne olursa olsun saklanır, yinelenmez.",
                "<b>Geçerse bir saatlik gerçek ölçüm.</b> Üç kez 30 dakikalık izleme; ekrandaki düğmeyle siz başlatırsınız.",
            ],
            "ol",
        ),
        p(
            "Biri bile tutmazsa canlı puan kapalı kalır. Kişisel modeller 8 Ocak 2027 20.19’da silinir; bu süre değişmedi."
        ),
        "<h2>6 Ocak’ta ne gösterilecek?</h2>",
        table(
            ["", "Ekran", "Söylenecek"],
            [
                ["1", "İzleme ve Tehditler", "“Uyarıları sekiz açık kural veriyor.”"],
                [
                    "2",
                    "Yapay zekâ → Kayıtlı analiz: Hide and Seek karışımı, 10x, Isolation Forest",
                    "“Model şu anda gerçekten hesaplıyor. Trafik hazır kayıttır, zararlı bölüm sonradan eklendi.”",
                ],
                [
                    "3",
                    "Aynı yerde Normal ofis trafiği 2",
                    "“Temiz trafikte de yanılıyorlar: 125 puanın 10’u.”",
                ],
                [
                    "4",
                    "Canlı analiz → Araştırma gösterimi",
                    "“11 koşul yazdık, dokuzunu geçti. Sınırı değiştirmedik.”",
                ],
            ],
        ),
        listed(
            [
                "Bu bilgisayarla sunun; modeller ve kayıtlar pakette yoktur.",
                "Önce ağır programları kapatın. Boş bellek 2 GB’ın altına inerse uygulama kendini korumak için kapanır.",
                "“Yapay zekâ saldırıyı yakaladı” veya “saldırı olasılığı yüzde şu” demeyin.",
            ]
        ),
        "</section><section><h2>Testler ve paket</h2>",
        table(["Takım", "Sonuç"], suites),
        p(str(tests["note"])),
        "</section>",
    ]
    return f'<!doctype html><html lang="tr"><meta charset="utf-8"><title>AğNöbet MASTER-14D</title><style>{STYLE}</style><body>{"".join(parts)}</body></html>'


def main(playback: Path, shot: Path, tests: Path, out: Path) -> None:
    told = json.loads(tests.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "rapor.html"
        source.write_text(page(playback, shot, told), encoding="utf-8")
        subprocess.run(  # noqa: S603 - fixed program, our own page
            [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={folder}/profile",
             f"--print-to-pdf={out.resolve()}", source.as_uri()],
            check=True, capture_output=True, timeout=90,
        )  # fmt: skip


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
