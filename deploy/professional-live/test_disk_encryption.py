"""Disk-encryption gate: parsing, verdicts, attestation privacy and the pipeline start block.

No test runs manage-bde (the repository guard refuses it); probes are injected.
"""

import json

import capture_pipeline as cp
import disk_encryption as de
import pytest
from test_capture_pipeline import ADAPTER, FakePopen, consent

# The elevated output provided by the person on 10 Dec 2026 (device encryption waiting for activation).
OBSERVED_C = """BitLocker Drive Encryption: Configuration Tool version 10.0.26100
Copyright (C) 2013 Microsoft Corporation. All rights reserved.

Volume C: []
[OS Volume]

    Size:                 475,77 GB
    BitLocker Version:    2.0
    Conversion Status:    Used Space Only Encrypted
    Percentage Encrypted: 100,0%
    Encryption Method:    XTS-AES 128
    Protection Status:    Protection Off
    Lock Status:          Unlocked
    Identification Field: Unknown
    Key Protectors:       None Found
"""

RECOVERY = "123456-234567-345678-456789-567890-678901-789012-890123"
PROTECTED_C = f"""Volume C: [Personal Label]
[OS Volume]

    Size:                 475,77 GB
    BitLocker Version:    2.0
    Conversion Status:    Fully Encrypted
    Percentage Encrypted: 100,0%
    Encryption Method:    XTS-AES 128
    Protection Status:    Protection On
    Lock Status:          Unlocked
    Identification Field: Unknown
    Key Protectors:
        TPM
        Numerical Password
          ID: {{11111111-2222-3333-4444-555555555555}}
          Password:
            {RECOVERY}
"""
DENIED = """ERROR: An attempt to access a required resource was denied.
Check that you have administrative rights on the computer."""
NOW = 1_800_000_000.0


def test_observed_output_is_encrypted_but_not_protected_so_raw_pcap_stays_blocked(tmp_path):
    parsed = de.parse_manage_bde(OBSERVED_C)
    assert parsed["volume"] == "C:" and parsed["key_protector_types"] == [] and parsed["recognised"]
    v = de.verdict(parsed, "C:")
    assert v == {"state": "BLOCKED", "reasons": ["no_key_protectors_clear_key", "protection_not_on"]}
    rec = de.accept_manage_bde_output(OBSERVED_C, "C:", tmp_path / de.ATTESTATION_FILE, clock=lambda: NOW)
    assert rec["state"] == "BLOCKED"
    gate = de.raw_pcap_gate(tmp_path / "C-drive" / "pcap-spool", tmp_path / de.ATTESTATION_FILE, clock=lambda: NOW,
                            probe=lambda v: {"state": "BLOCKED", "reasons": ["access_denied_needs_elevated_check"]})
    assert gate["state"] == "BLOCKED" and "attestation_blocked" in gate["reasons"]


def test_protected_volume_passes_and_secrets_never_reach_the_attestation(tmp_path):
    parsed = de.parse_manage_bde(PROTECTED_C)
    assert parsed["key_protector_types"] == ["tpm", "numerical password"]
    assert de.verdict(parsed, "C:") == {"state": "PASS", "reasons": []}
    dest = tmp_path / de.ATTESTATION_FILE
    rec = de.accept_manage_bde_output(PROTECTED_C, "C:", dest, clock=lambda: NOW)
    text = dest.read_text(encoding="utf-8")
    for secret in (RECOVERY, "11111111-2222", "Personal Label", "475,77"):
        assert secret not in text  # recovery password, key ID, volume label, size: none are stored
    assert set(json.loads(text)) == {"source", "volume", "input_sha256", "accepted_at", "expires_at", "fields",
                                     "state", "reasons"}
    assert rec["fields"]["protection_status"] == "Protection On"


@pytest.mark.parametrize("change, reason", [
    (("Protection On", "Protection Off"), "protection_not_on"),
    (("Fully Encrypted", "Encryption in Progress"), "encryption_incomplete"),
    (("100,0%", "63,5%"), "encryption_incomplete"),
    (("Volume C:", "Volume D:"), "volume_mismatch"),
])
def test_any_weaker_state_is_blocked(change, reason):
    v = de.verdict(de.parse_manage_bde(PROTECTED_C.replace(*change)), "C:")
    assert v["state"] == "BLOCKED" and reason in v["reasons"]


