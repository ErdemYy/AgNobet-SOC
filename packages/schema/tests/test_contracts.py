from __future__ import annotations

from datetime import UTC, datetime, timedelta, timezone
from typing import Any
from uuid import uuid4

import pytest
from pydantic import ValidationError

from agnobet_schema import (
    AuditEvent,
    DetectionSignal,
    Incident,
    NetworkEvent,
    Origin,
    Provenance,
    ThreatIndicator,
)
from agnobet_schema.export import DEFAULT_DIR, render

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=UTC)


def prov(origin: Origin = Origin.LIVE_CAPTURE) -> Provenance:
    return Provenance(origin=origin, producer="sensor-01", produced_at=NOW)


def event(**over: Any) -> NetworkEvent:
    """A schema-1.0 event (Phase 0 semantics). 1.1 rules are tested in test_schema_v1_1.py."""
    data: dict[str, Any] = {
        "schema_version": "1.0",
        "id": uuid4(),
        "kind": "flow",
        "sensor_id": uuid4(),
        "observed_at": NOW,
        "ingested_at": NOW + timedelta(seconds=1),
        "provenance": prov(),
        "src_ip": "10.0.0.5",
        "dst_ip": "10.0.0.9",
        "src_port": 51515,
        "dst_port": 443,
        "transport": "tcp",
    }
    data.update(over)
    return NetworkEvent.model_validate(data)


def signal(**over: Any) -> DetectionSignal:
    data: dict[str, Any] = {
        "id": uuid4(),
        "method": "signature",
        "detector": "suricata-normaliser",
        "detector_version": "0.1.0",
        "title": "Example signature match",
        "severity": "medium",
        "confidence": 0.7,
        "event_ids": [uuid4()],
        "detected_at": NOW,
        "provenance": prov(Origin.DERIVED),
    }
    data.update(over)
    return DetectionSignal.model_validate(data)


class TestTimestamps:
    def test_naive_datetime_rejected(self) -> None:
        with pytest.raises(ValidationError, match="timezone-aware"):
            event(observed_at=datetime(2026, 1, 1, 12, 0))

    def test_offset_normalised_to_utc(self) -> None:
        plus3 = timezone(timedelta(hours=3))
        e = event(observed_at=datetime(2026, 11, 14, 15, 0, tzinfo=plus3))
        assert e.observed_at == NOW
        assert e.observed_at.tzinfo == UTC

    def test_backdated_ingestion_rejected(self) -> None:
        with pytest.raises(ValidationError, match="5 minutes"):
            event(ingested_at=NOW - timedelta(hours=1))


class TestProvenance:
    def test_synthetic_derived_from_origin(self) -> None:
        assert prov(Origin.LAB_SIMULATION).is_synthetic is True
        assert prov(Origin.LIVE_CAPTURE).is_synthetic is False

    def test_synthetic_flag_cannot_be_injected(self) -> None:
        with pytest.raises(ValidationError):
            Provenance.model_validate(
                {
                    "origin": "live_capture",
                    "producer": "x",
                    "produced_at": NOW,
                    "is_synthetic": True,
                }
            )

    def test_synthetic_serialised(self) -> None:
        assert prov(Origin.LAB_SIMULATION).model_dump()["is_synthetic"] is True

    def test_event_from_external_feed_rejected(self) -> None:
        with pytest.raises(ValidationError, match="capture, replay or lab"):
            event(provenance=prov(Origin.EXTERNAL_FEED))


class TestValidation:
    def test_unknown_field_rejected(self) -> None:
        with pytest.raises(ValidationError):
            event(unexpected="x")

    def test_invalid_ip_rejected(self) -> None:
        with pytest.raises(ValidationError):
            event(src_ip="999.1.1.1")

    def test_port_range(self) -> None:
        with pytest.raises(ValidationError):
            event(dst_port=70000)

    def test_icmp_without_ports(self) -> None:
        with pytest.raises(ValidationError, match="ICMP"):
            event(transport="icmp")

    def test_contracts_are_immutable(self) -> None:
        e = event()
        with pytest.raises(ValidationError):
            e.kind = "dns"  # type: ignore[misc,assignment]

    def test_schema_version_pinned(self) -> None:
        assert event().schema_version == "1.0"
        with pytest.raises(ValidationError):
            event(schema_version="2.0")


