import collections, json, re, sys
from pathlib import Path
rules = [l for l in Path(sys.argv[1]).read_text(encoding="utf-8").splitlines() if l.startswith(("alert", "drop", "pass"))]
def kind(r):
    p = r.split()[1]
    if p == "dns" and "dns.query" in r: return "DNS sorgusu: bilinen kötü amaçlı/C2 alan adı"
    if p == "tls" and "tls.sni" in r: return "TLS SNI: bilinen C2/kötü amaçlı alan adı"
    if p == "tls" and ("tls.cert" in r or "tls.cert_" in r): return "TLS sertifika alanı: kötü amaçlı sertifika"
    if p in ("http", "http1") or "http." in r: return "HTTP: C2 check-in, yük indirme, istek kalıbı"
    if p == "ip" or (re.match(r'^\S+ \S+ \[', r)): return "IP listesi: C2 adresine bağlantı"
    if "ja3" in r or "ja4" in r: return "TLS parmak izi (JA3/JA4)"
    if p in ("tcp", "tcp-pkt", "udp") and "content:" in r: return "TCP/UDP yük imzası (protokolsüz C2 / exploit baytı)"
    return f"diğer ({p})"
groups = collections.Counter(kind(r) for r in rules)
fam = collections.Counter(re.search(r'msg:"(ET \S+)', r).group(1) for r in rules if re.search(r'msg:"(ET \S+)', r))
cls = collections.Counter(re.search(r'classtype:([^;]+);', r).group(1) for r in rules if "classtype:" in r)
noalert = sum("noalert" in r for r in rules)
created = collections.Counter((re.search(r'created_at (\d{4})', r) or [None, "?"])[1] for r in rules)
updated = collections.Counter((re.search(r'updated_at (\d{4})', r) or [None, "?"])[1] for r in rules)
cve = sum("cve " in r.lower() or "CVE-" in r for r in rules)
samples = {}
for r in rules:
    k = kind(r); samples.setdefault(k, [])
    if len(samples[k]) < 3: samples[k].append(re.search(r'msg:"([^"]+)"', r).group(1)[:110])
out = {"rules": len(rules), "noalert_setters": noalert, "detection_kinds": dict(groups.most_common()), "msg_prefix": dict(fam.most_common(12)),
       "classtypes": dict(cls.most_common(10)), "with_cve_reference": cve, "created_year": dict(sorted(created.items())),
       "updated_year": dict(sorted(updated.items())), "sample_msgs": samples}
Path(sys.argv[2]).write_text(json.dumps(out, indent=1, ensure_ascii=False), encoding="utf-8"); print(json.dumps(out, indent=1, ensure_ascii=False))
