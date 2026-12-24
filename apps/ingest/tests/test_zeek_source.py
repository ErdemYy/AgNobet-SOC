"""B18: a lost Zeek connection log is named, a quiet network is not. Fake clock, temporary files."""

from __future__ import annotations

import json
import shutil
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from agnobet_ingest import zeek_source as z
from agnobet_ingest.normalize import NormalizeContext, normalize_zeek
from agnobet_ingest.pipeline import _norm_summary
from agnobet_schema import Origin

GOLDEN = Path(__file__).parent / "data" / "golden"
RUN_ID = UUID("596049a4-2fd3-4173-b3c3-377437254190")

ROW = '{"ts":1.0,"uid":"C1","id.orig_h":"10.0.0.1","id.resp_h":"10.0.0.2","proto":"tcp"}\n'


def ctx(version: str) -> NormalizeContext:
    now = datetime(2026, 11, 14, 15, 5, 35, tzinfo=UTC)
    return NormalizeContext(RUN_ID, "4e" * 32, Origin.LAB_SIMULATION, now, version)


class Clock:
    def __init__(self) -> None:
        self.now = datetime(2026, 12, 23, 12, 0, tzinfo=UTC)

    def __call__(self) -> datetime:
        return self.now

    def pass_seconds(self, seconds: float) -> None:
        self.now += timedelta(seconds=seconds)


@pytest.fixture
def logs(tmp_path: Path) -> Path:
    shutil.copytree(GOLDEN / "zeek", tmp_path / "zeek")
    return tmp_path / "zeek"


def counts(folder: Path) -> dict[str, int]:
    return {p.name: len(p.read_bytes().splitlines()) for p in folder.glob("*.log")}


def ids(folder: Path, recorded: dict[str, int] | None = None) -> list[str]:
    return [str(e.id) for e in normalize_zeek(folder, ctx(version="9.0.1"), recorded).events]


# ---------------------------------------------------------------- the finding, then the fix


def test_the_rc4_finding_a_deleted_conn_log_is_now_named(logs: Path) -> None:
    recorded, whole = counts(logs), ids(logs)
    (logs / "conn.log").unlink()
    result = normalize_zeek(logs, ctx(version="9.0.1"), recorded)
    assert result.source_gaps == {"conn": "missing"}
    assert _norm_summary(result)["source_gaps"] == {"conn": "missing"}
    # Tolerance is unchanged: everything that is still there is normalised, nothing is rejected.
    assert result.rejections == []
    assert 0 < len(result.events) < len(whole)
    assert {str(e.id) for e in result.events} < set(whole)


def test_the_loss_is_seen_without_the_engines_own_counts(logs: Path) -> None:
    (logs / "conn.log").unlink()
    assert normalize_zeek(logs, ctx(version="9.0.1")).source_gaps == {"conn": "missing"}


def test_complete_logs_and_a_quiet_network_have_no_gap(logs: Path, tmp_path: Path) -> None:
    assert normalize_zeek(logs, ctx(version="9.0.1"), counts(logs)).source_gaps == {}
    quiet = tmp_path / "quiet"
    quiet.mkdir()
    assert normalize_zeek(quiet, ctx(version="9.0.1"), {}).source_gaps == {}
    (quiet / "conn.log").touch()
    assert normalize_zeek(quiet, ctx(version="9.0.1"), {"conn.log": 0}).source_gaps == {}


def test_a_shorter_log_is_incomplete(logs: Path) -> None:
    recorded = counts(logs)
    path = logs / "conn.log"
    path.write_bytes(b"".join(path.read_bytes().splitlines(keepends=True)[:-1]))
    assert normalize_zeek(logs, ctx(version="9.0.1"), recorded).source_gaps == {
        "conn": "incomplete"
    }


def test_another_lost_log_is_named_too(logs: Path) -> None:
    recorded = counts(logs)
    (logs / "dns.log").unlink()
    assert normalize_zeek(logs, ctx(version="9.0.1"), recorded).source_gaps == {"dns": "missing"}


