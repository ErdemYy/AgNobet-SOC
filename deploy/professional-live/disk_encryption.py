"""Disk-encryption gate for the raw PCAP spool (read-only; never enables, changes or elevates anything).

Raw PCAP may be written to a volume only when that volume is verifiably protected:

* ``Protection Status: Protection On``,
* conversion finished (``Fully Encrypted``, or ``Used Space Only Encrypted`` which Windows device
  encryption uses; both mean every block written from now on is encrypted) at ``100%``,
* at least one key protector (``None Found`` means the key is stored in the clear: Windows Home device
  encryption "waiting for activation" — encrypted on disk, but not protected),
* the volume of the spool directory is the verified volume.

Anything else (access denied, unknown or localised output, a different volume, an expired attestation) is
``BLOCKED``. There is no "skip": a non-elevated session cannot read the status, so the person provides the
output of an elevated ``manage-bde -status C:`` and :func:`accept_manage_bde_output` turns it into a short
attestation. Only allow-listed fields are kept: never the raw text, recovery passwords, key IDs or labels.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

ATTESTATION_FILE = "disk-encryption-attestation.json"
ATTESTATION_TTL_S = 24 * 3600
COMPLETE = {"fully encrypted", "used space only encrypted"}
FIELDS = {"conversion status": "conversion_status", "percentage encrypted": "percentage_encrypted",
          "encryption method": "encryption_method", "protection status": "protection_status",
          "lock status": "lock_status", "bitlocker version": "bitlocker_version"}
PROTECTOR_TYPES = ("tpm and pin and startup key", "tpm and startup key", "tpm and pin", "tpm", "numerical password",
                   "external key", "password", "smart card", "data recovery agent")
_VOLUME = re.compile(r"^\s*Volume\s+([A-Za-z]):", re.M)


def parse_manage_bde(text: str) -> dict:
    """Allow-listed fields of one ``manage-bde -status <X>:`` report. Nothing else survives parsing."""
    out: dict = {"volume": None, "key_protector_types": [], "recognised": False}
    m = _VOLUME.search(text)
    if m:
        out["volume"] = m.group(1).upper() + ":"
    in_protectors = False
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        key, sep, value = line.partition(":")
        k = key.strip().lower()
        if sep and k in FIELDS:
            out[FIELDS[k]] = value.strip()
            in_protectors = False
            continue
        if sep and k == "key protectors":
            in_protectors = True
            if value.strip().lower() == "none found":
                out["key_protector_types"] = []
                in_protectors = False
            continue
        if in_protectors:
            low = line.lower()
            if low == "none found":
                in_protectors = False
                continue
            kind = next((t for t in PROTECTOR_TYPES if low == t), None)  # bare protector names only
            if kind and kind not in out["key_protector_types"]:
                out["key_protector_types"].append(kind)  # type only; IDs and passwords below it are dropped
    out["recognised"] = out["volume"] is not None and all(
        f in out for f in ("conversion_status", "percentage_encrypted", "protection_status"))
    return out


def verdict(parsed: dict, volume: str) -> dict:
    reasons = []
    if not parsed.get("recognised"):
        reasons.append("unrecognised_output")
    if (parsed.get("volume") or "").upper() != volume.upper():
        reasons.append("volume_mismatch")
    if (parsed.get("protection_status") or "").lower() != "protection on":
        reasons.append("protection_not_on")
    if (parsed.get("conversion_status") or "").lower() not in COMPLETE:
        reasons.append("encryption_incomplete")
    pct = (parsed.get("percentage_encrypted") or "").replace(",", ".").rstrip("%").strip()
    try:
        if float(pct) < 100.0:
            reasons.append("encryption_incomplete")
    except ValueError:
        reasons.append("percentage_unknown")
    if not parsed.get("key_protector_types"):
        reasons.append("no_key_protectors_clear_key")
    return {"state": "PASS" if not reasons else "BLOCKED", "reasons": sorted(set(reasons))}


def accept_manage_bde_output(text: str, volume: str, dest: Path, *, clock=time.time) -> dict:
    """Turn the person's elevated ``manage-bde`` output into an attestation file. Returns what was stored."""
    parsed = parse_manage_bde(text)
    v = verdict(parsed, volume)
    now = clock()
    record = {"source": "user_supplied_elevated_manage_bde", "volume": volume.upper(),
              "input_sha256": hashlib.sha256(text.encode("utf-8")).hexdigest(),
              "accepted_at": now, "expires_at": now + ATTESTATION_TTL_S,
              "fields": {k: parsed.get(k) for k in ("volume", "protection_status", "conversion_status",
                                                     "percentage_encrypted", "encryption_method", "lock_status",
                                                     "key_protector_types")},
              **v}
    dest = Path(dest)
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_name(dest.name + ".tmp")
    tmp.write_text(json.dumps(record, indent=1), encoding="utf-8")
    os.replace(tmp, dest)
    return record


