import collections, json, re, sys
from pathlib import Path
R = Path(sys.argv[1]); out = Path(sys.argv[2])
rule_re = re.compile(r'^(#\s*)?(alert|drop|reject|pass|rejectsrc|rejectdst|rejectboth)\s+(\S+)\s')
def meta(r, key):
    m = re.search(r'metadata:([^;]*);', r)
    if not m: return None
    for kv in m.group(1).split(","):
        kv = kv.strip().split(" ", 1)
        if kv[0] == key and len(kv) == 2: return kv[1].strip()
    return None
inv = {}; flowbits_set = collections.defaultdict(set); flowbits_need = collections.defaultdict(set)
classes = set(l.split(":",1)[1].split(",")[0].strip() for l in (R/"classification.config").read_text().splitlines() if l.startswith("config classification:"))
for f in sorted(R.glob("*.rules")):
    st = collections.Counter(); protos = collections.Counter(); conf = collections.Counter(); sev = collections.Counter(); cls_used = set(); reqs = collections.Counter()
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        m = rule_re.match(line)
        if not m: continue
        enabled = not m.group(1)
        st["enabled" if enabled else "disabled"] += 1
        if not enabled: continue
        protos[m.group(3)] += 1
        conf[meta(line, "confidence") or "-"] += 1; sev[meta(line, "signature_severity") or "-"] += 1
        c = re.search(r'classtype:([^;]+);', line); cls_used.add(c.group(1).strip()) if c else None
        for op, name in re.findall(r'flowbits:\s*(set|isset|isnotset|toggle|unset)\s*,\s*([^;]+);', line):
            for n in re.split(r'[|&]', name):
                (flowbits_set if op in ("set","toggle") else flowbits_need)[n.strip()].add(f.name)
        for k in re.findall(r'\brequires:\s*([^;]+);', line): reqs[k.strip()] += 1
    inv[f.name] = {"bytes": f.stat().st_size, **st, "protocols": dict(protos.most_common(8)), "confidence": dict(conf),
                   "severity": dict(sev), "unknown_classtypes": sorted(cls_used - classes), "requires": dict(reqs.most_common(5))}
out.write_text(json.dumps({"rule_files": inv, "flowbits_set": {k: sorted(v) for k, v in flowbits_set.items()},
                           "flowbits_need": {k: sorted(v) for k, v in flowbits_need.items()}}, indent=1), encoding="utf-8")
tot = collections.Counter()
print(f"{'file':38} {'on':>6} {'off':>6}  confidence(on)                       severity(on)")
for n, d in inv.items():
    tot["enabled"] += d.get("enabled", 0); tot["disabled"] += d.get("disabled", 0)
    print(f"{n:38} {d.get('enabled',0):6} {d.get('disabled',0):6}  {json.dumps(d['confidence'])[:36]:36} {json.dumps(d['severity'])[:60]}")
print("TOTAL", dict(tot))
print("unknown classtypes:", {n: d["unknown_classtypes"] for n, d in inv.items() if d["unknown_classtypes"]})
print("requires:", {n: d["requires"] for n, d in inv.items() if d["requires"]})
