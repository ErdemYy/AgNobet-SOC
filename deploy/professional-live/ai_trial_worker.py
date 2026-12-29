"""MASTER-13. One model trial in its own limited process.

One JSON line in ({"model": id, "recording": id}, both ids of ``ai_trial_catalog``), progress lines
and one result or error line out. The process takes no path, no command and no file name from its
input, opens only the two pinned files and writes none."""

import io
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if __name__ == "__main__":  # the package keeps the research extractor beside the server
    sys.path.insert(
        0, str(ROOT if (ROOT / "research" / "ai" / "fast.py").is_file() else ROOT.parents[1])
    )

import ai_trial  # noqa: E402
import ai_trial_catalog as catalog  # noqa: E402
import ai_trial_models as models  # noqa: E402
from capture import CaptureError, packet_records  # noqa: E402

SNAPLEN = 128  # as the capture and the training: what lies behind the headers is not looked at


def records(raw):
    source = packet_records(io.BytesIO(raw), 262_144)
    next(source)
    for stamp, wire, frame in source:
        yield stamp, wire, frame[:SNAPLEN]


def result(model, recording, progress=lambda packets: None):
    """The same answer for the command line and the application: files checked, then analysed."""
    from research.ai.features2 import SCHEMA_SHA256

    wanted, sample = catalog.MODELS[model], catalog.RECORDINGS[recording]
    table = models.read(catalog.opened("models", wanted), schema_sha256=SCHEMA_SHA256)
    if table.family != wanted["family"]:
        raise models.DeviationError("model_family_mismatch")
    rows = records(catalog.opened("recordings", sample))
    out = ai_trial.analyse(rows, sample["host"], table, progress=progress)
    return {"model": model, "recording": recording} | out


def emit(value):
    print(json.dumps(value, separators=(",", ":"), allow_nan=False), flush=True)


def main(line):
    try:
        asked = json.loads(line)
        if set(asked) != {"model", "recording"}:
            raise ValueError
        model, recording = asked["model"], asked["recording"]
        if model not in catalog.MODELS or recording not in catalog.RECORDINGS:
            raise ValueError
    except (ValueError, TypeError):
        return emit({"error": "invalid_input"})
    try:
        return emit({"result": result(model, recording, lambda n: emit({"packets": n}))})
    except catalog.Unavailable as exc:
        return emit({"error": str(exc)})
    except models.DeviationError as exc:
        return emit({"error": str(exc)})
    except CaptureError:
        return emit({"error": "recording_unreadable"})
    except MemoryError:
        return emit({"error": "out_of_memory"})


if __name__ == "__main__":
    main(sys.stdin.readline(1024))
