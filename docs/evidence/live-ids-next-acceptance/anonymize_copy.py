"""Write anonymised analysis copies of the 30-minute benign Wi-Fi measurement, next to this script.

Originals are opened read-only and never written, moved or deleted. Their SHA-256 is checked before and
after so the run proves they did not change.

Removed or replaced in the copies:
- adapter GUID (ledger "adapter", monitor "consents[].interface") and the adapter model description;
- consent / session / report UUIDs (they join the copies to the consent and audit records, which hold
  the GUID) -> "consent-1", "session-1";
- exact start/end clock times -> calendar date only (durations are kept).
Kept: every per-window row (evaluated, falseAlarm, activity), summaries, totals, protocol totals,
resource samples. live-alerts.json, capture-consents.json, audit-log.json and the replay key are not
copied: nothing in them is needed for the measurement statistics.

Usage: python -I anonymize_copy.py <session-folder>
"""
import hashlib
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
LEDGER_GLOB = "profile/validation/benign-*.json"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def day(stamp):
    return stamp[:10] if isinstance(stamp, str) else stamp


def ledger_copy(data, source_sha):
    out = {k: v for k, v in data.items() if k not in ("adapter", "id", "consentId", "startedAt", "endedAt")}
    out.update(schema=f"{data['schema']}+anonymised-copy", id="session-1", consentId="consent-1",
               date=day(data.get("startedAt")), containsAdapterIdentifier=False, containsPorts=False,
               containsEndpointTags=False, containsAddresses=False,
               provenance={"sourceSchema": data["schema"], "sourceSha256": source_sha,
                           "removed": ["adapter", "id", "consentId", "startedAt", "endedAt"]})
    return out


def monitor_copy(data, source_sha):
    out = {k: v for k, v in data.items() if k not in ("consents", "checks", "startedAtUtc", "endedAtUtc")}
    checks = data.get("checks") or {}
    adapter = {k: v for k, v in (checks.get("adapter") or {}).items() if k != "description"}
    consent = {k: v for k, v in (checks.get("consent") or {}).items() if k != "id"}
    out["checks"] = {"adapter": adapter, "consent": consent | {"id": "consent-1"}}
    out["date"] = day(data.get("startedAtUtc"))
    if isinstance(out.get("validation"), dict):
        validation = dict(out["validation"])
        validation["reports"] = [{k: v for k, v in r.items() if k not in ("startedAt", "endedAt")}
                                 | {"id": "session-1", "consentId": "consent-1"} for r in validation.get("reports") or []]
        out["validation"] = validation
    out["provenance"] = {"sourceSchema": data.get("schema"), "sourceSha256": source_sha,
                         "removed": ["consents", "checks.adapter.description", "checks.consent.id", "startedAtUtc", "endedAtUtc"]}
    return out


def main(folder):
    folder = Path(folder)
    originals = sorted(p for p in folder.rglob("*") if p.is_file())
    before = {p: sha(p) for p in originals}
    ledger_path = next(folder.glob(LEDGER_GLOB))
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    monitor = json.loads((folder / "monitor.json").read_text(encoding="utf-8"))
    targets = {
        HERE / "wifi-30min-ledger.anonymised.json": ledger_copy(ledger, before[ledger_path]),
        HERE / "wifi-30min-monitor.anonymised.json": monitor_copy(monitor, before[folder / "monitor.json"]),
    }
    hidden = [v for v in (ledger.get("adapter"), ledger.get("id"), ledger.get("consentId"),
                          ((monitor.get("checks") or {}).get("adapter") or {}).get("description")) if v]
    texts = {}
    for path, payload in targets.items():
        if path.exists():
            raise SystemExit(f"refusing to overwrite {path.name}")
        texts[path] = json.dumps(payload, indent=1, ensure_ascii=False) + "\n"
        if any(v in texts[path] for v in hidden):
            raise SystemExit(f"{path.name}: identifier survived anonymisation")
    for path, text in texts.items():  # written only after every copy passed the check
        path.write_text(text, encoding="utf-8")
    after = {p: sha(p) for p in originals}
    if before != after or sorted(p for p in folder.rglob("*") if p.is_file()) != originals:
        raise SystemExit("original files changed")
    print(json.dumps({"originalsUnchanged": True, "originals": len(originals),
                      "written": [p.name for p in targets]}, indent=1))


if __name__ == "__main__":
    main(sys.argv[1])