class TestSignals:
    def test_valid_signal(self) -> None:
        assert signal(mitre_techniques=["T1046", "T1071.001"]).confidence == 0.7

    def test_bad_mitre_id(self) -> None:
        with pytest.raises(ValidationError, match="MITRE"):
            signal(mitre_techniques=["T46"])

    def test_signal_requires_events(self) -> None:
        with pytest.raises(ValidationError):
            signal(event_ids=[])

    def test_ml_anomaly_requires_score(self) -> None:
        with pytest.raises(ValidationError, match="anomaly_score"):
            signal(method="ml_anomaly")
        assert signal(method="ml_anomaly", anomaly_score=0.93).anomaly_score == 0.93

    def test_score_only_for_ml(self) -> None:
        with pytest.raises(ValidationError, match="only valid"):
            signal(anomaly_score=0.5)

    def test_signal_has_no_verdict(self) -> None:
        assert "verdict" not in DetectionSignal.model_fields
        with pytest.raises(ValidationError):
            signal(verdict="true_positive")

    def test_signal_cannot_claim_live_capture(self) -> None:
        with pytest.raises(ValidationError, match="derived"):
            signal(provenance=prov(Origin.LIVE_CAPTURE))


class TestIncidents:
    def base(self, **over: Any) -> Incident:
        data: dict[str, Any] = {
            "id": uuid4(),
            "title": "Possible internal scan",
            "severity": "high",
            "signal_ids": [uuid4()],
            "created_at": NOW,
            "updated_at": NOW,
        }
        data.update(over)
        return Incident.model_validate(data)

    def test_defaults_unconfirmed(self) -> None:
        i = self.base()
        assert i.verdict == "unconfirmed"
        assert i.status == "open"

    def test_verdict_requires_analyst(self) -> None:
        with pytest.raises(ValidationError, match="verdict_by"):
            self.base(verdict="true_positive")
        assert self.base(verdict="true_positive", verdict_by="analyst-7").verdict_by == "analyst-7"

    def test_unconfirmed_cannot_have_analyst(self) -> None:
        with pytest.raises(ValidationError):
            self.base(verdict_by="analyst-7")


class TestIndicators:
    @pytest.mark.parametrize(
        ("type_", "value", "ok"),
        [
            ("ipv4", "203.0.113.7", True),
            ("ipv4", "2001:db8::1", False),
            ("ipv6", "2001:db8::1", True),
            ("domain", "example.org", True),
            ("domain", "not a domain", False),
            ("url", "https://example.org/x", True),
            ("url", "javascript:alert(1)", False),
            ("sha256", "a" * 64, True),
            ("sha256", "A" * 64, False),
        ],
    )
    def test_value_matches_type(self, type_: str, value: str, ok: bool) -> None:
        data = {
            "id": uuid4(),
            "type": type_,
            "value": value,
            "source": "example-feed",
            "confidence": 0.5,
            "first_seen": NOW,
            "last_seen": NOW,
            "provenance": prov(Origin.EXTERNAL_FEED),
        }
        if ok:
            ThreatIndicator.model_validate(data)
        else:
            with pytest.raises(ValidationError):
                ThreatIndicator.model_validate(data)


def test_audit_action_format() -> None:
    base = {
        "id": uuid4(),
        "occurred_at": NOW,
        "actor_type": "system",
        "actor_id": "api",
        "outcome": "success",
    }
    AuditEvent.model_validate({**base, "action": "system.startup"})
    with pytest.raises(ValidationError):
        AuditEvent.model_validate({**base, "action": "DROP TABLE"})


def test_committed_json_schemas_are_current() -> None:
    """Regenerate with: uv run python -m agnobet_schema.export"""
    rendered = render()
    on_disk = {p.name: p.read_text(encoding="utf-8") for p in DEFAULT_DIR.glob("*.schema.json")}
    assert on_disk == rendered
