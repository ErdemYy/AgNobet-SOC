"""Build the portable AğNöbet Demo Kit folder (for a USB stick).

    python deploy/demo-kit/build_demo_kit.py [--out dist/AGNOBET-DEMO-KIT] [--include-pcap] [--pdf] [--force]

* Recordings come only from this repository's pinned catalogue (demo_studio.RECORDINGS); nothing is invented and a
  recording that is not present with its pinned SHA-256 is listed as missing, never packaged.
* PCAP bytes are copied only with --include-pcap (an explicit decision: the copy is a PCAP written to the target
  disk). Without it the kit carries the metadata, licences and hashes so the recordings can be checked later.
* --pdf prints the guide with the locally installed Microsoft Edge (headless, local file, no network).
* The kit never contains the application, engines, tokens, profiles or captured traffic.
"""

from __future__ import annotations

import argparse
import hashlib
import html
import json
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
sys.path.insert(0, str(REPO / "deploy" / "professional-live"))
import demo_studio as ds  # noqa: E402

MARKER = ".agnobet-demo-kit"
REPORTS = (
    "docs/reports/AGNOBET_DEMO_STUDIO_FINAL_TR.md", "docs/reports/AGNOBET_PHASE4C_FINAL_INTEGRATION_TR.md",
    "docs/reports/AGNOBET_PHASE4C_LIVE_PREFLIGHT_TR.md", "docs/reports/AGNOBET_THREAT_DETECTION_PHASE5A_TR.md",
    "docs/reports/AGNOBET_THREAT_DETECTION_PHASE5B_TR.md", "docs/reports/AGNOBET_SURICATA_NATIVE_WINDOWS_PHASE2_TR.md",
    "docs/reports/AGNOBET_ZEEK_REAL_ENGINE_PHASE3C_TR.md", "docs/reports/AGNOBET_FINAL_WINDOWS_PACKAGE_ACCEPTANCE_TR.md",
)
GUIDE = REPO / "docs" / "guides" / "AGNOBET_DEMO_REHBERI_TR.md"
EXPECTED = {
    "lab-fixture": "ids_signature.suricata_sid_9000001 (lab canary); no behavioural signal (normal baseline)",
    "detection-scenarios": "port_scan (vertical, horizontal), dns_tunneling, dga, ssh_connection_burst, "
                           "periodic_http_beacon, high_volume_outbound_transfer",
    "cicids2017-portscan": "live IDS PortScan replay (portscan_behavior)",
    "cicids2017-dos": "live IDS replay context (DoS recording)",
    "cicids2017-ddos": "live IDS replay context; DDoS detector is Shadow Mode only",
}
FALSE_POSITIVE = {
    "lab-fixture": "sid 9000001 matches only the synthetic canary URI; it is not an attack signature",
    "detection-scenarios": "synthetic traffic; scanners, automation and update checks can resemble these patterns",
    "cicids2017-portscan": "inventory/vulnerability scanners look alike",
    "cicids2017-dos": "not a detection claim; recording context only",
    "cicids2017-ddos": "Shadow Mode; no live alert is produced",
}
CITATION = """CIC-IDS2017 — Canadian Institute for Cybersecurity, University of New Brunswick
https://www.unb.ca/cic/datasets/ids-2017.html

Iman Sharafaldin, Arash Habibi Lashkari, Ali A. Ghorbani, "Toward Generating a New Intrusion Detection Dataset and
Intrusion Traffic Characterization", 4th International Conference on Information Systems Security and Privacy
(ICISSP), Portugal, January 2018.

Terms (UNB CIC): the datasets may be redistributed, republished and mirrored in any form provided that any use or
redistribution includes a citation to the dataset and the paper above. The excerpts in this kit are short windows
cut from the original captures; their SHA-256 values are listed in RECORDINGS.json.
"""


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def markdown_to_html(text: str, title: str) -> str:
    """Small, dependency-free renderer for the guide: headings, paragraphs, lists, tables, code, bold, inline code."""
    def inline(s):
        s = html.escape(s)
        s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
        return re.sub(r"\*\*([^*]+)\*\*", r"<strong>\1</strong>", s)

    out, lines, i = [], text.splitlines(), 0
    while i < len(lines):
        line = lines[i]
        if line.strip().startswith("```"):
            block = []
            i += 1
            while i < len(lines) and not lines[i].strip().startswith("```"):
                block.append(lines[i])
                i += 1
            out.append("<pre>" + html.escape("\n".join(block)) + "</pre>")
        elif m := re.match(r"^(#{1,4}) (.*)", line):
            out.append(f"<h{len(m.group(1))}>{inline(m.group(2))}</h{len(m.group(1))}>")
        elif line.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.fullmatch(r"\|[\s:|-]+\|", lines[i].strip()):
                    rows.append([c.strip() for c in lines[i].strip().strip("|").split("|")])
                i += 1
            i -= 1
            head, *body = rows
            out.append("<table><thead><tr>" + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr></thead><tbody>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body)
                       + "</tbody></table>")
        elif re.match(r"^\s*(\d+\.|-) ", line):
            ordered = bool(re.match(r"^\s*\d+\.", line))
            items = []
            while i < len(lines) and re.match(r"^\s*(\d+\.|-) ", lines[i]):
                items.append(re.sub(r"^\s*(\d+\.|-) ", "", lines[i]))
                i += 1
            i -= 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        elif line.strip() == "---":
            out.append("<hr>")
        elif line.strip():
            out.append(f"<p>{inline(line)}</p>")
        i += 1
    css = ("body{font-family:'Segoe UI',Arial,sans-serif;max-width:860px;margin:32px auto;color:#111;line-height:1.55;"
           "font-size:11pt}h1{font-size:22pt}h2{font-size:15pt;margin-top:28px;border-bottom:1px solid #ccc}"
           "table{border-collapse:collapse;width:100%;margin:12px 0}th,td{border:1px solid #bbb;padding:5px 7px;"
           "text-align:left;vertical-align:top;font-size:10pt}pre{background:#f3f3f3;padding:10px;white-space:pre-wrap}"
           "code{background:#f3f3f3;padding:0 3px}")
    return (f"<!DOCTYPE html><html lang=\"tr\"><head><meta charset=\"utf-8\"><title>{html.escape(title)}</title>"
            f"<style>{css}</style></head><body>" + "\n".join(out) + "</body></html>\n")


