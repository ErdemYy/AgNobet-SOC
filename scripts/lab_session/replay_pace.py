"""MASTER-14D. The real pace of a playback: seconds of the recording told per second on the wall.

    python scripts/lab_session/replay_pace.py

Starts the playback process once for each speed, all four together, for half a minute on a pinned
sample recording. The first two seconds are left out. Nothing is sent and nothing is written."""

import json
import subprocess
import sys
import threading
import time
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

PRODUCT = Path(__file__).resolve().parents[2] / "deploy" / "professional-live"
SECONDS = 30


def pace(speed: int) -> float:
    process = subprocess.Popen(
        [sys.executable, "-W", "ignore", "ai_replay_worker.py"],
        cwd=PRODUCT,
        stdin=subprocess.PIPE,
        stdout=subprocess.PIPE,
    )
    given, answers = process.stdin, process.stdout
    if given is None or answers is None:
        raise SystemExit("no pipes")
    asked = {"recording": "mixed-hide-and-seek", "speed": speed}
    given.write((json.dumps(asked) + "\n").encode())
    given.flush()
    seen: list[tuple[float, float]] = []

    def read() -> None:
        for line in answers:
            clock = json.loads(line).get("clock")
            if clock:
                seen.append((time.perf_counter(), clock["at"]))

    threading.Thread(target=read, daemon=True).start()
    time.sleep(SECONDS)
    given.write(b'{"do": "stop"}\n')
    given.flush()
    process.wait(10)
    told = [s for s in seen if s[0] > seen[0][0] + 2]
    return round((told[-1][1] - told[0][1]) / (told[-1][0] - told[0][0]), 3)


if __name__ == "__main__":
    with ThreadPoolExecutor(4) as pool:
        speeds = (1, 2, 5, 10)
        print(json.dumps(dict(zip(speeds, pool.map(pace, speeds), strict=True))))