def probe_readonly(volume: str = "C:", *, run=subprocess.run) -> dict:
    """Ask Windows directly, without elevation. A refusal is BLOCKED, never a pass."""
    try:
        out = run(["manage-bde", "-status", volume], capture_output=True, text=True, timeout=30,
                  creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.SubprocessError):
        return {"state": "BLOCKED", "reasons": ["probe_unavailable"]}
    text = (out.stdout or "") + (out.stderr or "")
    low = text.lower()
    if out.returncode != 0 or "administrative rights" in low or ("access" in low and "denied" in low):
        return {"state": "BLOCKED", "reasons": ["access_denied_needs_elevated_check"]}
    return verdict(parse_manage_bde(text), volume)


def raw_pcap_gate(spool_root: Path, attestation: Path, *, clock=time.time, probe=None) -> dict:
    """PASS only when the spool's own volume is verified now (elevated probe) or by a fresh attestation."""
    volume = (os.path.splitdrive(os.path.abspath(spool_root))[0] or "").upper()
    if not re.fullmatch(r"[A-Z]:", volume):
        return {"state": "BLOCKED", "reasons": ["spool_volume_unknown"], "volume": volume}
    live = (probe or probe_readonly)(volume)
    if live["state"] == "PASS":
        return live | {"volume": volume, "basis": "readonly_probe"}
    try:
        att = json.loads(Path(attestation).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"state": "BLOCKED", "reasons": sorted(set(live["reasons"] + ["no_attestation"])), "volume": volume}
    reasons = []
    if att.get("volume") != volume:
        reasons.append("attestation_volume_mismatch")
    if att.get("state") != "PASS":
        reasons += ["attestation_blocked", *att.get("reasons", [])]
    now = clock()
    accepted, expires = att.get("accepted_at"), att.get("expires_at")
    if (not isinstance(accepted, (int, float)) or not isinstance(expires, (int, float))
            or expires - accepted > ATTESTATION_TTL_S or not accepted <= now < expires):
        reasons.append("attestation_expired")
    if reasons:
        return {"state": "BLOCKED", "reasons": sorted(set(reasons)), "volume": volume}
    return {"state": "PASS", "reasons": [], "volume": volume, "basis": "attestation"}


def main(argv=None) -> int:
    """``python disk_encryption.py accept C: <attestation.json>`` with the elevated output on stdin."""
    argv = sys.argv[1:] if argv is None else argv
    if len(argv) != 3 or argv[0] != "accept":
        print("usage: disk_encryption.py accept <C:> <attestation.json>  (manage-bde output on stdin)", file=sys.stderr)
        return 2
    rec = accept_manage_bde_output(sys.stdin.read(), argv[1], Path(argv[2]))
    print(json.dumps({"state": rec["state"], "reasons": rec["reasons"], "volume": rec["volume"]}))
    return 0 if rec["state"] == "PASS" else 1


if __name__ == "__main__":
    raise SystemExit(main())
