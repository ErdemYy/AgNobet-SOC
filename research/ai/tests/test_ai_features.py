"""AI-01 feature extractor: values, live/offline parity, data quality, leakage. Sends no packet."""

import ast
import math
import random
import re
import struct
import subprocess
import sys
from io import BytesIO
from ipaddress import ip_address
from pathlib import Path
from typing import Any
from unittest.mock import MagicMock

import pytest

from research.ai import features as f
from research.ai import leakage, sensor
from research.detection import flood_benchmark
from research.validation import preregistration as pr

pytestmark = pytest.mark.skipif(sys.platform != "win32", reason="Windows standalone runtime")
kit = flood_benchmark.load_live()["ids_testkit"]
ROOT = Path(__file__).resolve().parents[3]
T0 = 1_700_000_000.0  # a window boundary
NO_INBOUND = dict.fromkeys(
    ("attempts_in_refused_share", "attempts_in_unanswered_share"), "no_connection_attempt"
)
HOST, PEER = "10.9.0.20", "10.9.2.1"
S, A, P, R, F = kit.SYN, kit.ACK, kit.PSH, kit.RST, kit.FIN
type Rows = list[tuple[float, bytes]]


def session(at: float, sport: int, *, src: str = HOST, dst: str = PEER, port: int = 443) -> Rows:
    return [
        (at, kit.frame(src, dst, sport, port, flags=S)),
        (at + 0.001, kit.frame(dst, src, port, sport, flags=S | A)),
        (at + 0.002, kit.frame(src, dst, sport, port, flags=A | P, payload=b"q" * 40)),
        (at + 0.003, kit.frame(dst, src, port, sport, flags=A | P, payload=b"r" * 400)),
        (at + 0.010, kit.frame(src, dst, sport, port, flags=A | F)),
        (at + 0.011, kit.frame(dst, src, port, sport, flags=A | F)),
    ]


def background(windows: int, *, start: float = T0, per_window: int = 5) -> Rows:
    rows: Rows = []
    for n in range(windows * per_window):
        at = start + n * 10 / per_window + 0.5
        rows += session(at, 40_000 + n, dst=f"10.9.2.{n % 4 + 1}")
        rows.append((at + 0.2, kit.frame(HOST, "10.9.0.53", 50_000 + n, 53, proto=17)))
        rows.append((at + 0.21, kit.frame("10.9.0.53", HOST, 53, 50_000 + n, proto=17)))
    return rows


def run(rows: Rows, scope: tuple[str, ...] = (HOST,)) -> list[f.WindowVector]:
    return list(sensor.extract(kit.records(sorted(rows, key=lambda r: r[0])), scope))


def at(vectors: list[f.WindowVector], window: int, host: int = 0) -> f.WindowVector:
    return next(v for v in vectors if v.start == int(T0) + 10 * window and v.host == host)


# ---------------------------------------------------------------- values
def test_a_quiet_window_has_the_expected_values() -> None:
    v = at(run(background(20)), 15)
    n = v.named()
    assert v.quality["status"] == "ok"
    assert v.missing == NO_INBOUND
    assert n["packets_per_second"] == pytest.approx(4.0)  # 5 x (6 TCP + 2 UDP) in 10 s
    assert n["ip_bytes_per_second"] == pytest.approx(5 * (6 * 40 + 440 + 2 * 28) / 10)
    assert n["inbound_packet_share"] == 0.5
    assert (n["tcp_packet_share"], n["udp_packet_share"]) == (0.75, 0.25)
    assert (n["active_flows"], n["tcp_attempts_out"], n["tcp_attempts_in"]) == (10, 5, 0)
    assert (n["remote_hosts"], n["remote_hosts_contacted"]) == (5, 5)
    assert n["remote_ports_contacted"] == 2
    assert n["local_ports_targeted"] == 0
    assert n["attempts_out_refused_share"] == n["attempts_out_unanswered_share"] == 0
    assert n["log_packets_vs_previous"] == n["z_packets"] == 0


