"""Compare the local audited PCAP with the same packets in a 128-byte PCAP stream."""

from collections import Counter
from hashlib import sha256
from io import BytesIO
import ipaddress
import json
from pathlib import Path
import subprocess
import sys

from capture import SNAPLEN, WIRESHARK
from pcap_features import FEATURES, SCHEMA, FlowExtractor, extract_stream
from verify_flow_parity import FIXTURE, PCAP_SHA


def verify():
    if FIXTURE.stat().st_size > 64 * 1024 or sha256(FIXTURE.read_bytes()).hexdigest() != PCAP_SHA:
        raise ValueError("local audit fixture identity mismatch")
    scope = frozenset(map(ipaddress.ip_address, ("10.20.0.10", "fd00:20::10")))
    offline = FlowExtractor(PCAP_SHA, scope)
    with FIXTURE.open("rb") as stream:
        full = list(extract_stream(stream, offline, snaplen_limit=65535))
    clipped = subprocess.run(
        [WIRESHARK / "editcap.exe", "-F", "pcap", "-s", str(SNAPLEN), FIXTURE, "-"],
        check=True, timeout=10, capture_output=True,
    ).stdout
    streamed = FlowExtractor(PCAP_SHA, scope)
    reduced = list(extract_stream(BytesIO(clipped), streamed))
    if full != reduced or offline.stats != streamed.stats:
        raise ValueError("offline and live-equivalent representations differ")
    vectors = [flow for flow in reduced if flow.values is not None]
    if len(reduced) != 5 or len(vectors) != 3:
        raise ValueError("incomplete local parity coverage")
    return {
        "status": "PASS", "source": "local_synthetic_pcap", "pcap_sha256": PCAP_SHA,
        "live_equivalent_pcap_sha256": sha256(clipped).hexdigest(), "schema": SCHEMA,
        "capture_snaplen": SNAPLEN, "equality": "exact", "records": dict(streamed.stats),
        "compared_flows": len(reduced), "compared_feature_vectors": len(vectors),
        "fields_per_vector": len(FEATURES), "reasons": dict(Counter(flow.end_reason for flow in reduced)),
        "abstentions": dict(Counter(flow.abstention for flow in reduced if flow.abstention)),
        "feature_sha256": [flow.feature_sha256 for flow in vectors],
    }


if __name__ == "__main__":
    result = verify()
    with Path(sys.argv[1]).open("x", encoding="utf-8") as proof:
        json.dump(result, proof, indent=2, allow_nan=False)
