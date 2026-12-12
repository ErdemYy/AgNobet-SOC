"""Phase 4F: fail-closed Windows package content policy (package_policy.audit) and its build.py wiring.

No archive, EXE or packet capture is produced: every test builds a tiny staging tree in tmp_path. PCAP detection is
exercised with four magic bytes only (no packet data).
"""

from __future__ import annotations

import hashlib
import os
import subprocess
import sys
from pathlib import Path

import pytest

import package_policy as pp

PCAP_MAGIC = b"\xd4\xc3\xb2\xa1"
MARKER = b"c:\\builder\\home\\alice"   # a fake build-user profile path, passed explicitly


def write(root: Path, rel: str, data: bytes | str = b"ok\n") -> Path:
    path = root / rel
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data.encode() if isinstance(data, str) else data)
    return path


def clean_stage(root: Path) -> Path:
    write(root, "Agnobet-Professional-SOC.cmd", "@echo off\r\n")
    write(root, "app/launch.py", "print('ok')\n")
    write(root, "app/demo/recorded-results.json", '{"note": "recorded"}\n')
    write(root, "app/python/python312.zip", b"PK\x03\x04")
    write(root, "app/python/python.exe", b"MZ\x00\x00binary")
    write(root, "app/node/node.exe", b"MZ\x00\x00binary")
    write(root, "app/node/LICENSE.txt", "MIT License\nCopyright Node.js contributors\n")
    write(root, "app/web/node_modules/next/license.md", "MIT\n")
    write(root, "app/ids_runs/596049a42fd34173b3c3377437254190/manifest.json", "{}\n")
    return root


def audit(root, **kw):
    kw.setdefault("user_markers", [MARKER])
    return pp.audit(root, **kw)


def codes(exc) -> set[tuple[str, str]]:
    return {(v["code"], v["path"]) for v in exc.value.violations}


# ------------------------------------------------------------------ clean package

def test_clean_stage_passes_with_embedded_runtimes_and_licences(tmp_path):
    report = audit(clean_stage(tmp_path))
    assert report["policy"] == pp.POLICY_VERSION and report["files"] == 9 and report["pcaps"] == []


# ------------------------------------------------------------------ denied files and directories

@pytest.mark.parametrize("rel", [
    "app/soc-state.json", "app/audit-log.json", "app/live-alerts.json", "app/capture-consents.json",
    "app/pcap-spool-consents.json", "app/pcap-spool-ledger.jsonl", "app/live-ids-replay.key",
    "app/disk-encryption-attestation.json", "app/lab-isolation-attestation.json",
    "app/lab-source-tests-attestation.json", "app/soc-state.corrupt-20261212.json", "app/model-evidence.json",
    "app/.env", "app/.env.local", "app/cert.pem", "app/backup.zip", "app/disk.vhdx", "app/image.tar",
    "attempt1-results.json", "app/web/node_modules/pkg/server.key",
])
def test_profile_lab_and_secret_files_are_refused(tmp_path, rel):
    write(clean_stage(tmp_path), rel, "{}\n")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert {v["path"] for v in exc.value.violations} == {rel}


@pytest.mark.parametrize("rel", [
    "app/pcap-spool/sealed/x.txt", "app/lab_live_runs/r/manifest.json", "app/.staging-0a1b/zeek/conn.log",
    "app/Phase4C-LiveAcceptance-20261212T093350Z/x.txt", "app/__pycache__/x.pyc", ".git/HEAD",
    ".claude/launch.json", "app/sensors/suricata/rules/candidates/x.rules", "docs/evidence/a.json",
    "app/engine_runs/r/manifest.json", "app/validation/report.json", "app/ids_runs/48dd970222bb4639aca092803d485464/manifest.json",
])
def test_profile_evidence_and_developer_directories_are_refused(tmp_path, rel):
    write(clean_stage(tmp_path), rel, "{}\n")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert exc.value.violations[0]["code"] in {"denied_directory", "unlisted_ids_run"}
    assert rel.startswith(exc.value.violations[0]["path"])


# ------------------------------------------------------------------ packet captures

def test_pcap_by_extension_or_magic_must_be_pinned_at_its_path(tmp_path, monkeypatch):
    clean_stage(tmp_path)
    write(tmp_path, "app/capture.pcap", b"not even a capture")
    write(tmp_path, "app/renamed.bin", PCAP_MAGIC)                       # magic bytes, harmless name
    write(tmp_path, "app/x.pcapng", b"\x0a\x0d\x0d\x0a")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("pcap_not_allowlisted", "app/capture.pcap"), ("pcap_not_allowlisted", "app/renamed.bin"),
                          ("pcap_not_allowlisted", "app/x.pcapng")}


