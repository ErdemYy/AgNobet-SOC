"""What this Windows installation can and cannot see, for each of the 13 threat classes (MASTER-FINAL 07).

The class table says which detector looks for a class directly and which one only sees a side effect.
Versions, gates and the alert switch are read from ``live_ids.DETECTORS`` at every call, so the page
cannot promise more than the running rules do. Nothing here is a success rate: no class has an
independently labelled measurement, and ``measuredRate`` stays null until one exists.
"""

from live_ids import DETECTORS

SCHEMA = "agnobet-threat-coverage-v1"
STATES = ("supported", "partial", "research", "unsupported")

# id, state, detectors that look for the class, detectors that only see a side effect of it.
CLASSES = (
    ("dos", "partial", ("single_source_flood", "udp_icmp_flood"), ()),
    ("ddos", "partial", ("distributed_flood",), ("single_source_flood", "udp_icmp_flood")),
    ("port_scan", "supported", ("portscan_behavior",), ()),
    ("auth_abuse", "partial", ("auth_abuse_rate",), ()),
    ("dns_tunnel", "partial", ("dns_anomaly",), ()),
    ("dga", "partial", ("dns_anomaly",), ()),
    ("botnet", "unsupported", (), ("beacon_periodicity",)),
    ("c2_beacon", "partial", ("beacon_periodicity",), ()),
    ("exfiltration", "partial", ("outbound_volume",), ()),
    ("arp_spoofing", "unsupported", (), ()),
    ("mitm", "unsupported", (), ()),
    ("lateral_movement", "research", (), ("portscan_behavior", "auth_abuse_rate")),
    ("unusual_behaviour", "research", (), ()),
)
# Classes that share one signal: the same alert must not be read as two independent findings.
SHARED = {"dns_tunnel": ("dga",), "dga": ("dns_tunnel",)}


def _detector(name):
    spec = DETECTORS[name]
    return {"id": name, "version": spec["version"], "gate": spec["gate"], "liveAlert": spec["liveAlert"]}


def coverage():
    rows = []
    for name, state, direct, indirect in CLASSES:
        alerting = [d for d in direct if DETECTORS[d]["liveAlert"]]
        # A direct rule that may not raise alerts is research, whatever the table says.
        if state in ("supported", "partial") and not alerting:
            state = "research"
        rows.append({"id": name, "state": state, "direct": [_detector(d) for d in direct],
                     "indirect": [_detector(d) for d in indirect],
                     "sharesSignalWith": list(SHARED.get(name, ())), "measuredRate": None})
    return {"schema": SCHEMA, "profile": "windows_local", "classes": rows,
            "counts": {s: sum(r["state"] == s for r in rows) for s in STATES}}
