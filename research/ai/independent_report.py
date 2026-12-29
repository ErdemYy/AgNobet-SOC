# ruff: noqa: RUF001 - Turkish text
"""MASTER-14B. The kept result of ``independent_eval`` as a Turkish table. It measures nothing:
every number comes from the JSON, and one that is missing there is shown with its reason."""

from collections.abc import Iterable, Sequence
from typing import Any

type Json = dict[str, Any]
CANDIDATES = ("lightgbm", "isolation_forest", "autoencoder")
REFERENCES = ("robust", "linear_reconstruction", "target_count")
NAMES = {
    "lightgbm": "LightGBM", "isolation_forest": "Isolation Forest", "autoencoder": "Autoencoder",
    "robust": "Medyan/sapma (referans)", "linear_reconstruction": "Doğrusal (referans)",
    "target_count": "Hedef sayısı (referans)", "rules": "Sekiz V1 kuralı",
}  # fmt: skip
STATUS = {
    "PASSED_ON_ONE_COMPUTER": "Bu bilgisayarda ölçülebilen koşulları geçti; kabul değildir",
    "NOT_ENOUGH_LABELLED_TIME": "Etiketli veri yetmedi, karar verilemez",
    "REJECTED_COVERAGE": "Reddedildi: zararlı pencerelerin çoğunu puanlayamadı",
    "REJECTED_LOAD": "Reddedildi: temiz trafikte çok fazla yanlış işaret",
    "REJECTED_UNSTABLE": "Reddedildi: tohumlar birbirini tutmadı",
    "NO_ADDED_VALUE": "Reddedildi: koşulların en az biri tutmadı",
    "NOT_MEASURABLE": "En az bir koşul ölçülemedi, karar verilemez",
    "NOT_TRAINED": "Eğitilemedi",
}  # fmt: skip
WHY = {
    "no_malicious_window": "zararlı pencere yok", "no_benign_window": "temiz pencere yok",
    "too_few_malicious_windows": "çok az zararlı pencere",
    "too_few_malicious_windows_with_a_score": "puanlı zararlı pencere çok az",
    "too_few_benign_windows": "çok az temiz pencere", "nothing_marked": "hiç işaret yok",
    "too_little_clean_time": "temiz süre çok az", "no_alarm": "hiç uyarı yok",
    "too_few_clean_half_hours": "dolu temiz yarım saat çok az",
    "too_few_episodes": "saldırı dönemi çok az", "no_episode": "saldırı dönemi yok",
    "nothing_noticed": "hiçbiri fark edilmedi", "nothing_left_to_test": "sınanacak süre kalmadı",
    "the_rules_speak_in_alerts_and_have_no_score": "kuralların puanı yok",
    "too_little_clean_time_to_train": "eğitim için temiz süre yetmedi",
}  # fmt: skip


def shown(told: Json, key: str, how: str = "{:.3f}") -> str:
    """A number, or why there is none. An unknown reason keeps its code."""
    value = told.get(key)
    if value is None:
        code = (told.get("why") or {}).get(key) or told.get("whyNull")
        return f"ölçülemedi ({WHY.get(code, code)})" if code else "ölçülemedi"
    return how.format(value).replace(".", ",")


def grid(head: Sequence[str], rows: Iterable[Sequence[str]]) -> list[str]:
    line = ["| " + " | ".join(head) + " |", "|" + "---|" * len(head)]
    return [*line, *("| " + " | ".join(r) + " |" for r in rows), ""]


