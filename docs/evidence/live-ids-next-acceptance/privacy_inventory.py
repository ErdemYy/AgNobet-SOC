"""Read-only privacy inventory of a finished benign measurement folder.

Prints, per file, which JSON paths hold re-identifying values and how many. Values are never printed:
only path patterns, counts and booleans. Files are opened read-only and never written.

Usage: python -I privacy_inventory.py <session-folder> [--json out.json]
"""

import hashlib
import json
import re
import sys
from pathlib import Path

GUID = re.compile(r"^\{?[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}\}?$")
IPV4 = re.compile(r"\b(?:\d{1,3}\.){3}\d{1,3}\b")
IPV6 = re.compile(r"\b(?:[0-9a-fA-F]{1,4}:){2,7}[0-9a-fA-F]{1,4}\b")
MASK_TAG = re.compile(r"·\s*[0-9a-f]{4,}")
PORT_TEXT = re.compile(r"(?:TCP|UDP)/\d+")
HEX_DIGEST = re.compile(r"^(?:live:)?[0-9a-f]{16,}$")

INTERFACE_KEYS = {"interface", "adapter"}
PORT_KEYS = re.compile(r"port", re.I)
ENDPOINT_KEYS = {"sourceEndpoint", "destinationEndpoint", "source", "destination"}
HASH_KEYS = {"dedupKey", "windowSha256", "tokenSha256", "inputSha256"}


def norm(path):
    return re.sub(r"\[\d+\]", "[]", path)


def walk(obj, path, out):
    if isinstance(obj, dict):
        for k, v in obj.items():
            walk(v, f"{path}.{k}", out)
            leaf = k
            if v is None or isinstance(v, (dict, list)):
                continue
            s = str(v)
            if leaf in INTERFACE_KEYS:
                out.setdefault("adapterGuid", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["adapterGuid"][norm(f"{path}.{k}")] += 1
            if PORT_KEYS.search(leaf) and isinstance(v, int) and not isinstance(v, bool) and "Redacted" not in leaf and "transport" not in leaf.lower():
                out.setdefault("port", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["port"][norm(f"{path}.{k}")] += 1
            if leaf in ENDPOINT_KEYS and isinstance(v, str) and MASK_TAG.search(v):
                out.setdefault("maskedEndpointTag", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["maskedEndpointTag"][norm(f"{path}.{k}")] += 1
            if leaf in HASH_KEYS and isinstance(v, str) and HEX_DIGEST.match(v):
                out.setdefault("linkableHash", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["linkableHash"][norm(f"{path}.{k}")] += 1
            if isinstance(v, str) and IPV4.search(s):
                out.setdefault("ipv4Text", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["ipv4Text"][norm(f"{path}.{k}")] += 1
            if isinstance(v, str) and IPV6.search(s) and not GUID.match(s):
                out.setdefault("ipv6Text", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["ipv6Text"][norm(f"{path}.{k}")] += 1
            if isinstance(v, str) and PORT_TEXT.search(s):
                out.setdefault("portText", {}).setdefault(norm(f"{path}.{k}"), 0)
                out["portText"][norm(f"{path}.{k}")] += 1
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            if isinstance(v, str) and HEX_DIGEST.match(v):
                out.setdefault("linkableHash", {}).setdefault(norm(f"{path}[]"), 0)
                out["linkableHash"][norm(f"{path}[]")] += 1
            walk(v, f"{path}[{i}]", out)


def inventory(folder):
    folder = Path(folder)
    report = {}
    for path in sorted(folder.rglob("*")):
        if not path.is_file():
            continue
        rel = path.relative_to(folder).as_posix()
        data = path.read_bytes()
        entry = {"bytes": len(data), "sha256": hashlib.sha256(data).hexdigest()}
        if path.suffix == ".json":
            found = {}
            walk(json.loads(data.decode("utf-8")), "$", found)
            entry["findings"] = found
        else:
            entry["findings"] = {"secretKeyMaterial": {"$file": 1}} if path.name.endswith(".key") else {}
        report[rel] = entry
    return report


if __name__ == "__main__":
    result = inventory(sys.argv[1])
    text = json.dumps(result, indent=2, ensure_ascii=False)
    if "--json" in sys.argv:
        Path(sys.argv[sys.argv.index("--json") + 1]).write_text(text + "\n", encoding="utf-8")
    print(text)