def print_pdf(html_path: Path, pdf_path: Path) -> str:
    edge = Path(os.environ.get("ProgramFiles(x86)", r"C:\Program Files (x86)")) / "Microsoft/Edge/Application/msedge.exe"
    if not edge.is_file():
        return "edge_not_found"
    try:
        subprocess.run([str(edge), "--headless", "--disable-gpu", "--no-pdf-header-footer", "--disable-extensions",
                        f"--print-to-pdf={pdf_path}", html_path.resolve().as_uri()],
                       check=False, timeout=120, capture_output=True)
    except (OSError, subprocess.TimeoutExpired) as exc:
        return f"edge_failed:{type(exc).__name__}"
    return "ok" if pdf_path.is_file() and pdf_path.stat().st_size > 1000 else "pdf_not_written"


def build(out: Path, *, include_pcap: bool, pdf: bool, force: bool) -> dict:
    if out.exists():
        if not force or not (out / MARKER).is_file():
            raise SystemExit(f"{out} exists (use --force only on a folder this script built)")
        shutil.rmtree(out)
    for sub in ("scenarios", "pcap", "reports", "presentation", "fallback", "scripts"):
        (out / sub).mkdir(parents=True)
    (out / MARKER).write_text("built by deploy/demo-kit/build_demo_kit.py\n", encoding="utf-8")
    for name in ("README-TR.md", "README-EN.md"):
        shutil.copyfile(HERE / name, out / name)
    for script in (HERE / "scripts").glob("*.ps1"):
        shutil.copyfile(script, out / "scripts" / script.name)

    recorded = ds.recorded_results()
    scenarios = [{k: sc.get(k) for k in ("id", "key", "kind", "category", "engine", "rules", "recording", "links")}
                 for sc in ds.SCENARIOS]
    (out / "scenarios" / "scenarios.json").write_text(json.dumps(
        {"schema": "agnobet-demo-scenarios-v1", "note": "Status is derived at runtime by Demo Studio from the SOC "
         "and verified recordings; this file lists the definitions only.", "scenarios": scenarios},
        indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    entries = []
    for rec in ds.RECORDINGS:
        path, state = ds.locate(rec)
        copied = False
        if include_pcap and path is not None:
            shutil.copyfile(path, out / "pcap" / rec["file"])
            copied = sha256(out / "pcap" / rec["file"]) == rec["sha256"]
        run = (recorded or {}).get("runs", {}).get(rec["id"])
        verified = ({"engines": {n: e["version"] for n, e in run["engines"].items()}, "events": run["events"],
                     "signals": [f"{s['detector']}.{s['rule']}" for s in run["signals"]],
                     "recordedAt": recorded["recordedAt"]} if run else
                    "not analysed by Suricata/Zeek in this project; live IDS replay evidence only")
        entries.append({"id": rec["id"], "file": rec["file"], "sha256": rec["sha256"], "sizeBytes": rec["size"],
                        "packets": rec["packets"], "synthetic": rec["synthetic"], "origin": rec["origin"],
                        "source": rec["source"], "license": rec["license"], "engines": rec["engines"],
                        "expectedSignal": EXPECTED[rec["id"]], "verified": verified,
                        "falsePositive": FALSE_POSITIVE[rec["id"]], "availableOnBuildMachine": path is not None,
                        "buildState": state, "includedInKit": copied})
    missing = [{"scenario": "07 UDP/ICMP flood", "reason": "no labelled PCAP in the project; window evaluation "
                "evidence only (docs/evidence/threat-detection-phase5b/udp-icmp-shadow-eval.json)"},
               {"scenario": "10 Isolated real-time PortScan", "reason": "requires an accepted live lab session; "
                "no capture has been made"}]
    (out / "pcap" / "RECORDINGS.json").write_text(json.dumps(
        {"schema": "agnobet-demo-recordings-v1", "pcapIncluded": include_pcap, "recordings": entries,
         "missingPcapScenarios": missing}, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    (out / "pcap" / "CITATION-CICIDS2017.txt").write_text(CITATION, encoding="utf-8")

    copied_reports = []
    for rel in REPORTS:
        src = REPO / rel
        if src.is_file():
            shutil.copyfile(src, out / "reports" / src.name)
            copied_reports.append(src.name)
    shutil.copyfile(ds.RECORDED_FILE, out / "fallback" / "recorded-results.json")
    (out / "fallback" / "RECORDED-SHA256.txt").write_text(
        f"{ds.RECORDED_SHA256}  recorded-results.json\nPinned in deploy/professional-live/demo_studio.py "
        "(RECORDED_SHA256). Shown as 'recorded', never as a new analysis.\n", encoding="utf-8")

    shutil.copyfile(GUIDE, out / "presentation" / GUIDE.name)
    guide_html = out / "presentation" / GUIDE.with_suffix(".html").name
    guide_html.write_text(markdown_to_html(GUIDE.read_text(encoding="utf-8"), "AğNöbet Demo Rehberi"), encoding="utf-8")
    pdf_state = print_pdf(guide_html, out / "presentation" / GUIDE.with_suffix(".pdf").name) if pdf else "not_requested"

    manifest = []
    for p in sorted(out.rglob("*")):
        if p.is_file() and p.name not in ("MANIFEST-SHA256.txt", MARKER):
            manifest.append(f"{sha256(p)}  {p.relative_to(out).as_posix()}")
    (out / "MANIFEST-SHA256.txt").write_text("\n".join(manifest) + "\n", encoding="utf-8")
    return {"out": str(out), "files": len(manifest), "pcapIncluded": [e["id"] for e in entries if e["includedInKit"]],
            "recordingsAvailable": [e["id"] for e in entries if e["availableOnBuildMachine"]],
            "reports": copied_reports, "pdf": pdf_state}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path, default=REPO / "dist" / "AGNOBET-DEMO-KIT")
    parser.add_argument("--include-pcap", action="store_true")
    parser.add_argument("--pdf", action="store_true")
    parser.add_argument("--force", action="store_true")
    args = parser.parse_args(argv)
    print(json.dumps(build(args.out, include_pcap=args.include_pcap, pdf=args.pdf, force=args.force), indent=2))


if __name__ == "__main__":
    main()
