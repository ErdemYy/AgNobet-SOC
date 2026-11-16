"""Capability registry: what this deployment can *actually* do right now.

Each capability declares, once, how its state is derived:

* ``planned``     — not built. Never reported as anything else.
* ``implemented`` — built, enabled, and every runtime dependency it needs is
  reachable at the time of the request.
* ``disabled``    — built, but switched off by configuration (e.g.
  ``AGNOBET_TELEMETRY_ACCESS=disabled``, no threat-intelligence provider
  enabled).
* ``unavailable`` — built and enabled, but a required runtime dependency
  (PostgreSQL, Redis) is down, so it cannot work at the moment.

Dependencies the API cannot observe (the Docker daemon used by the offline
analysis CLI, the detection and correlation workers) are listed as
``external`` with ``runtime_check="not_observable"``: the status then states
that the code is built and the API-side dependencies hold, not that the
worker is running. The ``detail`` is a fixed reason code, never an error
message.

Add a capability here (and only here) when it ships; the system-info test
asserts the derived status against real configuration and dependency
behavior.
"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import Literal

from pydantic import BaseModel

CapabilityStatus = Literal["implemented", "disabled", "planned", "unavailable"]
Dependency = Literal["database", "redis"]
RuntimeCheck = Literal["live", "not_observable", "none"]


class Capability(BaseModel):
    id: str
    status: CapabilityStatus
    depends_on: list[str]
    runtime_check: RuntimeCheck
    detail: str | None = None


@dataclass(frozen=True, slots=True)
class Probe:
    """Request-time facts the registry needs (all already checked by the caller)."""

    deps: dict[Dependency, bool]
    telemetry_access: str
    intel_providers_enabled: int | None
    """``None`` when it could not be read (database down or table missing)."""


Gate = Callable[[Probe], str | None]
"""Returns a ``disabled`` reason code, or ``None`` when enabled."""


@dataclass(frozen=True, slots=True)
class Spec:
    id: str
    built: bool
    deps: tuple[Dependency, ...] = ()
    external: tuple[str, ...] = ()
    gate: Gate | None = None
    notes: str = ""


def _telemetry_gate(p: Probe) -> str | None:
    return "telemetry_access_disabled" if p.telemetry_access == "disabled" else None


def _intel_gate(p: Probe) -> str | None:
    if p.intel_providers_enabled is None:
        return None  # dependency failure is reported as unavailable instead
    return None if p.intel_providers_enabled > 0 else "no_provider_enabled"


REGISTRY: tuple[Spec, ...] = (
    Spec("health_checks", built=True),
    Spec("data_contracts_v1", built=True),
    Spec("audit_log_persistence", built=True, deps=("database",)),
    # Phase 2A: local accounts, sessions, CSRF; login throttling fails closed without Redis.
    Spec("authentication", built=True, deps=("database", "redis")),
    Spec("rbac", built=True, deps=("database",)),
    Spec("sensor_registry", built=True, deps=("database",)),
    Spec("sensor_enrollment", built=False, notes="machine authentication for remote sensors"),
    # Phase 1: offline analysis of explicitly selected PCAP files (CLI + Docker engines).
    Spec("offline_pcap_analysis", built=True, deps=("database", "redis"), external=("docker",)),
    Spec("suricata_integration", built=True, external=("docker",)),
    Spec("zeek_integration", built=True, external=("docker",)),
    Spec("telemetry_read_api", built=True, deps=("database",), gate=_telemetry_gate),
    Spec("traffic_ingestion", built=False, notes="live capture / log shipping"),
    # Phase 2B: detection worker consumes Redis Streams and writes PostgreSQL.
    Spec(
        "behavioral_detection",
        built=True,
        deps=("database", "redis"),
        external=("detection_worker",),
    ),
    # Phase 2C: correlation worker reads/writes PostgreSQL only.
    Spec(
        "incident_correlation",
        built=True,
        deps=("database",),
        external=("correlation_worker",),
    ),
    Spec("incident_management_api", built=True, deps=("database",), gate=_telemetry_gate),
    # Phase 3A: provider adapters, indicator store, matching.
    Spec(
        "threat_intel_enrichment",
        built=True,
        deps=("database",),
        external=("intel_worker",),
        gate=_intel_gate,
    ),
    # Phase 3B: model registry, research/shadow inference and host baselines (CLI-driven).
    # ML never creates signals or incidents yet: that capability stays planned.
    Spec("ml_research_pipeline", built=True, deps=("database",), external=("ml_cli",)),
    Spec("ml_anomaly_signals", built=False, notes="ML output never becomes a signal in 3B"),
    Spec("response_actions", built=False, notes="no blocking or containment exists"),
)


def resolve(probe: Probe) -> list[Capability]:
    out: list[Capability] = []
    for spec in REGISTRY:
        depends = [*spec.deps, *spec.external]
        check: RuntimeCheck = (
            "not_observable" if spec.external else ("live" if spec.deps else "none")
        )
        if not spec.built:
            out.append(
                Capability(
                    id=spec.id,
                    status="planned",
                    depends_on=depends,
                    runtime_check="none",
                    detail=None,
                )
            )
            continue
        down = [d for d in spec.deps if not probe.deps.get(d, False)]
        if down:
            out.append(
                Capability(
                    id=spec.id,
                    status="unavailable",
                    depends_on=depends,
                    runtime_check=check,
                    detail=f"{down[0]}_unavailable",
                )
            )
            continue
        reason = spec.gate(probe) if spec.gate else None
        out.append(
            Capability(
                id=spec.id,
                status="disabled" if reason else "implemented",
                depends_on=depends,
                runtime_check=check,
                detail=reason,
            )
        )
    return out
