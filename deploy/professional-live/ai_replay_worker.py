"""MASTER-14D. One playback in its own limited process.

The first line in is ({"recording": id, "speed": n}); every later one is a command (play, pause,
speed, to, stop). Lines out are the messages of ``ai_replay``. The process takes no path and no file
name, opens only the pinned files of ``ai_trial_catalog``, writes none and uses no network. When its
input ends, it ends."""

import json
import math
import queue
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":  # the package keeps the research extractor beside the server
    sys.path.insert(
        0, str(ROOT if (ROOT / "research" / "ai" / "fast.py").is_file() else ROOT.parents[1])
    )

import ai_replay  # noqa: E402
import ai_trial  # noqa: E402
import ai_trial_catalog as catalog  # noqa: E402
import ai_trial_models as models  # noqa: E402
from ai_trial_worker import emit, records  # noqa: E402
from capture import CaptureError  # noqa: E402

MAX_LINE = 1024


def tables():
    """Every pinned model that can be read, and the reason for every one that cannot."""
    from research.ai.features2 import SCHEMA_SHA256

    ready, refused = {}, {}
    for name, wanted in catalog.MODELS.items():
        try:
            table = models.read(catalog.opened("models", wanted), schema_sha256=SCHEMA_SHA256)
            if table.family != wanted["family"]:
                raise models.DeviationError("model_family_mismatch")
            ready[name] = table
        except (catalog.Unavailable, models.DeviationError) as exc:
            refused[name] = str(exc)
    return ready, refused


def command(line):
    """A checked command, or None for anything else."""
    try:
        asked = json.loads(line)
        what, value = asked["do"], asked.get("value")
        if (
            what in ("play", "pause", "stop")
            or (what == "speed" and value in ai_replay.SPEEDS)
            or (what == "to" and type(value) in (int, float) and math.isfinite(value))
        ):
            return {"do": what, "value": value, "n": int(asked.get("n", 0))}
    except (ValueError, TypeError, KeyError, AttributeError):
        pass
    return None


def commands(stream):
    """The input as a queue. The end of the input is a stop: without its server nothing runs on."""
    waiting = queue.Queue()

    def read():
        while line := stream.readline(MAX_LINE):
            if (asked := command(line)) is not None:
                waiting.put(asked)
        waiting.put({"do": "stop"})

    threading.Thread(target=read, name="commands", daemon=True).start()

    def ask(seconds):
        try:
            return waiting.get(timeout=seconds) if seconds > 0 else waiting.get_nowait()
        except queue.Empty:
            return None

    return ask


def play(recording, ask, tell, *, speed=1, **clock):
    """Files checked, then played. ``clock`` may carry another ``now`` (tests)."""
    sample = catalog.RECORDINGS[recording]
    raw = catalog.opened("recordings", sample)
    ready, refused = tables()
    playback = ai_replay.Playback(sample["host"], ready, tell, refused=refused)
    pace = ai_replay.Pace(ask, speed=speed, tell=playback.listen, **clock)
    pace.beat(always=True)
    playback.run(records(raw), pace)
    return playback


def main(stream):
    try:
        asked = json.loads(stream.readline(MAX_LINE))
        recording, speed = asked["recording"], asked["speed"]
        if (
            set(asked) != {"recording", "speed"}
            or recording not in catalog.RECORDINGS
            or speed not in ai_replay.SPEEDS
        ):
            raise ValueError
    except (ValueError, TypeError, KeyError):
        return emit({"error": "invalid_input"})
    try:
        play(recording, commands(stream), emit, speed=speed)
    except ai_trial.Stopped:
        return emit({"stopped": True})
    except (catalog.Unavailable, models.DeviationError) as exc:
        return emit({"error": str(exc)})
    except CaptureError:
        return emit({"error": "recording_unreadable"})
    except MemoryError:
        return emit({"error": "out_of_memory"})


if __name__ == "__main__":
    # Unbuffered: a thread that waits in a buffered reader would hold its lock when Python ends.
    main(open(0, "rb", buffering=0, closefd=False))  # noqa: SIM115