def text(result: Json) -> str:
    """The comparison as a person reads it. Every number comes from the JSON beside it."""
    m, methods = result["metrics"], result["metrics"]["methods"]
    part, rules = m["parts"]["test"], m["rules"]
    order = (*CANDIDATES, *REFERENCES)
    runs = [(n, r) for n in order for r in methods[n]["runs"]]

    def label(name: str, run: Json) -> str:
        return NAMES[name] + (f" · {run['seed']}" if name in CANDIDATES else "")

    whole = [(label(n, r), r["wholeRecording"]) for n, r in runs if "wholeRecording" in r]
    lines = [
        f"# Bağımsız ölçüm · {result['source']['title']}", "",
        f"Deney `{result['id']}` · plan `{result['planSha256'][:12]}` · "
        f"ölçüm özeti `{result['metricsSha256'][:12]}` · bir kez koşuldu", "",
        "Sonuç **tek bilgisayar ve tek kayıt** içindir. Kesinlik (precision), bu kayıttaki zararlı "
        "trafik payına bağlıdır. Puan, saldırı olasılığı değildir. Hiçbir model canlıda açılmaz.",
        "", "Kaynak: {title}. {publisher}. {url}. Lisans: {licence}. Ham paketler on saniyelik "
        "sayısal özetlere çevrildi; yazarlar bu kullanımı onaylamış sayılmaz.".format(
            **{k: result["source"].get(k, "") for k in ("title", "publisher", "url", "licence")}),
        "", "## Karar", "",
        *grid(("Model", "Sonuç", "Tutmayan", "Ölçülemeyen"), (
            (NAMES[n], STATUS[d["status"]],
             ", ".join(k for k, v in d.get("met", {}).items() if v is False) or "–",
             ", ".join(k for k, v in d.get("met", {}).items() if v is None) or "–")
            for n, d in m["decisions"].items())),
        "K1 (en az altı bilgisayar) tek kaynakla hiçbir zaman tutmaz; bu yüzden buradan kabul "
        "çıkmaz.", "",
        "## Ölçülen süre", "",
        *grid(("Etiket", "Pencere", "Puanlanabilir"), (
            ({"benign": "Temiz", "malicious": "Zararlı", "unknown": "Bilinmeyen"}[k], str(v),
             str(part["usable"].get(k, 0))) for k, v in part["windows"].items())),
        f"Eğitim {m['training']['windows']} pencere, sınamadan önce ve en az "
        f"{result['guardSeconds']} saniye uzakta. Temiz süre "
        f"{shown(part, 'cleanHours', '{:.2f}')} saat, saldırı dönemi "
        f"{part['episodes']}. Bilinmeyen pencere hiçbir yerde temiz sayılmadı.", "",
        "## Pencere ölçüleri", "",
        *_windows([(label(n, r), r["windows"]) for n, r in runs]),
        "Puanlanamayan zararlı pencere kaçırılmış sayılır. PR-AUC'nin şans düzeyi zararlı paydır: "
        f"{shown(runs[0][1]['windows'], 'maliciousShare') if runs else 'ölçülemedi'}. Kuralların "
        "puanı olmadığı için pencere ölçüsü yoktur.", "",
        "## Saldırı dönemleri ve yanlış uyarı", "",
        *_episodes([(label(n, r), r["episodes"], r["cleanTime"]) for n, r in runs]
                   + [(NAMES["rules"], rules, rules)]),
        *(["## LightGBM, kaydın tamamında", "",
           "LightGBM başka bilgisayarlarda eğitildi; bu kayıtta hiçbir şey öğrenmedi. Kararı bu "
           "yüzden bütün kayıttan verilir, yukarıdaki satırları yalnız karşılaştırma içindir.", "",
           *_windows([(name, r["windows"]) for name, r in whole]),
           *_episodes([(name, r["episodes"], r["cleanTime"]) for name, r in whole])]
          if whole else []),
        "## Sekiz kurala ek katkı", "",
        *grid(("Yöntem · tohum", "İkisi", "Yalnız model", "Yalnız kurallar", "Hiçbiri",
               "Eklenen yanlış uyarı / saat"), (
            (label(n, r), *(str(r["besideRules"]["episodes"][k]) for k in (
                "both", "onlyModel", "onlyRules", "neither")),
             shown(r["besideRules"], "extraFalseAlarmsPerHour", "{:.2f}")) for n, r in runs)),
        "## Maliyet", "",
        *grid(("Yöntem", "Bir puan p50 / p95, ms", "İşlemci, ms / pencere", "Eklenen bellek, MB"), (
            (NAMES[n], f"{c['scoreMs']['p50']} / {c['scoreMs']['p95']}".replace(".", ","),
             shown(c, "cpuMsPerWindow"), shown(c, "addedMiB", "{:.1f}"))
            for n, c in result["cost"].items() if n in NAMES and c)),
        "Süreler özellik çıkarımını içermez. Kuralların maliyeti burada ölçülmedi.", "",
        "## Belirsizlik", "",
        "Komşu pencereler birbirine benzer; bu yüzden aralıklar yarım saatlik bloklarla "
        "hesaplandı ve JSON dosyasındadır. Yalnız bu kaydın oynaklığını gösterirler, başka "
        "bilgisayarları değil.", "",
    ]  # fmt: skip
    return "\n".join(lines)


def _windows(rows: Iterable[tuple[str, Json]]) -> list[str]:
    head = ("Yöntem · tohum", "Precision", "Recall", "F1", "PR-AUC", "ROC-AUC", "FPR",
            "TP / FN / FP / TN", "Puanlanan zararlı")  # fmt: skip
    out = []
    for name, w in rows:
        c = w["confusion"]
        cells = (c["tp"], c["fn"] + c["fnWithoutScore"], c["fp"], c["tn"])
        out.append((
            name, *(shown(w, k) for k in ("precision", "recall", "f1", "prAuc", "rocAuc")),
            shown(w, "falsePositiveRate", "{:.4f}"), " / ".join(map(str, cells)),
            shown(w, "coverage"),
        ))  # fmt: skip
    return grid(head, out)


def _episodes(rows: Iterable[tuple[str, Json, Json]]) -> list[str]:
    head = ("Yöntem · tohum", "Görülen / dönem", "Precision", "Recall", "F1",
            "Gecikme, ortanca sn", "Yanlış uyarı / saat")  # fmt: skip
    return grid(head, (
        (name, f"{e['noticed']} / {e['episodes']}",
         *(shown(e, k) for k in ("precision", "recall", "f1")), _delay(e),
         shown(hourly, "falseAlarmsPerHour", "{:.2f}")) for name, e, hourly in rows))  # fmt: skip


def _delay(told: Json) -> str:
    delay = told.get("delaySeconds")
    if delay is None:
        return shown(told, "delaySeconds")
    return f"{delay['median']:g}".replace(".", ",")