def test_allowlisted_recording_passes_only_with_its_pin(tmp_path, monkeypatch):
    clean_stage(tmp_path)
    stub = write(tmp_path, "app/fixtures/agnobet-lab-fixture.pcap", PCAP_MAGIC)
    monkeypatch.setitem(pp.ALLOWED_PCAPS, "app/fixtures/agnobet-lab-fixture.pcap",
                        hashlib.sha256(PCAP_MAGIC).hexdigest())
    assert audit(tmp_path)["pcaps"] == ["app/fixtures/agnobet-lab-fixture.pcap"]
    stub.write_bytes(PCAP_MAGIC + b"\x00")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("pcap_pin_mismatch", "app/fixtures/agnobet-lab-fixture.pcap")}


def test_real_pins_match_the_recording_catalogue():
    import demo_studio as ds

    by_file = {r["file"]: r["sha256"] for r in ds.RECORDINGS}
    assert pp.ALLOWED_PCAPS["app/fixtures/agnobet-lab-fixture.pcap"] == by_file["agnobet-lab-fixture.pcap"]
    assert pp.ALLOWED_PCAPS["app/fixtures/agnobet-detection-scenarios.pcap"] == \
        by_file["agnobet-detection-scenarios.pcap"]
    # Exact paths only: only the two packaged project recordings may ship (Phase 4J-R).
    assert len(pp.ALLOWED_PCAPS) == 2 and not any("*" in k or "?" in k for k in pp.ALLOWED_PCAPS)
    packaged = {f"app/{p}" for r in ds.RECORDINGS if r["distribution"] == "packaged"
                for p in r["paths"] if not p.startswith("@repo")}
    assert set(pp.ALLOWED_PCAPS) <= packaged
    # Every catalogue recording that is not distributed is withheld by its exact hash and size.
    withheld = {r["sha256"]: (r["id"], r["size"]) for r in ds.RECORDINGS if r["distribution"] == "not_distributed"}
    assert withheld == pp.WITHHELD_PCAPS and len(withheld) == 3
    assert not set(withheld) & set(pp.ALLOWED_PCAPS.values())


# ------------------------------------------------------------------ paths, links, collisions

@pytest.mark.skipif(sys.platform != "win32", reason="NTFS junction")
def test_junction_escape_is_refused(tmp_path):
    clean_stage(tmp_path / "stage")
    outside = tmp_path / "outside"
    write(outside, "soc-state.json", "{}\n")
    link = tmp_path / "stage" / "app" / "linked"
    subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(outside)], check=True, capture_output=True)
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path / "stage")
    assert codes(exc) == {("reparse_point", "app/linked")}


def test_symlinked_file_is_refused(tmp_path):
    clean_stage(tmp_path)
    try:
        os.symlink(tmp_path / "app" / "launch.py", tmp_path / "app" / "alias.py")
    except OSError:
        pytest.skip("symlink creation needs Developer Mode or elevation")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("reparse_point", "app/alias.py")}


@pytest.mark.parametrize("name", ["CON.txt", "a:b.txt", "trailing.", "x?.py"])
def test_unsafe_bundle_paths_are_rejected(name):
    with pytest.raises(ValueError):
        pp.safe_name(f"app/{name}")
    with pytest.raises(ValueError):
        pp.safe_name("../escape.py")
    assert pp.safe_name("app/launch.py").as_posix() == "app/launch.py"


def test_build_uses_the_policy_path_check():
    import build

    assert build.path_name is pp.safe_name and build.ENGINE_CONFIG_FILES == pp.ENGINE_CONFIG_FILES


# ------------------------------------------------------------------ privacy and secrets

def test_build_user_paths_are_refused_even_in_third_party_files(tmp_path):
    clean_stage(tmp_path)
    write(tmp_path, "app/web/node_modules/next/dist/required.json", b'{"root": "C:\\\\Builder\\\\Home\\\\Alice\\\\repo"}')
    write(tmp_path, "app/web/server.js", b"const dir = 'c:/builder/home/alice/repo';")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path, user_markers=[b"c:\\builder\\home\\alice", b"c:/builder/home/alice",
                                      b"c:\\\\builder\\\\home\\\\alice"])
    assert codes(exc) == {("build_user_path", "app/web/node_modules/next/dist/required.json"),
                          ("build_user_path", "app/web/server.js")}


