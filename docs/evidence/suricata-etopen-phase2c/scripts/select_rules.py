"""Build the AgNobet ET Open experimental rule pack: rule-level selection from ET's own metadata."""
import collections, hashlib, json, re, sys
from pathlib import Path
R, out_dir = Path(sys.argv[1]), Path(sys.argv[2])
PACK = "agnobet-etopen-experimental-v1"
CATEGORIES = {  # file -> why it is a candidate (what the rules look for, per ET's own rule messages)
    "emerging-malware.rules": "malware C2 check-ins, payload downloads, known malware traffic patterns",
    "emerging-coinminer.rules": "cryptocurrency miner pool connections and stratum traffic",
    "botcc.rules": "connections to ET-tracked botnet C2 IP addresses",
    "botcc.portgrouped.rules": "same C2 list grouped by port (empty in this release)",
    "threatview_CS_c2.rules": "connections to Threatview-listed Cobalt Strike C2 IP addresses",
    "emerging-exploit.rules": "exploitation attempts against known vulnerabilities",
    "emerging-shellcode.rules": "shellcode and exploit payload byte patterns",
    "emerging-attack_response.rules": "responses that indicate a successful compromise (shell output, id/uid output ...)",
    "emerging-web_server.rules": "attacks against web servers (traversal, injection, webshell access)",
    "emerging-current_events.rules": "currently active campaigns",
    "emerging-dns.rules": "DNS-based threat indicators (C2 domains, DNS tunnelling, malformed queries)",
}
IP_LISTS = {"botcc.rules", "botcc.portgrouped.rules", "threatview_CS_c2.rules"}
rule_re = re.compile(r'^(alert|drop|reject|pass)\s+(\S+)\s')
def meta(r, key):
    m = re.search(r'metadata:([^;]*);', r)
    for kv in (m.group(1).split(",") if m else []):
        kv = kv.strip().split(" ", 1)
        if kv[0] == key and len(kv) == 2: return kv[1].strip()
fb_re = re.compile(r'flowbits:\s*(set|isset|isnotset|toggle|unset)\s*,\s*([^;]+);')
def bits(r, ops):
    return {n.strip() for op, names in fb_re.findall(r) if op in ops for n in re.split(r'[|&]', names)}
sid = lambda r: int(re.search(r'\bsid:\s*(\d+)', r).group(1))
all_enabled = {}  # sid -> (file, rule)
for f in sorted(R.glob("*.rules")):
    for line in f.read_text(encoding="utf-8", errors="replace").splitlines():
        if rule_re.match(line): all_enabled[sid(line)] = (f.name, line)
selected, reasons = {}, collections.Counter()
for s, (fname, r) in all_enabled.items():
    if fname not in CATEGORIES: continue
    if fname in IP_LISTS or (meta(r, "confidence") == "High" and meta(r, "signature_severity") in ("Major", "Critical")):
        selected[s] = (fname, r); reasons[fname] += 1
# flowbits closure
setters = collections.defaultdict(set)
for s, (f, r) in all_enabled.items():
    for b in bits(r, ("set", "toggle")): setters[b].add(s)
added, dropped = collections.Counter(), []
for _ in range(10):
    changed = False
    have = {b for f, r in selected.values() for b in bits(r, ("set", "toggle"))}
    for s, (f, r) in list(selected.items()):
        for b in bits(r, ("isset", "isnotset")) - have:
            if setters.get(b):
                for st in setters[b]:
                    if st not in selected: selected[st] = all_enabled[st]; added[all_enabled[st][0]] += 1; changed = True
            else:
                selected.pop(s, None); dropped.append(s); changed = True; break
    if not changed: break
rules = [selected[s][1] for s in sorted(selected)]
out_dir.mkdir(parents=True, exist_ok=True)
body = f"# {PACK}: ET Open (Proofpoint) ruleset version 11352, archive sha256 de3a777b82e46b814e5cfc44fa6b17d97c8a4b9338ffc46fe9f5be953884e52f\n" \
       "# Rule-level selection by build_etopen_pack.py. SIDs 2000000-2799999 BSD (c) Emerging Threats; see ET LICENSE.\n" + "\n".join(rules) + "\n"
pack = out_dir / "etopen-experimental.rules"; pack.write_text(body, encoding="utf-8", newline="\n")
per_file = collections.Counter(selected[s][0] for s in selected)
proto = collections.Counter(rule_re.match(r).group(2) for r in rules)
manifest = {"pack": PACK, "source": "https://rules.emergingthreats.net/open/suricata-8.0.8/emerging.rules.tar.gz",
            "et_version": "11352", "archive_sha256": "de3a777b82e46b814e5cfc44fa6b17d97c8a4b9338ffc46fe9f5be953884e52f",
            "archive_md5_published": "4f7a5f93353a52d878a2f727bec09657", "selection": "enabled AND ((confidence High AND severity Major|Critical) OR C2 IP list); flowbits closure",
            "categories": CATEGORIES, "rules": len(rules), "per_file": dict(per_file), "flowbits_setters_added": dict(added),
            "dropped_unresolvable_flowbits": dropped, "protocols": dict(proto),
            "pack_sha256": hashlib.sha256(pack.read_bytes()).hexdigest(), "pack_bytes": pack.stat().st_size}
(out_dir / "etopen-experimental.manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8", newline="\n")
print(json.dumps({k: manifest[k] for k in ("rules", "per_file", "flowbits_setters_added", "protocols", "pack_sha256", "pack_bytes")}, indent=1),
      "\ndropped:", len(dropped))