def test_unknown_denied_or_localised_output_is_blocked():
    for text in (DENIED, "", "Birim C: [OS]\n    Koruma Durumu: Koruma Açık\n"):
        v = de.verdict(de.parse_manage_bde(text), "C:")
        assert v["state"] == "BLOCKED" and "unrecognised_output" in v["reasons"]

    class Out:
        returncode, stdout, stderr = 3, DENIED, ""
    assert de.probe_readonly("C:", run=lambda *a, **k: Out())["reasons"] == ["access_denied_needs_elevated_check"]

    def missing(*a, **k):
        raise FileNotFoundError
    assert de.probe_readonly("C:", run=missing) == {"state": "BLOCKED", "reasons": ["probe_unavailable"]}


def test_gate_needs_the_spool_volume_a_fresh_attestation_and_never_skips(tmp_path):
    denied = lambda v: {"state": "BLOCKED", "reasons": ["access_denied_needs_elevated_check"]}  # noqa: E731
    att = tmp_path / de.ATTESTATION_FILE
    spool = tmp_path / "pcap-spool"
    volume = de.os.path.splitdrive(de.os.path.abspath(spool))[0].upper()
    g = de.raw_pcap_gate(spool, att, clock=lambda: NOW, probe=denied)
    assert g["state"] == "BLOCKED" and set(g["reasons"]) == {"access_denied_needs_elevated_check", "no_attestation"}
    de.accept_manage_bde_output(PROTECTED_C.replace("Volume C:", f"Volume {volume}"), volume, att, clock=lambda: NOW)
    assert de.raw_pcap_gate(spool, att, clock=lambda: NOW + 60, probe=denied)["state"] == "PASS"
    expired = de.raw_pcap_gate(spool, att, clock=lambda: NOW + de.ATTESTATION_TTL_S, probe=denied)
    assert expired["reasons"] == ["attestation_expired"]
    body = json.loads(att.read_text()) | {"volume": "Z:"}
    att.write_text(json.dumps(body))
    mismatch = de.raw_pcap_gate(spool, att, clock=lambda: NOW + 60, probe=denied)
    assert "attestation_volume_mismatch" in mismatch["reasons"]
    body = json.loads(att.read_text()) | {"volume": volume, "expires_at": NOW + 10 * de.ATTESTATION_TTL_S}
    att.write_text(json.dumps(body))  # a hand-extended expiry is not accepted
    assert "attestation_expired" in de.raw_pcap_gate(spool, att, clock=lambda: NOW + 60, probe=denied)["reasons"]
    live = lambda v: {"state": "PASS", "reasons": []}  # noqa: E731 - an elevated session reads it directly
    assert de.raw_pcap_gate(spool, tmp_path / "none.json", probe=live)["basis"] == "readonly_probe"


def test_pipeline_refuses_raw_pcap_until_encryption_is_verified(tmp_path):
    _, c = consent(tmp_path)
    audit = []
    blocked = lambda root: {"state": "BLOCKED", "reasons": ["protection_not_on"], "volume": "C:"}  # noqa: E731
    pl = cp.CapturePipeline(tmp_path / "profile" / "pcap-spool", tmp_path / "runs", tmp_path / "l.jsonl",
                            disk_free=lambda p: 100 * 1024**3, encryption_gate=blocked, own_producer=True,
                            audit=lambda a, d: audit.append((a, d)))
    fake = FakePopen()
    with pytest.raises(cp.PipelineError, match="disk_encryption_not_verified"):
        pl.start(c, ADAPTER, popen=fake, args_builder=lambda *a: ["dumpcap"])
    assert fake.calls == [] and not (tmp_path / "profile" / "pcap-spool" / c["sessionId"]).exists()
    assert audit == [("capture.spool_encryption_blocked", {"reasons": ["protection_not_on"], "volume": "C:"})]


def test_default_pipeline_gate_reads_the_profile_attestation(tmp_path, monkeypatch):
    monkeypatch.setattr(de, "probe_readonly",
                        lambda v: {"state": "BLOCKED", "reasons": ["access_denied_needs_elevated_check"]})
    pl = cp.CapturePipeline(tmp_path / "profile" / "pcap-spool", tmp_path / "runs", tmp_path / "l.jsonl")
    g = pl.encryption_gate(pl.root)
    assert g["state"] == "BLOCKED" and "no_attestation" in g["reasons"]
