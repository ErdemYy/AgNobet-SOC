"""MASTER-14D. The four charts of the printed report, drawn from the evidence files as inline SVG.

Static and printed, so every value is written beside its mark. Colours: the first three slots of
the validated default palette of the charts guide, on white."""

# ruff: noqa: RUF001, E501 - Turkish labels, and SVG marks on one line

import json
from html import escape
from pathlib import Path
from typing import Any

EVIDENCE = Path(__file__).resolve().parents[1] / "docs" / "evidence" / "master-14d"
INK, SOFT, GRID = "#191919", "#666666", "#e4e4e4"
BLUE, ORANGE, QUIET = "#257de0", "#f47230", "#b6bcc4"


def evidence(name: str) -> dict[str, Any]:
    loaded: dict[str, Any] = json.loads((EVIDENCE / name).read_text(encoding="utf-8"))
    return loaded


def number(value: float, digits: int = 0) -> str:
    return f"{value:.{digits}f}".replace(".", ",")


def text(
    x: float,
    y: float,
    s: str,
    *,
    size: int = 12,
    fill: str = INK,
    at: str = "start",
    halo: bool = False,
) -> str:
    around = ' stroke="#fff" stroke-width="4" paint-order="stroke"' if halo else ""
    return (
        f'<text x="{x:.1f}" y="{y:.1f}" font-size="{size}" fill="{fill}" '
        f'text-anchor="{at}"{around}>{escape(s)}</text>'
    )


def line(x1: float, y1: float, x2: float, y2: float, stroke: str = GRID, more: str = "") -> str:
    return f'<path d="M{x1:.1f} {y1:.1f}L{x2:.1f} {y2:.1f}" stroke="{stroke}" fill="none" {more}/>'


def bar(x: float, y: float, width: float, height: float, fill: str) -> str:
    r = min(4.0, width / 2)
    return (
        f'<path d="M{x:.1f} {y:.1f}h{width - r:.1f}q{r} 0 {r} {r}v{height - 2 * r:.1f}'
        f'q0 {r} -{r} {r}h-{width - r:.1f}z" fill="{fill}"/>'
    )


def svg(width: int, height: int, parts: list[str], label: str) -> str:
    return (
        f'<svg viewBox="0 0 {width} {height}" role="img" aria-label="{escape(label)}" '
        f'font-family="Segoe UI, sans-serif">{"".join(parts)}</svg>'
    )


def bars(
    rows: list[tuple[str, float, str]],
    top: float,
    *,
    limit: tuple[float, str] | None = None,
    unit: str = "",
    digits: int = 0,
    left: int = 270,
    width: int = 720,
    label: str = "",
) -> str:
    step, right = 30, 60
    span, base = width - left - right, 30 if limit else 8
    height = base + step * len(rows) + 6
    out = [line(left, base - 4, left, height - 6, GRID)]
    values: list[str] = []  # above the limit line
    for i, (name, value, fill) in enumerate(rows):
        y = base + i * step
        long = value / top * span
        out += [
            text(left - 10, y + 15, name, at="end"),
            bar(left, y, max(long, 1.5), 20, fill),
        ]
        values.append(text(left + long + 7, y + 15, f"{unit}{number(value, digits)}", halo=True))
    if limit:
        x = left + limit[0] / top * span
        out.append(
            line(x, base - 8, x, height - 6, SOFT, 'stroke-width="1.5" stroke-dasharray="6 4"')
        )
        out.append(text(x, base - 13, limit[1], fill=SOFT, at="middle"))
    return svg(width, height, out + values, label)


def explanation() -> str:
    rows = [
        ("Rastgele üç ölçüm, ilk model", 9.3, QUIET),
        ("İlk model (m13-own-1)", 34.7, BLUE),
        ("İlk modelde olası en iyi üçlü", 36.1, QUIET),
        ("İkinci aday, görülmüş veri", 66.0, ORANGE),
    ]
    return bars(rows, 75, limit=(40, "Sınır %40"), unit="%", digits=1, label="Üç ölçümün payı")


def short_events() -> str:
    names = {
        "single_10s": "Tek dilim",
        "several_scales": "Çok ölçekli",
        "mean_30s": "30 sn ortalama",
        "two_of_three": "Son üçün ikisi",
        "sudden_change": "Ani değişim",
        "fading_mean": "Üstel ağırlık",
        "mean_60s": "60 sn (uygulamada)",
    }
    data = evidence("short-events.json")["methods"]["isolation_forest"]["later"]
    w, h, x0, y0, xs, ys = 720, 300, 60, 250, 190.0, 420.0
    out: list[str] = []
    for tick in (0.0, 0.1, 0.2, 0.3, 0.4, 0.5):
        y = y0 - tick * ys
        out += [
            line(x0, y, w - 30, y),
            text(x0 - 8, y + 4, f"%{tick * 100:.0f}", fill=SOFT, at="end"),
        ]
    for tick in (0, 1, 2, 3):
        out.append(text(x0 + tick * xs, y0 + 18, str(tick), fill=SOFT, at="middle"))
    out.append(
        text(x0 + 1.6 * xs, y0 + 40, "Saatte yanlış olay (az olan iyi)", fill=SOFT, at="middle")
    )
    out.append(text(x0 - 40, 18, "Görülen 10 saniyelik olay (çok olan iyi)", fill=SOFT))
    for key, name in names.items():
        x = x0 + data[key]["falseEventsPerHour"] * xs
        y = y0 - data[key]["10s"]["noticed"] * ys
        fill = {"two_of_three": ORANGE, "mean_60s": BLUE}.get(key, QUIET)
        out.append(
            f'<circle cx="{x:.1f}" cy="{y:.1f}" r="6" fill="{fill}" stroke="#fff" stroke-width="2"/>'
        )
        if key == "two_of_three":
            out.append(text(x - 11, y + 4, name, at="end"))
        elif key == "mean_30s":
            out.append(text(x, y - 12, name, at="middle", halo=True))
        else:
            out.append(text(x + 11, y + 4, name))
    return svg(w, h, out, "Kısa olay ve yanlış işaret")


