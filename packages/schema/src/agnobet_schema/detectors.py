"""Catalog of the Phase 2B behavioral detectors (static, shared metadata).

The detection worker (``agnobet_detector``) implements these detectors; the
API serves this catalog together with the configuration the worker actually
ran. A test pins the worker registry's ids and versions to this list.
"""

from __future__ import annotations

from typing import Final, TypedDict


class Localized(TypedDict):
    en: str
    tr: str


class DetectorInfo(TypedDict):
    id: str
    version: str
    name: Localized
    description: Localized
    telemetry: list[str]
    """Required normalized inputs, as ``engine:record``."""
    rules: list[str]
    techniques: list[str]
    """Techniques the detector *may* map to, when its evidence supports it."""


INTEL_SIGNAL_RULES: Final[tuple[str, ...]] = (
    "threat_intel.listed_destination",
    "threat_intel.listed_source",
)
"""Phase 3A intelligence signal rules (``agnobet-intel``): a monitored host contacted
a listed address/name, or a listed address acted. Not behavioral detectors, so not
part of the behavioral catalog below."""

DETECTOR_CATALOG: Final[list[DetectorInfo]] = [
    {
        "id": "port_scan",
        "version": "1.0.0",
        "name": {"en": "Port scanning", "tr": "Port taraması"},
        "description": {
            "en": "Many distinct ports on one host (vertical) or one port on many hosts "
            "(horizontal) with mostly rejected or unanswered attempts.",
            "tr": "Tek bir cihazda çok sayıda farklı port (dikey) veya çok sayıda cihazda tek bir "
            "port (yatay); denemelerin çoğu reddedilmiş veya yanıtsız.",
        },
        "telemetry": ["zeek:conn", "suricata:flow"],
        "rules": ["vertical", "horizontal"],
        "techniques": ["T1046"],
    },
    {
        "id": "ssh_bruteforce",
        "version": "1.0.0",
        "name": {"en": "SSH brute force", "tr": "SSH kaba kuvvet"},
        "description": {
            "en": "Repeated failed SSH authentications inferred by Zeek; without an observable "
            "outcome, only a suspected connection burst.",
            "tr": "Zeek'in çıkarsadığı tekrarlanan başarısız SSH kimlik doğrulamaları; sonuç "
            "gözlemlenemiyorsa yalnızca şüpheli bağlantı yoğunluğu.",
        },
        "telemetry": ["zeek:ssh", "zeek:conn", "suricata:flow"],
        "rules": ["failed_authentication", "connection_burst"],
        "techniques": ["T1110"],
    },
    {
        "id": "beaconing",
        "version": "1.0.0",
        "name": {"en": "C2 beaconing", "tr": "C2 beacon trafiği"},
        "description": {
            "en": "Connections to one destination at regular intervals (low jitter), optionally "
            "with consistent sizes.",
            "tr": "Tek bir hedefe düzenli aralıklarla (düşük sapma) ve isteğe bağlı olarak "
            "tutarlı boyutlarla yapılan bağlantılar.",
        },
        "telemetry": ["zeek:conn", "suricata:flow"],
        "rules": ["periodic"],
        "techniques": ["T1071"],
    },
    {
        "id": "dns_tunneling",
        "version": "1.0.0",
        "name": {"en": "DNS tunneling indicators", "tr": "DNS tünelleme göstergeleri"},
        "description": {
            "en": "High-volume, long, high-entropy, mostly unique subdomains under one parent "
            "domain; unusual record types; NXDOMAIN share.",
            "tr": "Tek bir üst alan adı altında yüksek hacimli, uzun, yüksek entropili, çoğunlukla "
            "benzersiz alt alanlar; olağandışı kayıt türleri; NXDOMAIN oranı.",
        },
        "telemetry": ["zeek:dns", "suricata:dns"],
        "rules": ["encoded_queries"],
        "techniques": ["T1071.004"],
    },
    {
        "id": "dga",
        "version": "1.0.0",
        "name": {"en": "DGA-like DNS activity", "tr": "DGA benzeri DNS etkinliği"},
        "description": {
            "en": "Bursts of algorithmic-looking registrable domain labels (entropy, vowels, "
            "consonant runs, digit mix), supported by NXDOMAIN responses.",
            "tr": "Algoritmik görünen kayıtlı alan adı etiketlerinin yoğunluğu (entropi, ünlüler, "
            "ünsüz dizileri, rakam karışımı); NXDOMAIN yanıtlarıyla desteklenir.",
        },
        "telemetry": ["zeek:dns", "suricata:dns"],
        "rules": ["dga_like_burst"],
        "techniques": ["T1568.002"],
    },
    {
        "id": "outbound_transfer",
        "version": "1.0.0",
        "name": {"en": "Unusual outbound transfer", "tr": "Olağandışı dışa aktarım"},
        "description": {
            "en": "Large, upload-dominant transfer from an internal host to an external "
            "destination; host baseline when enough history exists.",
            "tr": "İç ağdaki bir cihazdan harici bir hedefe büyük, yükleme ağırlıklı aktarım; "
            "yeterli geçmiş varsa cihaz temel çizgisi.",
        },
        "telemetry": ["zeek:conn", "suricata:flow"],
        "rules": ["unusual_upload"],
        "techniques": ["T1048"],
    },
]
