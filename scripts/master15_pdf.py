"""MASTER-15. The short Turkish report for the lesson, with one page to speak from.

    python scripts/master15_pdf.py <three together.png> <lesson closed.png> <tests.json> <out.pdf>

``tests.json`` holds {"suites": [[name, result], ...], "note": text}. The page loads nothing."""

# ruff: noqa: RUF001, E501 - Turkish sentences, one paragraph a line

import base64
import json
import subprocess
import sys
import tempfile
from html import escape
from pathlib import Path

from master14d_pdf import CHROME, STYLE, listed, p, table

MORE = "blockquote{margin:0 0 3mm;padding:0 0 0 4mm;border-left:2px solid #bbb;font-size:11pt;line-height:1.5;max-width:168mm}code{font:9pt Consolas,monospace}img.half{width:74%;margin:0}section.speak h3{margin-top:3.5mm}section.speak{font-size:10pt}"


def shown(path: Path, words: str, kind: str = "") -> str:
    data = base64.b64encode(path.read_bytes()).decode()
    return f'<img class="{kind}" src="data:image/png;base64,{data}" alt="{words}">'


def page(together: Path, closed: Path, tests: dict[str, object]) -> str:
    suites = [[escape(str(a)), escape(str(b))] for a, b in tests["suites"]]  # type: ignore[attr-defined]
    parts = [
        "<h1>AğNöbet 2.0<br>Deneysel canlı analiz</h1>",
        '<p class="soft">MASTER-15 · 28 Aralık 2026 · Aday paket 2.0.0-rc.13 · 6 Ocak 2027 ders sunumu için</p>',
        '<p class="lead">Canlı gösterim ekranı hazır, ama üç modelin hiçbiri canlı puan vermiyor: projenin yazılı kuralı buna izin vermiyor. Üç model aynı zaman ekseninde, kayıtlı trafikte birlikte gösterilebiliyor.</p>',
        table(
            ["", "Isolation Forest", "LightGBM", "Autoencoder"],
            [
                ["Kayıtlı trafikte gerçek hesap", "Çalışıyor", "Çalışıyor", "Çalışıyor"],
                ["Canlı ölçümlerin biçimine uyum", "Uyuyor", "Uyuyor", "Uyuyor"],
                ["Paketten, bu bilgisayardaki dosyayla", "Açılıyor", "Açılıyor", "Açılıyor"],
                ["Canlı puan gösterme izni", "<b>Yok</b>", "<b>Yok</b>", "<b>Yok</b>"],
                ["Gerçek ağda gözlenen puan", "Yok", "Yok", "Yok"],
                ["Uyarılara etkisi", "Yok", "Yok", "Yok"],
            ],
        ),
        "<h3>Neden izin yok?</h3>",
        p(
            "<i>MASTER_14C_AKADEMIK_GOLGE.md</i> belgesindeki “Sunumda canlı gösterilebilir mi?” sorusunun cevabı bu üç model için “Hayır. Kabul edilmediler ve başka ağda öğrendiler.” Kod bunu uyguluyor; izin listesi boş. On bir koşul ise başka bir modelin, ilk kişisel adayın koşullarıdır ve bu soruyu çözmez.",
            "<b>Gereken tek karar:</b> üç genel model yalnız ders gösteriminde, uyarı üretmeden ve en geç 7 Ocak 2027 sonuna kadar canlı puan gösterebilir mi? Evetse belge ve kod değişir, paket yeniden denenir.",
        ),
        "<h3>Bugün canlı ne gösterilebilir?</h3>",
        p(
            "Bu bilgisayarın o anki trafiği, değişen ölçümler ve aynı aralıktaki kural uyarıları. Gösterimi yalnız bilgisayar başındaki yönetici açar; 15 veya 30 dakikada kendiliğinden kapanır ve değerleri siler."
        ),
        "<section class=new><h2>Üç model aynı eksende, kayıtlı trafikte</h2>",
        f"<figure>{shown(together, 'Kayıtlı analiz, üç model birlikte')}<p class=soft>Hide and Seek karışımı, 18. dakika. Zararlı trafik 15. dakikadan sonra yapay olarak eklendi; bu bir yakalama oranı değildir. Her modelin ölçeği ayrıdır, puanlar birbiriyle karşılaştırılmaz ve yüzde değildir.</p></figure></section>",
        "<section class=new><h2>Canlı ekran: neden kapalı olduğunu söylüyor</h2>",
        f"<figure>{shown(closed, 'Deneysel canlı analiz, izinli model yok', 'half')}</figure>",
        "<h2>Hazır kayıtlarla ne ölçtük?</h2>",
        listed(
            [
                "<b>Aynı puan.</b> Beş kayıtta canlı yol, kayıtlı analizle altı haneye kadar aynı puanı verdi. İzin yalnız test içinde vardı.",
                "<b>Aynı kurallar.</b> 34 girdide üç model açık ve kapalıyken sekiz kural aynı kararı verdi: 2.119 işaret, 207 uyarı, 0 fark.",
                "<b>Küçük yük.</b> Üç model bir pencereyi ortada 0,6 ms'de puanlıyor; ayrı süreç ofis kaydında 25 MB bellek kullandı ve ölçümde kayıp 0 oldu.",
            ]
        ),
        p("Bunların hiçbiri gerçek ağda ölçülmedi. Yakalama başlatılmadı."),
        "<h3>Karıştırılmaması gerekenler</h3>",
        listed(
            [
                "9/11 yalnız ilk kişisel adayın koşullarıdır. Onun açıklamasında en iyi üç ölçüm %36,1'i anlattı; sınır %40'tı.",
                "İkinci adayın %66'sı daha önce görülmüş veridendir.",
                "Hiçbiri saldırı yakalama oranı değildir. Kısa ders provası, üç 30 dakikalık oturum isteyen bir saatlik gerçek ölçümün yerine geçmez.",
            ]
        ),
        "</section>",
        "<section class='new speak'><h2>Sunum sayfası</h2>",
        "<h3>90 saniyelik konuşma</h3>",
        "<blockquote>AğNöbet, bu bilgisayarın ağ trafiğini izleyen bir savunma aracı. Uyarıları sekiz açık kural veriyor; her uyarının nedeni okunabiliyor.<br><br>Yanında üç yapay zekâ modeli denedim. Isolation Forest ve autoencoder bir bilgisayarın normal gününü öğreniyor, ondan uzaklaşınca puanı yükseliyor. LightGBM ise örneklerden, zararlı trafiğe benzerliği öğreniyor.<br><br>Şimdi hazır bir kaydı oynatıyorum. Modeller puanı şu anda hesaplıyor. On beşinci dakikada kayda zararlı trafik ekledim, yani bu yapay bir karışım. Üç çizginin eşiği geçtiğini görüyorsunuz.<br><br>Ama bu modeller canlı ağda karar vermiyor. Temiz trafikte de yanıldılar ve başka bilgisayarlarda öğrendiler. Projemin kuralı bu yüzden canlı puanı kapalı tutuyor; ekran da bunu açıkça yazıyor. Benim için en önemli sonuç şu: bir modelin çalışması, ona güvenilebileceği anlamına gelmiyor.</blockquote>",
        "<h3>Öğretmen sorarsa</h3>",
        table(
            ["Soru", "Dürüst cevap"],
            [
                [
                    "Yapay zekâ saldırıyı yakaladı mı?",
                    "Yapay karışımda puan eşiği geçti. Gerçek saldırılı kayıtta modeller kurallara yeni bir saldırı eklemedi. Bu yüzden “yakaladı” demiyorum.",
                ],
                [
                    "0,65 puan yüzde 65 saldırı mı demek?",
                    "Hayır. Puan, modelin öğrendiğinden ne kadar farklı veya zararlı örneklere ne kadar benzer olduğunu söyler. Eşik, eğitim gününde puanların yalnız %1'inin geçtiği değerdir.",
                ],
                [
                    "Neden canlıda çalıştırmıyorsun?",
                    "Teknik yol hazır ve kayıtlarla denendi. Modeller kabul koşullarını geçmedi ve bu ağı tanımıyor. Kuralı sunum için sessizce değiştirmek istemedim.",
                ],
            ],
        ),
        "<h3>Kodda neyi göstereyim?</h3>",
        table(
            ["Ne?", "Dosya ve fonksiyon"],
            [
                [
                    "Bir kural",
                    "<code>deploy/professional-live/live_ids.py</code> → <code>PortScan</code>",
                ],
                [
                    "Üç modelin puanı",
                    "<code>ai_deviation.py</code> → <code>IsolationTable.score</code> · <code>ai_trial_models.py</code> → <code>Boosted.score</code>, <code>Reconstruction.score</code>",
                ],
                [
                    "Bir dakikalık ortalama",
                    "<code>ai_trial_models.py</code> → <code>Minute.add</code>",
                ],
                [
                    "Canlı izin kapısı",
                    "<code>ai_lesson_models.py</code> → <code>PERMITTED</code>, <code>permission</code>",
                ],
            ],
        ),
        p(
            "<b>Sorun çıkarsa rc.12'ye dönün:</b> <i>AgNobet-kits\\MASTER-14D\\AGNOBETI_AC.cmd</i> → Yapay zekâ → Kayıtlı analiz → Hide and Seek karışımı → Isolation Forest → 10x. Değişim, yaklaşık bir buçuk dakika sonra 15. dakika civarında gelir. İki sürümü aynı anda açmayın."
        ),
        "</section>",
        "<section class=new><h2>Sunumdan önce</h2>",
        listed(
            [
                "<i>AgNobet-kits\\MASTER-15\\AGNOBETI_AC.cmd</i> ile açın. <b>Bu bilgisayarla</b> sunun; modeller ve kayıtlar pakette yoktur.",
                "Ağır programları kapatın, en az 4 GB boş bellek olsun. Bellek çok azalırsa uygulama kendini korumak için kapanır.",
                "Yapay zekâ → Kayıtlı analiz → Hide and Seek karışımı → 10x → <b>Üçü birlikte</b>. Bir kez baştan sona deneyin.",
                "Canlı trafik ölçümü isteğe bağlıdır. İzleme'yi 30 dakikalık başlatın, sonra Deneysel canlı analiz → <b>Yalnız canlı ölçümü başlat</b>.",
                "İzleme ve Cihazlar sayfaları gerçek adres gösterebilir; yansıtmadan önce bakın.",
            ],
            "ol",
        ),
        "<h2>Testler ve paket</h2>",
        table(["Takım", "Sonuç"], suites),
        p(str(tests["note"])),
        "</section>",
    ]
    return f'<!doctype html><html lang="tr"><meta charset="utf-8"><title>AğNöbet MASTER-15</title><style>{STYLE}{MORE}</style><body>{"".join(parts)}</body></html>'


def main(together: Path, closed: Path, tests: Path, out: Path) -> None:
    told = json.loads(tests.read_text(encoding="utf-8"))
    with tempfile.TemporaryDirectory(ignore_cleanup_errors=True) as folder:
        source = Path(folder) / "rapor.html"
        source.write_text(page(together, closed, told), encoding="utf-8")
        subprocess.run(  # noqa: S603 - fixed program, our own page
            [CHROME, "--headless=new", "--disable-gpu", "--no-pdf-header-footer", f"--user-data-dir={folder}/profile",
             f"--print-to-pdf={out.resolve()}", source.as_uri()],
            check=True, capture_output=True, timeout=90,
        )  # fmt: skip


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:5]))