def test_a_log_that_cannot_be_opened_does_not_stop_the_others(
    logs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    real = Path.open

    def refuse(self: Path, *a: object, **k: object) -> object:
        if self.name == "conn.log":
            raise PermissionError(13, "denied", r"C:\Users\someone\secret")
        return real(self, *a, **k)  # type: ignore[call-overload]

    recorded = counts(logs)
    monkeypatch.setattr(Path, "open", refuse)
    result = normalize_zeek(logs, ctx(version="9.0.1"), recorded)
    assert result.source_gaps == {"conn": "unreadable"}
    assert result.events
    assert "secret" not in json.dumps(_norm_summary(result))


# ------------------------------------------------------------------------------- rotation


@pytest.mark.parametrize("name", ["conn-26-12-23_15.00.00.log", "conn.2026-12-23-15-00-00.log"])
def test_rotation_keeps_every_record_once_with_the_same_id(logs: Path, name: str) -> None:
    recorded, whole = counts(logs), ids(logs)
    rows = (logs / "conn.log").read_bytes().splitlines(keepends=True)
    (logs / name).write_bytes(b"".join(rows[:2]))
    # copy-and-truncate can leave a record in both pieces
    (logs / "conn.log").write_bytes(b"".join(rows[1:]))
    result = normalize_zeek(logs, ctx(version="9.0.1"), recorded)
    assert sorted(str(e.id) for e in result.events) == sorted(whole)
    assert result.duplicates == 1
    assert result.source_gaps == {}
    assert not any(k.startswith("zeek.conn") for k in result.skipped)


def test_a_rotated_log_without_a_new_file_yet_is_still_whole(logs: Path) -> None:
    recorded, whole = counts(logs), ids(logs)
    (logs / "conn.log").rename(logs / "conn-26-12-23_15.00.00.log")
    result = normalize_zeek(logs, ctx(version="9.0.1"), recorded)
    assert sorted(str(e.id) for e in result.events) == sorted(whole)
    assert result.source_gaps == {}


def test_other_names_are_not_taken_for_rotated_logs() -> None:
    assert z.stream_of("conn.log") == z.stream_of("conn-26-12-23_15.00.00.log") == "conn"
    for name in ("connection.log", "conn_summary.log", "conn-.log", "conn.old", "files.log"):
        assert z.stream_of(name) is None


# ------------------------------------------------------------------------- state over time


def test_states_without_a_fault() -> None:
    clock = Clock()
    for seen, options, state in (
        (None, {"installed": False}, "not_installed"),
        (None, {}, "not_configured"),
        (z.Reading("ok", 5), {"enabled": False}, "disabled"),
        (z.Reading("waiting"), {}, "waiting"),
        (z.Reading("ok", 5), {}, "ok"),
    ):
        now = z.SourceWatch(clock).observe(seen, **options)
        assert (now["state"], now["warning"]) == (state, False)


def test_a_short_interruption_is_shown_but_gives_no_warning() -> None:
    clock = Clock()
    watch = z.SourceWatch(clock)
    watch.observe(z.Reading("ok", 5, 5))
    good = watch.last_ok_at
    clock.pass_seconds(10)
    now = watch.observe(z.Reading("unreadable", 0, 5))
    assert (now["state"], now["warning"], now["outages"]) == ("interrupted", False, 0)
    clock.pass_seconds(z.CONFIRM_SECONDS - 0.1)
    assert watch.observe(z.Reading("unreadable", 0, 5))["state"] == "interrupted"
    assert watch.last_ok_at == good
    clock.pass_seconds(5)
    now = watch.observe(z.Reading("ok", 5, 5))
    assert (now["state"], now["outages"]) == ("ok", 0)
    assert watch.last_ok_at == clock.now


def test_one_outage_is_one_notice_and_recovery_clears_it() -> None:
    clock = Clock()
    watch = z.SourceWatch(clock)
    watch.observe(z.Reading("ok", 5, 5))
    clock.pass_seconds(60)
    began = clock.now
    for _ in range(50):
        now = watch.observe(z.Reading("missing", 0, 5))
        clock.pass_seconds(z.CONFIRM_SECONDS)
    # the reason may change while the source stays away
    now = watch.observe(z.Reading("unreadable", 0, 5))
    assert (now["state"], now["warning"], now["outages"]) == ("unreadable", True, 1)
    assert now["since"] == began.isoformat().replace("+00:00", "Z")
    now = watch.observe(z.Reading("ok", 5, 5))
    assert (now["state"], now["warning"]) == ("ok", False)
    clock.pass_seconds(60)
    watch.observe(z.Reading("missing", 0, 5))
    clock.pass_seconds(z.CONFIRM_SECONDS)
    assert watch.observe(z.Reading("missing", 0, 5))["outages"] == 2


@pytest.mark.parametrize(
    ("waited", "state", "outages"),
    [(-0.001, "interrupted", 0), (0.0, "missing", 1), (0.001, "missing", 1)],
)
def test_the_notice_starts_exactly_at_the_limit(waited: float, state: str, outages: int) -> None:
    clock = Clock()
    watch = z.SourceWatch(clock)
    watch.observe(z.Reading("ok", 5, 5))
    watch.observe(z.Reading("missing", 0, 5))
    clock.pass_seconds(z.CONFIRM_SECONDS + waited)
    now = watch.observe(z.Reading("missing", 0, 5))
    assert (now["state"], now["warning"], now["outages"]) == (state, bool(outages), outages)
    assert watch.observe(z.Reading("ok", 5, 5))["state"] == "ok"


def test_a_clock_set_back_does_not_hide_a_loss() -> None:
    clock = Clock()
    watch = z.SourceWatch(clock)
    watch.observe(z.Reading("ok", 5, 5))
    watch.observe(z.Reading("missing", 0, 5))
    clock.pass_seconds(-3600)
    assert watch.observe(z.Reading("missing", 0, 5))["state"] == "missing"


def test_nothing_private_is_public() -> None:
    now = z.SourceWatch(Clock()).observe(z.Reading("missing", 0, 5))
    assert set(now) == {"source", "state", "warning", "since", "last_ok_at", "records",
                        "expected_records", "outages"}  # fmt: skip


def test_the_reader_does_not_count_unchanged_files_again(
    logs: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    reader = z.Reader(logs, counts(logs))
    first = reader.look()
    monkeypatch.setattr(z, "count", lambda paths: pytest.fail("read again"))
    assert reader.look() == first
    assert first.kind == "ok"
    monkeypatch.undo()
    (logs / "conn.log").unlink()
    assert reader.look().kind == "missing"
    (logs / "conn.log").write_text(ROW * first.records, encoding="utf-8")
    assert reader.look().kind == "ok"
