"""DETECT-02A.2 (P11). Offline negative-control fixtures for the lab: legitimate load only.

Three families, several deterministic variants each:
- normal_web: a few clients browsing (DNS lookups, TLS handshakes, requests and responses);
- heavy_legitimate_service: a flash crowd of answered handshakes followed by data;
- large_legitimate_transfer: long established downloads and backup-like uploads, acknowledged.

Every fixture is built as bytes (ids_testkit) and replayed through the existing V1 pipeline offline.
Nothing is sent, captured or generated on a network. Labels are by construction ("constructed"):
the fixtures check how V1 behaves on legitimate shapes and can never open the metric gate.
Any V1 signal on a fixture is reported as a candidate (false alarm on a negative control).
"""

import argparse
import hashlib
import json
from collections.abc import Callable
from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

from research.detection.flood_benchmark import load_live
from research.validation import lab

SCHEMA = "agnobet-lab-negative-controls-v1"
T0 = 1_700_000_000.0
SERVER = "10.20.0.5"
type Rows = list[tuple[float, bytes]]


@dataclass(frozen=True)
class Fixture:
    family: str
    name: str
    rows: Rows
    label: str
    coverage: str
    note: str


def _builders(kit: Any) -> dict[str, Callable[..., Rows]]:
    syn, ack, psh, fin = kit.SYN, kit.ACK, kit.PSH, kit.FIN

    def client(i: int) -> str:
        return f"198.51.{i // 200}.{i % 200 + 1}"

    def tls_session(at: float, cli: str, sport: int, exchanges: int) -> Rows:
        rows: Rows = [
            (at, kit.frame(cli, SERVER, sport, 443, flags=syn)),
            (at + 0.001, kit.frame(SERVER, cli, 443, sport, flags=syn | ack)),
            (at + 0.002, kit.frame(cli, SERVER, sport, 443, flags=ack)),
        ]
        for k in range(exchanges):
            t = at + 0.003 + k * 0.05
            rows.append((t, kit.frame(cli, SERVER, sport, 443, flags=psh | ack, payload=b"q" * 80)))
            rows.append(
                (t + 0.01, kit.frame(SERVER, cli, 443, sport, flags=psh | ack, payload=b"r" * 600))
            )
            rows.append((t + 0.011, kit.frame(cli, SERVER, sport, 443, flags=ack)))
        end = at + 0.003 + exchanges * 0.05
        rows.append((end, kit.frame(cli, SERVER, sport, 443, flags=fin | ack)))
        rows.append((end + 0.001, kit.frame(SERVER, cli, 443, sport, flags=fin | ack)))
        return rows

    def normal_web(clients: int, pages: int) -> Rows:
        rows: Rows = []
        resolver = "10.20.0.53"
        for c in range(clients):
            cli = client(c)
            for p in range(pages):
                at = T0 + (c * pages + p) * 9.0 / (clients * pages)
                txid = (c * 97 + p) % 65535
                name = f"www{p % 3}.example.test"
                rows.append(
                    (
                        at,
                        kit.frame(
                            cli,
                            resolver,
                            53000 + p,
                            53,
                            proto=17,
                            payload=kit.dns_query(txid, name),
                        ),
                    )
                )
                rows.append(
                    (
                        at + 0.002,
                        kit.frame(
                            resolver,
                            cli,
                            53,
                            53000 + p,
                            proto=17,
                            payload=kit.dns_query(txid, name, response=True),
                        ),
                    )
                )
                rows += tls_session(at + 0.004, cli, 41000 + p, 3)
        return sorted(rows, key=lambda r: r[0])

    def flash_crowd(clients: int, per_client: int) -> Rows:
        rows: Rows = []
        n = clients * per_client
        for c in range(clients):
            for k in range(per_client):
                at = T0 + (c * per_client + k) * 9.0 / n
                rows += tls_session(at, client(c), 20000 + k, 1)
        return sorted(rows, key=lambda r: r[0])

    def transfer(segments: int, download: bool, peers: int) -> Rows:
        """Download: an internal host pulls from external servers. Upload: the internal host
        pushes a backup to external storage (internal -> external, the direction that the
        outbound volume detector watches)."""
        rows: Rows = []
        per = segments // peers
        for p in range(peers):
            remote = client(p)
            sport = 50000 + p
            rows += [
                (T0 - 0.5, kit.frame(SERVER, remote, sport, 443, flags=syn)),
                (T0 - 0.499, kit.frame(remote, SERVER, 443, sport, flags=syn | ack)),
                (T0 - 0.498, kit.frame(SERVER, remote, sport, 443, flags=ack)),
            ]
            for i in range(per):
                at = T0 + 9.0 * i / per + p * 1e-4
                if download:
                    rows.append(
                        (
                            at,
                            kit.frame(
                                remote, SERVER, 443, sport, flags=psh | ack, payload=b"d" * 1200
                            ),
                        )
                    )
                    if i % 2:
                        rows.append((at + 5e-5, kit.frame(SERVER, remote, sport, 443, flags=ack)))
                else:
                    rows.append(
                        (
                            at,
                            kit.frame(
                                SERVER, remote, sport, 443, flags=psh | ack, payload=b"u" * 1200
                            ),
                        )
                    )
                    if i % 2:
                        rows.append((at + 5e-5, kit.frame(remote, SERVER, 443, sport, flags=ack)))
        return sorted(rows, key=lambda r: r[0])

    return {"normal_web": normal_web, "flash_crowd": flash_crowd, "transfer": transfer}


