"""Deterministic ids of the local offline-PCAP sensors (shared by API and ingest).

Phase 1 stamped every observation with ``uuid5(NAMESPACE, "sensor|<engine>|offline-pcap")``.
Registering the offline sensor for an engine in the registry reuses exactly
that id, which links registry entries to real, persisted observations.
"""

from __future__ import annotations

from uuid import UUID, uuid5

NAMESPACE = UUID("6d1f3b8e-2a4c-5b7d-9e0f-1a2b3c4d5e6f")


def offline_sensor_id(engine: str) -> UUID:
    return uuid5(NAMESPACE, f"sensor|{engine}|offline-pcap")