def test_attempt_outcomes_are_kept_apart_and_a_late_answer_counts() -> None:
    late = T0 + 159.9
    rows = background(20)
    for i in range(4):  # refused, each retried on the same ports as Windows does
        for again in (0.0, 0.5):
            t = T0 + 151 + i * 0.01 + again
            rows.append((t, kit.frame(HOST, PEER, 60_000 + i, 81, flags=S)))
            rows.append((t + 0.001, kit.frame(PEER, HOST, 81, 60_000 + i, flags=R | A)))
    for i in range(3):  # never answered, retransmitted once
        rows += [(T0 + 152 + d, kit.frame(HOST, PEER, 61_000 + i, 82, flags=S)) for d in (0, 1)]
    rows.append((late, kit.frame(HOST, PEER, 62_000, 443, flags=S)))
    rows.append((late + 0.4, kit.frame(PEER, HOST, 443, 62_000, flags=S | A)))  # next window
    n = at(run(rows), 15).named()
    assert n["tcp_attempts_out"] == 5 + 4 + 3 + 1
    assert n["attempts_out_refused_share"] == pytest.approx(4 / 13)
    assert n["attempts_out_unanswered_share"] == pytest.approx(3 / 13)
    assert n["syn_repeat_share"] == pytest.approx(7 / 20)


def test_a_change_moves_the_deviation_features_and_names_the_direction() -> None:
    rows = background(20)
    for i in range(300):
        rows.append((T0 + 150 + i * 0.03, kit.frame(f"10.8.{i % 200}.7", HOST, 1024 + i, 80)))
    vectors = run(rows)
    n = at(vectors, 15).named()
    assert (n["tcp_attempts_in"], n["tcp_attempts_out"]) == (300, 5)
    assert n["attempts_in_unanswered_share"] == 1
    assert n["local_ports_targeted"] == 1
    assert n["remote_hosts"] == 205
    for name in ("z_packets", "z_remote_hosts", "z_tcp_attempts"):
        assert (n[name] or 0) > 5
    assert (n["log_packets_vs_previous"] or 0) > 1
    after = at(vectors, 16).named()  # one burst does not shift the median baseline
    assert after["z_packets"] == 0
    assert (after["log_packets_vs_previous"] or 0) < -1


def test_two_local_hosts_are_separate_units() -> None:
    a, b = "127.77.0.10", "127.77.0.20"
    rows = [r for n in range(60) for r in session(T0 + n, 41_000 + n, src=a, dst=b, port=8080)]
    vectors = run(rows, (a, b))
    client, server = at(vectors, 4).named(), at(vectors, 4, 1).named()
    assert (client["tcp_attempts_out"], client["tcp_attempts_in"]) == (10, 0)
    assert (server["tcp_attempts_out"], server["tcp_attempts_in"]) == (0, 10)


# ---------------------------------------------------------------- missing is never zero
def test_what_the_capture_cannot_show_is_missing_with_a_reason() -> None:
    vectors = run(background(20))
    first, second = at(vectors, 0), at(vectors, 1)
    assert "partial_window" in first.quality["flags"]
    assert first.missing["z_packets"] == "partial_window"
    assert second.missing["flow_age_mean_s"] == "flow_warmup"
    assert second.missing["z_packets"] == "baseline_warmup"
    assert second.missing["log_packets_vs_previous"] == "previous_window_not_observed"
    assert second.named()["z_packets"] is None
    assert math.isnan(second.row()[f.FEATURES.index("z_packets")])
    assert at(vectors, 13).missing == NO_INBOUND


def test_an_unanswered_attempt_needs_a_view_of_both_directions() -> None:
    rows = [(T0 + i * 0.1, kit.frame(HOST, PEER, 40_000 + i, 80, flags=S)) for i in range(400)]
    v = at(run(rows), 2)
    assert v.named()["tcp_attempts_out"] == 100
    assert v.missing["attempts_out_unanswered_share"] == "reverse_direction_not_seen"
    assert v.quality["bothDirectionsSeen"] is False