def test_own_files_refuse_any_user_profile_path_and_personal_email(tmp_path):
    clean_stage(tmp_path)
    write(tmp_path, "app/demo/notes.json", '{"p": "C:\\\\Users\\\\someone\\\\Documents"}\n')
    write(tmp_path, "GUIDE.md", "Contact: analyst.person@mail-provider.net\n")
    write(tmp_path, "app/ok.md", "Placeholder C:\\Users\\<user>\\AppData and %USERPROFILE%; ops@example.com\n")
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("user_profile_path", "app/demo/notes.json"), ("personal_email", "GUIDE.md")}


@pytest.mark.parametrize("secret,code", [
    ("-----BEGIN RSA " + "PRIVATE KEY-----\nMIIB\n", "secret_private_key"),
    ("aws = AKIA" + "ABCDEFGHIJKLMNOP\n", "secret_aws_access_key"),
    ("t = ghp_" + "a" * 36 + "\n", "secret_github_token"),
    ("x = sk-ant-" + "b" * 24 + "\n", "secret_anthropic_key"),
    ("key 123456-123456-123456-123456-" + "123456-123456-123456-123456\n", "secret_bitlocker_recovery_key"),
])
def test_high_confidence_secrets_are_refused_anywhere(tmp_path, secret, code):
    clean_stage(tmp_path)
    write(tmp_path, "app/web/node_modules/pkg/index.js", secret)
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {(code, "app/web/node_modules/pkg/index.js")}


def test_binary_files_are_not_scanned_for_text_patterns(tmp_path):
    clean_stage(tmp_path)
    write(tmp_path, "app/python/packages/lib/_core.pyd", b"MZ\x00\x00 C:\\Users\\ci\\build -----BEGIN " + b"PRIVATE KEY")
    assert audit(tmp_path)["files"] == 10


# ------------------------------------------------------------------ engine configuration

def sensors_stage(root: Path, rules: bytes = b"alert ip any any -> any any (sid:9000001;)\n") -> dict:
    pins = {}
    for rel in pp.ENGINE_CONFIG_FILES:
        data = rules if rel.endswith(".rules") else b"# config\n"
        write(root, f"app/sensors/{rel}", data)
        pins[rel] = hashlib.sha256(data).hexdigest()
    return pins


def test_engine_config_must_be_allowlisted_lf_and_pinned(tmp_path):
    clean_stage(tmp_path)
    pins = sensors_stage(tmp_path)
    assert audit(tmp_path, sensors_pins=pins)["files"] == 9 + len(pp.ENGINE_CONFIG_FILES)
    write(tmp_path, "app/sensors/suricata/rules/extra.rules", "alert\n")
    rules = tmp_path / "app/sensors/suricata/rules/agnobet-fixture.rules"
    rules.write_bytes(rules.read_bytes().replace(b"\n", b"\r\n"))
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path, sensors_pins=pins)
    assert codes(exc) == {("engine_config_unlisted", "app/sensors/suricata/rules/extra.rules"),
                          ("engine_config_crlf", "app/sensors/suricata/rules/agnobet-fixture.rules"),
                          ("engine_config_pin_mismatch", "app/sensors/suricata/rules/agnobet-fixture.rules")}


def test_build_refuses_a_non_canonical_repo_rules_file_before_copying(tmp_path):
    root = tmp_path / "sensors"
    pins = {}
    for rel in pp.ENGINE_CONFIG_FILES:
        write(root, rel, b"# x\n")
        pins[rel] = hashlib.sha256(b"# x\n").hexdigest()
    assert pp.check_engine_config(root, pins=pins) == []
    write(root, "suricata/rules/agnobet-fixture.rules", b"\xef\xbb\xbf# x\n")
    write(root, "zeek/agnobet.zeek", b"# x\r")
    assert {(v["code"], v["path"]) for v in pp.check_engine_config(root, pins=pins)} == {
        ("engine_config_bom", "suricata/rules/agnobet-fixture.rules"),
        ("engine_config_pin_mismatch", "suricata/rules/agnobet-fixture.rules"),
        ("engine_config_cr", "zeek/agnobet.zeek"), ("engine_config_pin_mismatch", "zeek/agnobet.zeek")}


def test_repository_engine_config_passes_the_real_pins():
    import soc_engine

    assert pp.check_engine_config(soc_engine.REPO_ROOT / "sensors") == []


def test_archive_audits_before_any_manifest_or_archive_exists(tmp_path, monkeypatch):
    import build

    stage = clean_stage(tmp_path / "stage")
    write(stage, "app/soc-state.json", "{}\n")
    out = tmp_path / "out.zip"
    with pytest.raises(pp.PackagePolicyError):
        build.archive(stage, out, tmp_path / "extracted")
    assert not out.exists() and not (tmp_path / "extracted").exists()


