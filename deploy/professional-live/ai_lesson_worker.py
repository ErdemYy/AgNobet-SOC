"""MASTER-15. The process of the lesson demonstration.

    ai_lesson_worker.py <seconds> [model id ...]

It is the shadow process (``ai_shadow_worker``: the same messages, windows, limits and faults) with
other evaluators: the measured values of each window, and those models that ``ai_lesson_models``
permits. The permission is asked again here, so a wrong command line opens nothing. No model at all
is an ordinary case: the measurements are then shown without scores."""

import sys
import time

import ai_lesson_models as lesson
import ai_shadow_models as models
import ai_shadow_worker as worker

MOST_SECONDS = 1800
# What the page shows of a window, all of them inputs of the models too. Numbers, no address.
SHOWN = (
    "packets_per_second", "ip_bytes_per_second", "active_flows", "remote_hosts",
    "remote_ports_contacted", "tcp_attempts_out", "inbound_byte_share", "udp_packet_share",
)  # fmt: skip


class Measured:
    """The window's own numbers beside the scores. It judges nothing."""

    id, version, kind, task = "traffic", "1", "measure", "traffic"
    score_type = "none"

    def evaluate(self, vector):
        named = vector.named()
        return models.opinion("measured", values={n: named[n] for n in SHOWN})


class Refused:
    """Keeps the place of a model that could not be opened. Its line in the answer to the start has
    this task, and the reason where a version stands."""

    kind, task, score_type = "model", "refused", "none"

    def __init__(self, name, reason):
        self.id, self.version, self.reason = name, reason, reason

    def evaluate(self, vector):
        return models.opinion("abstained", reason=self.reason)


class Named:
    """One model under the id of the reviewed list, until its time is over."""

    kind = "model"

    def __init__(self, name, model, end, clock=time.monotonic):
        self.id, self.model, self.end, self.clock = name, model, end, clock
        self.version, self.task, self.score_type = model.version, model.task, model.score_type
        self.table = model.table
        model.explain = None  # MASTER-14: an explanation of these scores is not reliable enough

    def restart(self):
        self.model.restart()

    def evaluate(self, vector):
        if self.clock() >= self.end:  # the server ends the process as well
            return models.opinion("abstained", reason="permission_ended")
        return self.model.evaluate(vector)


def evaluators(names, seconds, *, permitted=None, clock=time.monotonic):
    from research.ai.features2 import SCHEMA_SHA256

    end, out = clock() + seconds, [Measured()]
    for name in names:
        try:
            model = lesson.opened(name, schema_sha256=SCHEMA_SHA256, permitted=permitted)
        except models.ShadowModelError as exc:
            out.append(Refused(name, str(exc)))
        else:
            out.append(Named(name, model, end, clock))
    return out


def main(arguments, *, permitted=None):
    """``permitted`` exists for tests and measurements, which call this function; the program below
    never passes it."""
    seconds, names = float(arguments[0]), arguments[1:]
    if not 0 < seconds <= MOST_SECONDS or len(set(names)) != len(names):
        raise SystemExit(2)
    asked = evaluators(names, seconds, permitted=permitted)
    return worker.serve(sys.stdin.buffer, sys.stdout.buffer, evaluators=asked)


if __name__ == "__main__":
    sys.path.insert(0, str(worker.ROOT if (worker.ROOT / "research" / "ai" / "fast.py").is_file()
                           else worker.ROOT.parents[1]))  # fmt: skip
    raise SystemExit(main(sys.argv[1:]))
