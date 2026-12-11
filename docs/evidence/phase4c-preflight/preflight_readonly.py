"""Phase 4C live-acceptance preflight: read-only facts, no process started by the AğNöbet modules.

Run from deploy/professional-live with the project venv:
    ..\\..\\.venv\\Scripts\\python.exe ..\\..\\docs\\evidence\\phase4c-preflight\\preflight_readonly.py <isolation.json>

<isolation.json> holds the network facts measured beforehand with read-only PowerShell cmdlets
(Get-NetIPAddress, Get-NetRoute, Get-NetIPInterface). Every subprocess start inside this script is refused and
recorded, so engine health reports only what file hashes and pins show; nothing that needs Suricata, WSL or Docker
is executed.
"""

import json
import subprocess
import sys
import time
from pathlib import Path

attempts = []


def _refuse(*args, **kwargs):
    cmd = args[0] if args else kwargs.get("args")
    attempts.append(Path(str(cmd[0] if isinstance(cmd, (list, tuple)) else cmd).split()[0]).name)
    raise OSError("preflight_process_start_refused")


subprocess.Popen = _refuse  # type: ignore[assignment]
subprocess.run = _refuse  # type: ignore[assignment]
subprocess.check_output = _refuse  # type: ignore[assignment]

import capture_service as cs  # noqa: E402
import ids_engines as ie  # noqa: E402
import native_suricata as ns  # noqa: E402
import soc_engine  # noqa: E402
import wsl_zeek as wz  # noqa: E402

iso = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8-sig"))
facts = {
    "routes_loopback_only": all(r["InterfaceAlias"].startswith("Loopback") for r in iso["lab_routes"]),
    "lab_addresses_on_adapters": len(iso["lab_addresses"]),
    "forwarding_interfaces": int(iso["forwarding_interfaces"]),
}
isolation_ok = (facts["routes_loopback_only"] is True and facts["lab_addresses_on_adapters"] == 0
                and facts["forwarding_interfaces"] == 0)

suricata = ie.suricata_health()
zeek_pins = {name: p.is_file() for name, p in wz.PINS.items()}
out = {
    "schema": "agnobet-phase4c-preflight-v1",
    "measured_at": time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()),
    "switches": {"LAB_LIVE_PUBLISH_ENABLED": ie.LAB_LIVE_PUBLISH_ENABLED,
                 "LAB_LIVE_RUNS_ENABLED": soc_engine.LAB_LIVE_RUNS_ENABLED},
    "isolation_facts": facts, "isolation_ok": isolation_ok,
    "suricata": {k: suricata.get(k) for k in ("state", "reason", "expected_version", "binary_verified",
                                              "profile_verified")},
    "suricata_expected_sha256": ns.EXPECTED_EXE_SHA256,
    "zeek": {"expected_version": "9.0.2", "image_manifest_digest": wz.IMAGE_MANIFEST, "pins_present": zeek_pins},
    "zeek_gate_bytes": wz.ZEEK_GATE, "host_reserve_bytes": wz.wb.HOST_RESERVE,
    "attestation_ttl_s": cs.ATTESTATION_TTL_S,
    "refused_process_starts": sorted(set(attempts)),
}
print(json.dumps(out, indent=2, ensure_ascii=False))