def test_detection_scenarios_pin_is_exact_and_narrow(tmp_path):
    """Phase 4I-R (B3): only the pinned bytes at the exact path ship; a look-alike or a sibling PCAP is refused."""
    clean_stage(tmp_path)
    write(tmp_path, "app/fixtures/agnobet-detection-scenarios.pcap", PCAP_MAGIC + b"tampered")
    write(tmp_path, "app/fixtures/agnobet-detection-scenarios-2.pcap", PCAP_MAGIC)
    write(tmp_path, "app/showcase/agnobet-detection-scenarios.pcap", PCAP_MAGIC)
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("pcap_pin_mismatch", "app/fixtures/agnobet-detection-scenarios.pcap"),
                          ("pcap_not_allowlisted", "app/fixtures/agnobet-detection-scenarios-2.pcap"),
                          ("pcap_not_allowlisted", "app/showcase/agnobet-detection-scenarios.pcap")}


# ------------------------------------------------------------------ CIC-IDS2017 excerpts are never shipped (Phase 4J-R)

CIC_LOOKALIKE = PCAP_MAGIC + b"cic-excerpt-stand-in"


@pytest.fixture
def withheld_stand_in(monkeypatch):
    """Withhold a small stand-in exactly like the real CIC pins (same mechanism: size + SHA-256)."""
    digest = hashlib.sha256(CIC_LOOKALIKE).hexdigest()
    monkeypatch.setattr(pp, "WITHHELD_PCAPS", {**pp.WITHHELD_PCAPS, digest: ("stand-in", len(CIC_LOOKALIKE))})
    monkeypatch.setattr(pp, "WITHHELD_SIZES", pp.WITHHELD_SIZES | {len(CIC_LOOKALIKE)})
    return digest


@pytest.mark.parametrize("rel", ["app/showcase/portscan.pcap", "app/showcase/dos.pcap", "app/fixtures/x.pcap",
                                 "app/web/public/renamed.bin", "app/docs/excerpt.txt"])
def test_withheld_excerpt_is_refused_under_any_path_or_extension(tmp_path, withheld_stand_in, rel):
    clean_stage(tmp_path)
    write(tmp_path, rel, CIC_LOOKALIKE)
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("pcap_redistribution_withheld", rel)}


def test_former_showcase_allowlist_entries_are_gone(tmp_path):
    for name in ("portscan", "dos", "ddos"):
        assert f"app/showcase/{name}.pcap" not in pp.ALLOWED_PCAPS
    clean_stage(tmp_path)
    write(tmp_path, "app/showcase/portscan.pcap", PCAP_MAGIC)           # any capture there is now unlisted
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == {("pcap_not_allowlisted", "app/showcase/portscan.pcap")}


REAL_SHOWCASE = Path(__file__).resolve().parent / "showcase"


@pytest.mark.skipif(not (REAL_SHOWCASE / "portscan.pcap").is_file(), reason="no local CIC-IDS2017 excerpt to test with")
def test_real_cic_excerpts_are_refused_even_renamed(tmp_path):
    clean_stage(tmp_path)
    expected = set()
    for name in ("portscan", "dos", "ddos"):
        source = REAL_SHOWCASE / f"{name}.pcap"
        if source.is_file():
            write(tmp_path, f"app/showcase/{name}.pcap", source.read_bytes())
            write(tmp_path, f"app/assets/{name}.dat", source.read_bytes())
            expected |= {("pcap_redistribution_withheld", f"app/showcase/{name}.pcap"),
                         ("pcap_redistribution_withheld", f"app/assets/{name}.dat")}
    with pytest.raises(pp.PackagePolicyError) as exc:
        audit(tmp_path)
    assert codes(exc) == expected


def test_archive_refuses_withheld_bytes_even_if_the_audit_were_bypassed(tmp_path, monkeypatch, withheld_stand_in):
    """Second, independent gate on the exact bytes that would enter the archive."""
    import build

    stage = clean_stage(tmp_path / "stage")
    write(stage, "app/showcase/portscan.pcap", CIC_LOOKALIKE)
    monkeypatch.setattr(build.package_policy, "audit", lambda source: {"bypassed": True})
    out = tmp_path / "out.zip"
    with pytest.raises(ValueError, match="Withheld CIC-IDS2017 excerpt"):
        build.archive(stage, out, tmp_path / "extracted")
    assert not out.exists() and not (tmp_path / "extracted").exists()