def together() -> str:
    seeds = evidence("model-studies.json")["together"]["seeds"].values()
    rows = [
        ("Yalnız sekiz kural", "rules", BLUE),
        ("Kurallar + autoencoder", "rules+autoencoder", QUIET),
        ("Kurallar + LightGBM", "rules+lightgbm", QUIET),
        ("Kurallar + Isolation Forest", "rules+forest", QUIET),
        ("Kurallar + üçünden herhangi biri", "rules+forest+lightgbm+autoencoder", QUIET),
        ("Kurallar + en az iki model birlikte", "rules+two_agree", ORANGE),
    ]
    quiet = min(s["companies"]["rules"]["besideNewAlertsPerHour"] for s in seeds)
    w, step, left, middle = 720, 30, 250, 520
    out = [
        text(left, 16, "Görülen karışım (120'de)", fill=SOFT),
        text(middle, 16, "Eklenen yanlış olay / saat", fill=SOFT),
    ]
    for i, (name, key, fill) in enumerate(rows):
        y = 28 + i * step
        seen = min(s["companies"][key]["noticed"] for s in seeds)
        more = max(s["companies"][key]["besideNewAlertsPerHour"] for s in seeds) - quiet
        a, b = seen / 120 * 200, more / 4 * 130
        out += [
            text(left - 10, y + 15, name, at="end"),
            bar(left, y, a, 20, fill),
            text(left + a + 7, y + 15, str(seen)),
        ]
        out += [bar(middle, y, b, 20, fill)] if more > 0.005 else []
        out.append(text(middle + b + 7, y + 15, number(more, 2) if more > 0.005 else "0"))
    out += [line(left, 24, left, 28 + step * 6 - 8), line(middle, 24, middle, 28 + step * 6 - 8)]
    return svg(w, 28 + step * 6, out, "Kurallar ve modeller birlikte")


def playback(result: Path) -> str:
    run = json.loads(result.read_text(encoding="utf-8"))
    w, x0, y0, xs, ys = 720, 50, 190, 640 / run["seconds"], 230.0
    out: list[str] = []
    for tick in (0.0, 0.2, 0.4, 0.6):
        y = y0 - tick * ys
        out += [line(x0, y, w - 30, y), text(x0 - 8, y + 4, number(tick, 1), fill=SOFT, at="end")]
    path, down = "", False
    for p in run["series"]:
        if p["score"] is None:
            down = False
            continue
        path += f"{'L' if down else 'M'}{x0 + (p['at'] + 10) * xs:.1f} {y0 - p['score'] * ys:.1f}"
        down = True
    limit = y0 - run["threshold"] * ys
    out.append(line(x0, limit, w - 30, limit, SOFT, 'stroke-width="1.5" stroke-dasharray="6 4"'))
    out.append(text(x0 + 4, limit - 6, f"Eşik {number(run['threshold'], 2)}", fill=SOFT))
    out.append(
        f'<path d="{path}" fill="none" stroke="{BLUE}" stroke-width="2" stroke-linejoin="round" stroke-linecap="round"/>'
    )
    start = x0 + 900 * xs
    out += [
        line(start, 20, start, 236, SOFT),
        text(start + 6, 30, "Eklenen zararlı trafik başlıyor", fill=SOFT),
    ]
    for y, name, periods, fill in (
        (204, "Model", run["unusual"], BLUE),
        (222, "Kurallar", run["rules"]["periods"], ORANGE),
    ):
        out.append(text(x0 - 6, y + 9, name, size=11, fill=SOFT, at="end"))
        out.append(f'<rect x="{x0}" y="{y}" width="640" height="10" rx="2" fill="#f1f2f4"/>')
        for p in periods:
            wide = max((p["to"] - p["from"]) * xs, 3)
            out.append(
                f'<rect x="{x0 + p["from"] * xs:.1f}" y="{y}" width="{wide:.1f}" height="10" rx="2" fill="{fill}"/>'
            )
    for minute in (0, 15, 30, 45):
        out.append(
            text(x0 + minute * 60 * xs, 252, f"{minute}. dk", size=11, fill=SOFT, at="middle")
        )
    return svg(w, 258, out, "Kayıtlı oynatmada puan")
