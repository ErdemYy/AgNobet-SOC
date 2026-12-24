"""B18 in the main API: what a stored run says about the Zeek connection log. No database."""

from datetime import UTC, datetime, timedelta

import pytest

from agnobet_api.sensors import source_state, summarize_source

FULL = {"zeek": {"conn.log": 390, "dns.log": 81}}
NOW = datetime(2026, 12, 23, 12, tzinfo=UTC)


@pytest.mark.parametrize(
    ("lines", "done", "state"),
    [
        (FULL, {"zeek": {"source_gaps": {}}}, "ok"),
        # The engine wrote it, and it was gone when it was read: the finding of rc.4.
        (FULL, {"zeek": {"source_gaps": {"conn": "missing"}}}, "missing"),
        (FULL, {"zeek": {"source_gaps": {"conn": "unreadable"}}}, "unreadable"),
        (FULL, {"zeek": {"source_gaps": {"dns": "missing"}}}, "ok"),
        ({"zeek": {"conn-26-12-23_15.00.00.log": 4}}, {"zeek": {"source_gaps": {}}}, "ok"),
        # Runs stored before this change carry no source_gaps.
        (FULL, {"zeek": {"records": 471}}, "ok"),
        ({"zeek": {"dns.log": 81}}, {"zeek": {"records": 81}}, "missing"),
        ({"zeek": {"packet_filter.log": 1}}, {"zeek": {}}, "waiting"),
        ({}, None, "waiting"),
    ],
)
def test_one_run(lines: dict[str, object], done: dict[str, object] | None, state: str) -> None:
    assert source_state(lines, done) == state


def test_runs_in_a_row_are_one_outage() -> None:
    def runs(*states: str) -> list[tuple[datetime, str]]:
        return [(NOW - timedelta(hours=i), s) for i, s in enumerate(states)]

    found = summarize_source(runs("missing", "waiting", "unreadable", "ok", "missing"))
    assert found.warning
    assert found.state == "missing"
    assert (found.since, found.last_ok_at) == (NOW - timedelta(hours=2), NOW - timedelta(hours=3))
    found = summarize_source(runs("ok", "missing"))
    assert (found.state, found.warning, found.since, found.last_ok_at) == ("ok", False, None, NOW)
    assert summarize_source([]).state == "not_configured"
    assert summarize_source(runs("waiting")).warning is False
