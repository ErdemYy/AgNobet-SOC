import json, sys, collections
from datetime import datetime, timezone
def utc(t):
    return datetime.strptime(t, '%Y-%m-%dT%H:%M:%S.%f%z').astimezone(timezone.utc).isoformat() if t else t
from pathlib import Path
ref = [json.loads(l) for l in Path(sys.argv[1]).read_bytes().splitlines() if l.strip()]
win = [json.loads(l) for l in Path(sys.argv[2]).read_bytes().splitlines() if l.strip()]
def key(r):
    return (r["event_type"], utc(r.get("timestamp")), r.get("src_ip"), r.get("src_port"), r.get("dest_ip"), r.get("dest_port"), r.get("proto"))
print("records ref/win:", len(ref), len(win))
print("event_type ref:", dict(collections.Counter(r["event_type"] for r in ref)))
print("event_type win:", dict(collections.Counter(r["event_type"] for r in win)))
rk = {key(r): r for r in ref}; wk = {key(r): r for r in win}
print("tuple+timestamp matches:", len(rk.keys() & wk.keys()), "ref-only:", [str(x) for x in rk.keys() - wk.keys()], "win-only:", [str(x) for x in wk.keys() - rk.keys()])
def strip(o, drop=("timestamp", "start", "end", "flow_id", "pcap_cnt", "tx_id", "host", "in_iface", "pkt_src", "parent_id")):
    if isinstance(o, dict): return {k: strip(v) for k, v in o.items() if k not in drop}
    if isinstance(o, list): return [strip(x) for x in o]
    return o
diffs = 0
for k in sorted(rk.keys() & wk.keys(), key=str):
    a, b = strip(rk[k]), strip(wk[k])
    if a != b:
        diffs += 1
        for f in sorted(set(a) | set(b)):
            if a.get(f) != b.get(f): print("  DIFF", k[0], k[1], f, "ref=", json.dumps(a.get(f))[:200], "win=", json.dumps(b.get(f))[:200])
print("records differing after removing run-local fields:", diffs)
print("community ids (flow) equal:", {r["community_id"] for r in ref if r["event_type"] == "flow"} == {r["community_id"] for r in win if r["event_type"] == "flow"},
      len({r["community_id"] for r in win if r["event_type"] == "flow"}))
print("community ids (all records) equal:", sorted(r.get("community_id") or "" for r in ref) == sorted(r.get("community_id") or "" for r in win))
al = [r for r in win if r["event_type"] == "alert"]
for a in al: print("alert:", a["alert"]["signature_id"], a["alert"]["rev"], a["alert"]["signature"], a["src_ip"], a["src_port"], "->", a["dest_ip"], a["dest_port"], a["timestamp"], "flow_id", a["flow_id"])
# flow_id consistency within the windows run: every non-flow record's flow_id has a flow record
fids = {r["flow_id"] for r in win if r["event_type"] == "flow"}
print("win: every record's flow_id belongs to a flow record:", all(r.get("flow_id") in fids for r in win))
print("win: flow_id unique per flow:", len(fids) == sum(1 for r in win if r["event_type"] == "flow"))
print("ref flow_ids == win flow_ids:", fids == {r["flow_id"] for r in ref if r["event_type"] == "flow"})

for r in ref + win:
    for f in ("start", "end"):
        pass
fl = lambda rs: sorted((utc(r["flow"]["start"]), utc(r["flow"]["end"])) for r in rs if r["event_type"] == "flow")
print("flow start/end instants equal (UTC):", fl(ref) == fl(win))
