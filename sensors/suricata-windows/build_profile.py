"""Derive the AgNobet Windows offline Suricata profile from the installed, verified Suricata 8.0.8 default config.

Usage (no admin rights, reads Program Files, writes only this directory):
    python -I build_profile.py ["C:\\Program Files\\Suricata"]

The profile is the stock ``suricata.yaml`` with a short list of exact, asserted text edits, so every default the
upstream config defines (all address-groups and port-groups the standard rule sets reference, decoders,
app-layer parsers, flow/stream limits) is kept as shipped. This file is separate from the Docker profile in
``sensors/suricata/``, which stays pinned to the 19 259-packet acceptance reference and is not touched.
"""

import hashlib
import shutil
import sys
from pathlib import Path

PROFILE_VERSION = "agnobet-suricata-windows-offline-v1"
HERE = Path(__file__).resolve().parent
# Suricata-8.0.8-1-64bit.msi (OISF Authenticode, MSI SHA-256 7c6b302e…dd084), installed 2026-12-09.
STOCK = {
    "suricata.yaml": "dc3c44edd8cea4595da54c2cf92f86047e4d4fff491ce2b9d1d996322f4307e8",
    "classification.config": "54c5b94ba7cb7e1371c1c967dd8c3b95960938eaed6cecb8788195c19622cbd6",
    "reference.config": "5b911ec14b8138eb7c5d6d28d51ab1bf154571a94a420c8860ebd72bb6410772",
}

EVE_OUTPUT = """outputs:
  # AgNobet: offline PCAP analysis writes exactly one output, EVE JSON, to the per-run directory (-l).
  # Same event types as the Docker profile (sensors/suricata/agnobet-overrides.yaml) so both engines
  # produce records for the same ingest contract.
  - eve-log:
      enabled: yes
      filetype: regular
      filename: eve.json
      community-id: true
      types:
        - alert:
            payload: no
            payload-printable: no
            packet: no
            metadata: yes
            http-body: no
            http-body-printable: no
        - flow
        - dns
        - http:
            extended: yes
        - tls:
            extended: yes
        - ssh
        - anomaly:
            enabled: yes

"""


def _sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _replace_once(text, old, new):
    if text.count(old) != 1:
        raise SystemExit(f"stock config changed: expected exactly one {old[:60]!r}")
    return text.replace(old, new)


def derive(stock_text):
    t = stock_text
    t = _replace_once(t, "%YAML 1.1\n---\n",
                      "%YAML 1.1\n---\n"
                      f"# {PROFILE_VERSION}: derived by sensors/suricata-windows/build_profile.py from\n"
                      f"# the Suricata 8.0.8 Windows MSI suricata.yaml (sha256 {STOCK['suricata.yaml']}).\n"
                      "# Offline PCAP analysis only (suricata.exe -r). Do not edit by hand: rebuild and re-pin.\n")
    # 1. Project network: the Docker profile's HOME_NET (adds IPv6 ULA). Every other address/port group stays.
    t = _replace_once(t, '    HOME_NET: "[192.168.0.0/16,10.0.0.0/8,172.16.0.0/12]"\n',
                      '    HOME_NET: "[10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7]"\n')
    # 2. No stats loggers are configured for offline runs, so the stats engine is off.
    t = _replace_once(t, "stats:\n  enabled: yes\n", "stats:\n  enabled: no\n")
    # 3. Outputs: only EVE JSON (no fast.log, pcap-log, file-store, stats.log ...).
    start = t.index("\noutputs:\n") + 1
    end = t.index("\nheartbeat:\n", start) + 1
    t = t[:start] + EVE_OUTPUT + t[end:]
    # 4. Rules come only from the explicit -S file the adapter passes; no Suricata-Update set is assumed.
    start = t.index("\nrule-files:\n") + 1
    end = t.index("\n##\n## Auxiliary configuration files.", start) + 1
    t = t[:start] + "rule-files: []\n\n" + t[end:]
    # 5. Auxiliary files are pinned copies next to this profile (resolved from the run's working directory,
    #    which the adapter sets to this directory). threshold.config is an empty, pinned file.
    t = _replace_once(t, "classification-file: C:\\\\Program Files\\\\Suricata\\\\classification.config\n"
                         "reference-config-file: C:\\\\Program Files\\\\Suricata\\\\reference.config\n"
                         "# threshold-file: C:\\\\Program Files\\\\Suricata\\\\threshold.config\n",
                      "classification-file: classification.config\n"
                      "reference-config-file: reference.config\n"
                      "threshold-file: threshold.config\n")
    return t


def main():
    install = Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\Program Files\Suricata")
    for name, expected in STOCK.items():
        if _sha(install / name) != expected:
            raise SystemExit(f"{name}: not the verified Suricata 8.0.8 MSI file")
    profile = derive((install / "suricata.yaml").read_text(encoding="utf-8"))
    (HERE / "agnobet-windows-offline.yaml").write_text(profile, encoding="utf-8", newline="\n")
    for name in ("classification.config", "reference.config"):
        shutil.copyfile(install / name, HERE / name)
    (HERE / "threshold.config").write_text(
        f"# {PROFILE_VERSION}: no thresholds or suppressions. Kept as an explicit, pinned empty file.\n",
        encoding="utf-8", newline="\n")
    for name in ("agnobet-windows-offline.yaml", "classification.config", "reference.config", "threshold.config"):
        print(_sha(HERE / name), name)


if __name__ == "__main__":
    main()
