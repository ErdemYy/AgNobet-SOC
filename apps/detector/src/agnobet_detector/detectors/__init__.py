"""Detector registry.

Adding a detector = one module with a ``WindowedDetector`` subclass, one
config model in ``config.DetectorsSection``, one catalog entry in
``agnobet_schema.detectors`` and templates in ``explain``. The engine core
does not change.
"""

from __future__ import annotations

from typing import Any

from agnobet_detector.base import WindowedDetector
from agnobet_detector.config import DetectionConfig
from agnobet_detector.detectors.beaconing import BeaconingDetector
from agnobet_detector.detectors.dga import DgaDetector
from agnobet_detector.detectors.dns_tunneling import DnsTunnelingDetector
from agnobet_detector.detectors.outbound_transfer import OutboundTransferDetector
from agnobet_detector.detectors.port_scan import PortScanDetector
from agnobet_detector.detectors.ssh_bruteforce import SshBruteForceDetector

REGISTRY: dict[str, type[WindowedDetector[Any]]] = {
    cls.detector_id: cls
    for cls in (
        PortScanDetector,
        SshBruteForceDetector,
        BeaconingDetector,
        DnsTunnelingDetector,
        DgaDetector,
        OutboundTransferDetector,
    )
}


def build(config: DetectionConfig) -> list[WindowedDetector[Any]]:
    """Instantiate every enabled detector with its validated configuration."""
    section = config.detectors
    out: list[WindowedDetector[Any]] = []
    for detector_id, cls in REGISTRY.items():
        cfg = getattr(section, detector_id)
        if cfg.enabled:
            out.append(cls(cfg))
    return out
