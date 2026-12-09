"""Packaged Suricata/Zeek evidence is offline: its manifest may never carry a live label."""
import json

import pytest

import soc_engine

EVE = {"timestamp": "2026-11-14T15:05:35.000000+0000", "flow_id": 7, "event_type": "flow",
       "src_ip": "10.20.0.10", "src_port": 41000, "dest_ip": "10.20.0.80", "dest_port": 80,
       "proto": "TCP", "app_proto": "http", "community_id": "1:abc=",
       "flow": {"pkts_toserver": 3, "pkts_toclient": 2, "bytes_toserver": 300, "bytes_toclient": 200}}


def _run(tmp_path, origin):
    run = tmp_path / "596049a42fd34173b3c3377437254190"
    (run / "suricata").mkdir(parents=True)
    (run / "suricata" / "eve.json").write_text(json.dumps(EVE) + "\n", encoding="utf-8")
    manifest = {"run_id": "596049a4-2fd3-4173-b3c3-377437254190", "analyzed_at": "2026-11-14T15:05:35Z",
                "started_at": "2026-11-14T15:05:30Z", "pcap": {"sha256": "a" * 64}}
    if origin is not None:
        manifest["origin"] = origin
    (run / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    return run


@pytest.mark.parametrize("origin", ["live", "lab_live", "offline_replay", "live_capture", "external_feed", ""])
def test_evidence_run_with_a_non_offline_origin_is_refused(tmp_path, origin):
    with pytest.raises(ValueError, match="not an offline origin"):
        soc_engine._parse_run_events(_run(tmp_path, origin))


@pytest.mark.parametrize("origin, synthetic", [("lab_simulation", True), ("pcap_replay", False), (None, True)])
def test_offline_evidence_keeps_its_offline_label(tmp_path, origin, synthetic):
    run_item, events = soc_engine._parse_run_events(_run(tmp_path, origin))
    expected = origin or "lab_simulation"
    assert run_item["origin"] == expected
    assert [e["origin"] for e in events] == [expected]
    assert events[0]["is_synthetic"] is synthetic and events[0]["provenance"]["is_synthetic"] is synthetic
    assert expected not in soc_engine.LIVE_ORIGINS
    assert events[0]["provenance"]["sensor_id"] == soc_engine.SENSOR_SURICATA_ID


def test_runtime_parser_matches_the_ingest_contract_on_real_engine_output():
    """The Windows runtime and agnobet_ingest parse the same genuine Suricata 8.0.8 / Zeek 9.0.1 run
    into the same records: same engine/kind counts, same raw-line hashes, same flow community ids."""
    normalize = pytest.importorskip("agnobet_ingest.normalize")
    schema = pytest.importorskip("agnobet_schema")
    from collections import Counter
    from datetime import UTC, datetime
    from uuid import UUID

    run = soc_engine.REPO_ROOT / "data" / "runs" / "596049a42fd34173b3c3377437254190"
    if not (run / "manifest.json").is_file():
        pytest.skip("recorded engine run not present")
    item, runtime = soc_engine._parse_run_events(run)
    ctx = normalize.NormalizeContext(UUID(item["id"]), item["pcap_sha256"], schema.Origin(item["origin"]),
                                     datetime.now(UTC), "recorded")
    sur, zeek = normalize.normalize_suricata(run / "suricata" / "eve.json", ctx), normalize.normalize_zeek(run / "zeek", ctx)
    assert not sur.rejections and not zeek.rejections
    ingest = sur.events + zeek.events
    assert Counter((e["engine"], e["kind"]) for e in runtime) == Counter((e.source.engine.value, e.kind.value) for e in ingest)
    assert {(e["engine"], e["source"]["record_sha256"]) for e in runtime} == \
           {(e.source.engine.value, e.source.record_sha256) for e in ingest}
    assert {e["community_id"] for e in runtime if e["kind"] == "flow"} == \
           {e.community_id for e in ingest if e.kind.value == "flow"}
    assert {e["origin"] for e in runtime} == {e.provenance.origin.value for e in ingest} == {"lab_simulation"}
