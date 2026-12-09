import collections, json, sys, uuid
from datetime import datetime, timezone
from pathlib import Path
from agnobet_ingest import normalize
ctx = normalize.NormalizeContext(run_id=uuid.uuid4(), pcap_sha256=sys.argv[2], origin=normalize.Origin.LAB_SIMULATION,
                                 ingested_at=datetime.now(timezone.utc), engine_version="8.0.8", ruleset="agnobet-fixture+etopen-experimental-v1")
res = normalize.normalize_suricata(Path(sys.argv[1]), ctx)
evs = getattr(res, "events", res)
dump = lambda x: x.model_dump(mode="json") if hasattr(x, "model_dump") else x
ds = [dump(e) for e in evs]
print(type(res).__name__, "events:", len(ds), "rejected:", getattr(res, "rejected", "n/a"))
print("top keys:", sorted(ds[0])[:25])
def find(d, key, path=""):
    if isinstance(d, dict):
        for k, v in d.items():
            if k == key: yield path + k, v
            yield from find(v, key, path + k + ".")
print("origins:", collections.Counter(str(v) for d in ds for p, v in find(d, "origin")))
print("producers/sensors:", collections.Counter(str(v) for d in ds for p, v in list(find(d, "producer")) + list(find(d, "sensor_id"))))
print("event classes:", collections.Counter(d.get("event_type") or d.get("kind") or d.get("category") for d in ds))
print("rulesets:", collections.Counter(str(v) for d in ds for p, v in find(d, "ruleset")))
