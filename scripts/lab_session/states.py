r"""Screenshots of a packaged candidate in offline states (UI-02A, UI-02B.1).

    python scripts/lab_session/states.py <kit> <new profile> <new output folder> [mode]

Modes: baseline, fixes, fixes-before, entry, entry-before, shadow, tablet, tablet-before, stops,
stops-before, codes, touch, touch-before, source, source-before, gallery, link, trial, replay,
research, lesson.

Starts the packaged server through ``state_server.py`` (no capture, no lab run, nothing sent) and an
unprivileged browser. Every picture carries a TEST / OFFLINE strip below the page, outside its
content. ``baseline`` photographs an earlier package for comparison and only reports layout faults.
``fixes`` checks and photographs the four 2.0.0-rc.2 fixes instead; ``fixes-before`` shows the
same moments in rc.1.
``entry`` checks and photographs the sign-in, introduction, 404 and error screens (UI-03).
``shadow`` follows constructed records through the shadow path to the browser (AI-03).
``tablet`` measures the live page while a test runs, on every supported window (B9, B16);
``tablet-before`` does the same with an earlier package and only reports.
``stops`` records every way a stop can end on one clock (B10).
``touch`` measures the real touch area of every control on every page (B17).
``source`` shows every state of the connection log on the sensor page (B18).
``gallery`` takes the README and slide pictures at twice the density.
``link`` adds a tablet-sized browser with the code and follows the application through the link.
``trial`` runs real model files on the sample recordings and compares them with the command line.
``replay`` plays two sample recordings, steers them and compares every model with the command line.
``research`` opens the time-limited research permission on invented evidence and follows it to each
of its ends (MASTER-14C).
``lesson`` opens the lesson demonstration as delivered, then with a permission of the test server
(MASTER-15).
``codes`` looks for server codes in visible text and accessible names on every page (B15).
"""

import json
import shutil
import subprocess
import sys
from pathlib import Path

from session import HERE, ROOT, lp, start_product

PLAIN = ("codes", "entry", "fixes", "gallery", "lesson", "link", "replay", "research", "shadow",
         "source", "tablet", "touch", "trial")  # fmt: skip
SCRIPTS = {m: f"{m}.cjs" for m in PLAIN}
SCRIPTS["stops"] = "stop.cjs"
SCRIPTS["dry"] = "loopback.cjs"
EARLIER = ("fixes", "entry", "tablet", "stops", "touch", "source")
MODES = ("baseline", "lesson-long", *SCRIPTS, *(f"{m}-before" for m in EARLIER))


def main(kit, profile, out, mode="check"):
    if profile.exists() or out.exists():
        raise SystemExit("profile and output must be new")
    out.mkdir(parents=True)
    product, passwords = start_product(kit.resolve(), profile.absolute(), HERE / "state_server.py")
    browser = None
    try:
        browser = lp.Popen(
            [shutil.which("node"), str(HERE / SCRIPTS.get(mode.split("-")[0], "states.cjs")),
             str(out.resolve()), mode],
            cwd=ROOT, stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
            text=True, encoding="utf-8", creationflags=subprocess.CREATE_NO_WINDOW,
        )  # fmt: skip
        browser.stdin.write(json.dumps(passwords) + "\n")
        browser.stdin.flush()
        for line in browser.stdout:
            if line.startswith("SERVER "):
                product.stdin.write(line[7:].encode())
                product.stdin.flush()
            else:
                print(line.rstrip(), flush=True)
        code = browser.wait(30)
        return code or product.wait(40)
    finally:
        for child in (browser, product):  # only processes started here
            if child is not None and child.poll() is None:
                child.kill()


if __name__ == "__main__":
    if len(sys.argv) not in (4, 5) or sys.argv[4:] not in ([], *([m] for m in MODES)):
        raise SystemExit(__doc__)
    sys.exit(main(*map(Path, sys.argv[1:4]), *sys.argv[4:]))
