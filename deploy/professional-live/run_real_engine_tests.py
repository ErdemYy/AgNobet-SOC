"""Controlled runner for the ``real_engine`` tests (the only way a test may start an installed engine).

    python run_real_engine_tests.py --engines suricata,zeek --approve "I approve real engine fixture tests"

What it does, in order:

1. Refuses unless the approval phrase is typed exactly and the engines are ``suricata`` and/or ``zeek``.
2. Writes a scoped consent (lab fixture only, no network, no capture, no Docker, at most 30 minutes) to a
   fresh private temp directory; only the token's SHA-256 is stored, the token goes to pytest by env.
3. Checks the isolation gates *before* pytest starts (Docker Desktop not running, memory: 5.5 GiB for Zeek,
   2 GiB host reserve for Suricata). pytest's root conftest checks them again at collection.
4. Runs ``pytest -m real_engine`` on the engine test files only.
5. Removes the consent; when Zeek was allowed, terminates only ``agnobet-zeek-9.0.2`` (never unregisters).

It never captures packets, never starts Docker and never changes BitLocker, gates or thresholds.
"""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

import real_engine_consent as rec

HERE = Path(__file__).resolve().parent
TEST_FILES = ("test_native_suricata.py", "test_wsl_zeek.py", "test_ids_engines.py", "test_suricata_scan_candidate.py")


def main(argv=None, *, run=subprocess.run, authorization=rec.authorization, terminate_zeek=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--engines", required=True, help="suricata,zeek or one of them")
    parser.add_argument("--approve", required=True, help=f'type exactly: "{rec.APPROVAL_PHRASE}"')
    parser.add_argument("--ttl-minutes", type=int, default=30)
    args = parser.parse_args(argv)
    engines = sorted({e.strip() for e in args.engines.split(",") if e.strip()})
    tmp = Path(tempfile.mkdtemp(prefix="agnobet-real-engine-"))
    try:
        try:
            token = rec.write_consent(tmp / "consent.json", engines, args.approve, ttl_s=args.ttl_minutes * 60)
        except rec.RealEngineBlocked as exc:
            print(f"refused: {exc}", file=sys.stderr)
            return 2
        env = dict(os.environ, AGNOBET_REAL_ENGINES="1", AGNOBET_REAL_ENGINES_CONSENT=str(tmp / "consent.json"),
                   AGNOBET_REAL_ENGINES_TOKEN=token)
        auth = authorization(env)
        if not auth["engines"]:
            print(f"refused: {auth['reason']}", file=sys.stderr)
            return 2
        print(f"authorised engines: {sorted(auth['engines'])}; running real_engine tests only")
        result = run([sys.executable, "-m", "pytest", "-m", "real_engine", "-p", "no:cacheprovider", *TEST_FILES],
                     cwd=HERE, env=env)
        return int(result.returncode)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
        if "zeek" in engines and terminate_zeek is not False:
            try:
                if terminate_zeek is None:
                    import wsl_zeek

                    if wsl_zeek.installed() is not None:
                        wsl_zeek.terminate()
                else:
                    terminate_zeek()
            except OSError:
                pass


if __name__ == "__main__":
    raise SystemExit(main())