def fixtures() -> list[Fixture]:
    kit = load_live()["ids_testkit"]
    b = _builders(kit)
    out: list[Fixture] = []
    for clients, pages in ((3, 4), (10, 5), (25, 4)):
        out.append(
            Fixture(
                "normal_web",
                f"normal_web_{clients}x{pages}",
                b["normal_web"](clients, pages),
                "benign",
                "both_directions",
                f"{clients} clients, {pages} pages each: DNS, TLS handshake, 3 exchanges",
            )
        )
    for clients, per in ((150, 12), (300, 12), (600, 6)):
        out.append(
            Fixture(
                "heavy_legitimate_service",
                f"flash_crowd_{clients}x{per}",
                b["flash_crowd"](clients, per),
                "benign",
                "both_directions",
                f"{clients} clients, {clients * per} answered handshakes with data in 9 s",
            )
        )
    for segments, download, peers in (
        (6000, True, 1),
        (12000, True, 4),
        (12000, False, 1),
        (20000, False, 2),
    ):
        kind = "download" if download else "upload"
        out.append(
            Fixture(
                "large_legitimate_transfer",
                f"{kind}_{segments}_{peers}p",
                b["transfer"](segments, download, peers),
                "benign",
                "both_directions",
                f"{peers} established {kind}(s), {segments} acknowledged 1,200-byte segments",
            )
        )
    return out


def _digest(rows: Rows, kit: Any) -> str:
    return hashlib.sha256(kit.pcap_bytes(rows)).hexdigest()


def manifest(items: list[Fixture]) -> dict[str, Any]:
    kit = load_live()["ids_testkit"]
    return {
        "schema": SCHEMA,
        "labelSource": "constructed",
        "fixtures": [
            {
                "family": f.family,
                "name": f.name,
                "packets": len(f.rows),
                "inputSha256": _digest(f.rows, kit),
                "coverage": f.coverage,
                "note": f.note,
            }
            for f in items
        ],
    }


def run() -> dict[str, Any]:
    mods = load_live()
    kit, ids = mods["ids_testkit"], mods["live_ids"]
    rows_out: list[dict[str, Any]] = []
    for f in fixtures():
        raw = kit.pcap_bytes(f.rows)
        digest = hashlib.sha256(raw).hexdigest()
        pipe = ids.run_replay(
            BytesIO(raw), mask=str, evidence={"inputSha256": digest, "fixture": "negative_control"}
        )
        detectors = sorted({s["detector"] for s in pipe.signals})
        rows_out.append(
            {
                "family": f.family,
                "name": f.name,
                "inputSha256": digest,
                "packets": len(f.rows),
                "v1": {
                    "disposition": "candidate" if detectors else "no_candidate",
                    "detectors": detectors,
                    "signals": len(pipe.signals),
                },
            }
        )
    by_family: dict[str, dict[str, int]] = {}
    for r in rows_out:
        fam = by_family.setdefault(r["family"], {"fixtures": 0, "falseCandidates": 0})
        fam["fixtures"] += 1
        fam["falseCandidates"] += r["v1"]["disposition"] == "candidate"
    return {
        "schema": SCHEMA,
        "unit": "constructed_negative_control_fixture",
        "labelSource": "constructed",
        # Constructed fixtures never satisfy the independent-label gate; no rate is computed.
        "metricGate": "NOT_MET",
        "metricBlockers": ["label_source_constructed", "insufficient_negative_units"],
        "gate": lab.METRIC_GATE,
        "families": by_family,
        "fixtures": rows_out,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    text = json.dumps(run(), indent=2, sort_keys=True) + "\n"
    if args.out:
        args.out.write_text(text, encoding="utf-8", newline="\n")
    else:
        print(text, end="")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