def test_only_an_observed_silence_is_a_zero_in_the_baseline() -> None:
    other = [(T0 + n + 0.5, kit.frame("10.1.1.1", "10.1.1.2", 1, 2, proto=17)) for n in range(400)]
    early, back = background(3), background(1, start=T0 + 300)
    quiet = at(run(early + back + other), 30)  # the sensor kept recording other traffic
    assert quiet.named()["log_packets_vs_previous"] == pytest.approx(math.log(41))
    assert quiet.quality["baselineWindows"] == 29
    silent = at(run([*early, *back, *other[310:]]), 30)  # nothing recorded at all
    assert silent.missing["log_packets_vs_previous"] == "previous_window_not_observed"
    assert silent.missing["z_packets"] == "baseline_warmup"


def test_truncation_regression_loss_and_capacity_are_reported(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    good = kit.records(background(3))
    fragment = bytearray(kit.frame(PEER, HOST, 1, 2, proto=17, payload=b"x" * 30))
    fragment[20] = 0x20  # more fragments
    offload = bytearray(kit.frame(HOST, PEER, 5, 443, flags=A, payload=b"x" * 60))
    offload[16:18] = b"\0\0"  # segmentation offload: IP length zero
    windows = sensor.extractor([HOST])
    out: list[f.WindowVector] = []
    for row in good:
        out += windows.feed(row)
        if row[0] == good[15][0]:
            out += windows.feed((row[0], len(fragment), bytes(fragment)))
            out += windows.feed((row[0], len(offload), bytes(offload)))
            out += windows.feed((row[0] - 5, row[1], row[2]))
            windows.report_loss(3)
    out += windows.finish()
    v = at(out, 0)
    assert {
        "timestamp_regression", "sensor_loss", "undecodable_ip_header", "ip_length_missing",
        "incomplete_transport_header",
    } <= set(v.quality["flags"])  # fmt: skip
    assert v.quality["lostRecords"] == 3
    assert v.missing["ip_bytes_per_second"] == "ip_length_missing"
    assert v.missing["iat_mean_ms"] == "timestamp_regression"
    assert at(run(background(3)), 1).quality["lostRecords"] is None  # unknown, not zero
    monkeypatch.setattr(f, "MAX_STATE", 8)
    full = at(run(background(3)), 1)
    assert full.missing["remote_hosts"] == "state_capacity"
    assert full.named()["packets_per_second"] is not None


def test_state_is_released_and_bad_input_is_refused() -> None:
    windows = sensor.extractor([HOST])
    for row in kit.records(background(12)):
        windows.feed(row)
    assert len(windows.windows) <= 2
    assert windows.state < 60
    assert len(windows.flows) < 60
    windows.finish()
    assert windows.state == 0
    with pytest.raises(f.FeatureError):
        windows.finish()
    with pytest.raises(f.FeatureError):
        sensor.extractor([])
    with pytest.raises(f.FeatureError):
        sensor.extractor([HOST]).feed((float("nan"), 60, b""))


# ---------------------------------------------------------------- live / offline parity
def _pcap(rows: Rows, *, snaplen: int, null: bool = False) -> bytes:
    out = [struct.pack("<IHHiIII", 0xA1B2C3D4, 2, 4, 0, 0, snaplen, 0 if null else 1)]
    for stamp, data in rows:
        body = struct.pack("<I", 2) + data[14:] if null else data
        cut, sec = body[:snaplen], int(stamp)
        usec = round((stamp - sec) * 1e6)
        out.append(struct.pack("<IIII", sec, usec, len(cut), len(body)) + cut)
    return b"".join(out)


def _through_the_live_reader(data: bytes, scope: tuple[str, ...], *, lab: bool) -> Any:
    """The product's own Capture.consume loop on a fake dumpcap pipe; no process, no adapter."""
    capture = sensor.capture_module().Capture()
    capture.state, capture.lab = "starting", lab
    windows, out = sensor.extractor(scope), []
    original = capture.observe

    def observe(record: Any, *args: Any) -> None:
        out.extend(windows.feed(record))
        original(record, *args)

    capture.observe = observe
    process = MagicMock()
    process.stdout, process.wait.return_value, process.poll.return_value = BytesIO(data), 0, 0
    capture.consume(process, {ip_address(a) for a in scope})
    assert capture.state == "stopped"
    assert capture.records_observed > 0
    return out + windows.finish()


def test_live_reader_and_offline_replay_give_identical_vectors() -> None:
    rows = sorted(
        background(18) + [(t, d[:14] + d[14:]) for t, d in kit.vertical_scan(HOST, PEER, T0 + 150)],
        key=lambda r: r[0],
    )
    full = list(sensor.extract(sensor.records(BytesIO(_pcap(rows, snaplen=65_535))), [HOST]))
    live = _through_the_live_reader(_pcap(rows, snaplen=128), (HOST,), lab=False)
    assert full == live
    assert len(full) == 18
    assert sum(v is not None for w in full for v in w.values) > 500


def test_the_loopback_link_type_gives_the_same_vectors() -> None:
    a, b = "127.77.0.10", "127.77.0.20"
    rows = [r for n in range(60) for r in session(T0 + n, 41_000 + n, src=a, dst=b)]
    ethernet = list(sensor.extract(sensor.records(BytesIO(_pcap(rows, snaplen=65_535))), [a, b]))
    loopback = _through_the_live_reader(_pcap(rows, snaplen=118, null=True), (a, b), lab=True)
    assert ethernet == loopback


# ---------------------------------------------------------------- leakage
def _mixed(shift: float = 0.0, seed: int | None = None) -> tuple[Rows, str]:
    """Background plus a burst; with a seed every address, MAC and client port is renamed."""
    rows = background(16)
    rows += [
        (T0 + 140 + i * 0.05, kit.frame(f"10.8.0.{i % 50 + 1}", HOST, 30_000 + i, 80))
        for i in range(150)
    ]
    rows.sort(key=lambda r: r[0])
    if seed is None:
        return [(t + shift, d) for t, d in rows], HOST
    rng = random.Random(seed)  # noqa: S311 - test data
    names: dict[bytes, bytes] = {}
    ports = dict(zip(range(20_000, 65_536), rng.sample(range(20_000, 65_536), 45_536), strict=True))
    out: Rows = []
    for t, d in rows:
        b = bytearray(d)
        b[:12] = rng.randbytes(12)
        for i in (26, 30):
            old = bytes(b[i : i + 4])
            while old not in names:
                new = bytes([11, *rng.randbytes(3)])
                if new not in names.values():
                    names[old] = new
            b[i : i + 4] = names[old]
        for i in (34, 36):
            port = int.from_bytes(b[i : i + 2], "big")
            b[i : i + 2] = ports.get(port, port).to_bytes(2, "big")
        out.append((t + shift, bytes(b)))
    return out, str(ip_address(names[ip_address(HOST).packed]))


def test_identity_and_clock_time_cannot_reach_the_vector() -> None:
    base = run(_mixed()[0])
    renamed, host = _mixed(shift=86_400 * 200 + 7 * 3600, seed=3)
    other = run(renamed, (host,))
    assert [v.start for v in base] != [v.start for v in other]
    assert len(base) == len(other)
    for x, y in zip(base, other, strict=True):
        assert x.missing == y.missing
        # Shifted epochs change float rounding below a microsecond; nothing else may differ.
        assert x.row() == pytest.approx(y.row(), rel=1e-6, abs=1e-6, nan_ok=True)


def test_vectors_keep_their_contract_and_carry_no_identity() -> None:
    vectors = run(_mixed()[0])
    assert leakage.schema_problems() == []
    assert all(leakage.vector_problems(v) == [] for v in vectors)
    assert HOST not in repr(vectors)
    assert "10.8." not in repr(vectors)
    assert leakage.schema_problems(["src_address", "label_id"]) != []
    broken = f.WindowVector(0, 0, (0.0,) * len(f.FEATURES), {"z_packets": "x"}, {})
    assert "unexplained_missing:z_packets" in leakage.vector_problems(broken)


def test_the_schema_is_pinned() -> None:
    assert len(f.FEATURES) == 37
    assert f.SCHEMA_SHA256 == "656146b95519a33652084228faeb34aad2718f1d43eccf25ebe899920d0d3831"


def test_the_research_component_stands_apart() -> None:
    folder = ROOT / "research/ai"
    for path in folder.glob("*.py"):
        for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
            names = (
                [a.name for a in node.names]
                if isinstance(node, ast.Import)
                else [node.module or ""]
                if isinstance(node, ast.ImportFrom)
                else []
            )
            assert not any(n.startswith("research.validation") or "live_alerts" in n for n in names)
    users = [
        *(ROOT / "deploy/professional-live").glob("*.py"),
        *folder.parent.glob("validation/*.py"),
    ]
    # The extractor and its schema are all of the research that reaches the product, and only four
    # side processes use them: the shadow process (AI-03), the trial on a stored recording
    # (MASTER-13), that recording's playback (MASTER-14D) and the lesson demonstration (MASTER-15).
    # The catalogue names one command as text for the page; it imports nothing.
    named = {p.name: p.read_text(encoding="utf-8") for p in users if not p.name.startswith("test_")}
    found = {n: set(re.findall(r"research\.ai[.\w]*", text)) for n, text in named.items()}
    assert {n: f for n, f in found.items() if f} == EXTRACTOR_USERS | {
        "ai_trial_catalog.py": {"research.ai.trials"}
    }
    assert pr.seal_problems() == []


EXTRACTOR_USERS = {
    "ai_lesson_worker.py": {"research.ai.features2"},
    "ai_replay_worker.py": {"research.ai.features2"},
    "ai_shadow_worker.py": {"research.ai.fast", "research.ai.features2"},
    "ai_trial.py": {"research.ai.fast"},
    "ai_trial_worker.py": {"research.ai.features2"},
}


def test_the_server_itself_never_loads_research() -> None:
    """What a server process imports must not bring the extractor or a training library along."""
    code = (
        "import sys; sys.path[:0] = ['deploy/professional-live', 'deploy/professor-demo']; "
        "import ai_lesson, ai_replay_run, ai_shadow, ai_trial, ai_trial_run, server; "
        "print([m for m in sys.modules if m.split('.')[0] in ('research', 'numpy', 'sklearn')])"
    )
    told = subprocess.run(  # noqa: S603 - this interpreter with fixed code
        [sys.executable, "-c", code], cwd=ROOT, capture_output=True, text=True, check=True
    )
    assert told.stdout.strip() == "[]"


def research_imports(text: str) -> set[str]:
    """Every research module that a source file imports, however the import is written."""
    out = set[str]()
    for node in ast.walk(ast.parse(text)):
        if isinstance(node, ast.Import):
            out |= {a.name for a in node.names if a.name.split(".")[0] == "research"}
        elif isinstance(node, ast.ImportFrom) and (node.module or "").split(".")[0] == "research":
            assert node.module
            whole = node.module.count(".") < 2  # `from research.ai import x` names a module
            out |= {f"{node.module}.{a.name}" for a in node.names} if whole else {node.module}
    return out


def test_no_product_file_imports_research_in_another_spelling() -> None:
    # MASTER-04: the text search above does not see `from research import ai`; this does.
    assert research_imports("from research import ai") == {"research.ai"}
    assert research_imports("import research.ai.models as m") == {"research.ai.models"}
    assert research_imports("from research.ai import train2") == {"research.ai.train2"}
    used = {
        p.name: found
        for p in (ROOT / "deploy/professional-live").glob("*.py")
        if not p.name.startswith("test_")
        and (found := research_imports(p.read_text(encoding="utf-8")))
    }
    assert used == EXTRACTOR_USERS


def test_preregistered_lab_material_is_refused(tmp_path: Path) -> None:
    (tmp_path / "attack-lab-runs").mkdir()
    (tmp_path / "x.pcap").write_bytes(b"")
    for path in (tmp_path / "x.pcap", tmp_path / "attack-lab-runs" / "a.json"):
        with pytest.raises(PermissionError):
            sensor.open_recording(path)
