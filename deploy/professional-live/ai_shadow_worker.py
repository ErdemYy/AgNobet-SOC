"""AI-03. Shadow analysis in its own process: masked header fields in, opinions about 10 s windows
out.

Standard input carries length-prefixed messages (M the bytes of a research model, S start, P
packets, G gap, F finish), standard output one JSON line for each answer. The process has no
address, no payload, no file of the profile
and no network use, and nothing it prints can reach an alert: the server keeps the answers in a
store of their own."""

import json
import struct
import sys
import time
from ipaddress import ip_address
from pathlib import Path

ROOT = Path(__file__).resolve().parent
if (
    __name__ == "__main__"
):  # the package keeps the research extractor beside the server; a checkout has it at the top
    sys.path.insert(
        0, str(ROOT if (ROOT / "research" / "ai" / "fast.py").is_file() else ROOT.parents[1])
    )

import ai_shadow_models as models  # noqa: E402

HEAD = struct.Struct("<cI")
ITEM = struct.Struct(
    "<dIHHBBB16s16s"
)  # stamp, IP bytes, ports, protocol, TCP flags, marks, masked addresses
PORTS, SIZE, FLAGS, WHOLE, V6, NO_HEADER, UNREADABLE, OUTSIDE = (1 << i for i in range(8))
MAX_MESSAGE = 1024 * 1024
# Flows followed plus entries of the open windows. Each pair costs about 2 KiB, so this stays near
# 220 MiB, well below the 384 MiB at which Windows would end the process for the whole session.
MAX_OPEN = 200_000
# An evaluator that fails, or takes longer than this for one window, this many times in a row is not
# asked again in this session. The other evaluators, and the session, go on.
SLOW_MS, STRIKES = 500.0, 6
NAMES = {1: "ICMP", 6: "TCP", 17: "UDP", 58: "ICMPv6"}
UNREADABLE_IP = (
    b"\0" * 12 + b"\x08\x00"
)  # what the extractor counts as an IP packet it could not read


class Address:
    __slots__ = ("packed",)

    def __init__(self, packed):
        self.packed = packed


class Header:
    """The decoded fields the extractor asks for; the same names as the sensor's own
    PacketHeaders."""

    __slots__ = (
        "dport",
        "dst",
        "ip_bytes",
        "protocol",
        "sport",
        "src",
        "tcp_flags",
        "transport_complete",
    )


NOWHERE = Address(b"")


def records(body):
    """Queue items as records for the extractor. The header travels in the place of the wire length:
    the extractor hands that value only to its decoder when a frame is shorter than a header, and
    these frames are empty."""
    for stamp, size, sport, dport, code, flags, marks, src, dst in ITEM.iter_unpack(body):
        if marks & NO_HEADER:
            yield stamp, None, UNREADABLE_IP if marks & UNREADABLE else b""
            continue
        h = Header()
        if marks & OUTSIDE:
            h.src = h.dst = NOWHERE
        else:
            cut = 16 if marks & V6 else 4
            h.src, h.dst = Address(src[:cut]), Address(dst[:cut])
        h.sport, h.dport = (sport, dport) if marks & PORTS else (None, None)
        h.protocol = NAMES.get(code) or f"IP-{code}"
        h.ip_bytes = size if marks & SIZE else None
        h.tcp_flags = flags if marks & FLAGS else None
        h.transport_complete = bool(marks & WHOLE)
        yield stamp, h, b""


class Analysis:
    def __init__(self, scope, evaluators):
        from research.ai.fast import FastWindows

        self.make = lambda: FastWindows(
            [ip_address(bytes.fromhex(a)) for a in scope], lambda _, header: header
        )
        self.evaluators, self.windows, self.segment = evaluators, self.make(), 0
        self.strikes, self.suspended = [0] * len(evaluators), {}
        self.ends = {}  # evaluator -> last moment of its permission, on two clocks
        self.wide = 0  # windows given up since the last answer because they held too much

    def judge(self, pair):
        _, vector = pair
        started = time.perf_counter()
        results = []
        for i, e in enumerate(self.evaluators):
            result = self.ask(i, e, vector)
            results.append(
                {"id": e.id, "version": e.version, "kind": e.kind, "scoreType": e.score_type}
                | {"task": e.task}
                | result
            )
        quality = vector.quality
        return {
            "start": vector.start,
            "host": vector.host,
            "segment": self.segment,
            "schema": vector.schema,
            "flags": quality["flags"],
            "coveredSeconds": quality["coveredSeconds"],
            "packets": quality["packets"],
            "missing": vector.missing,
            "results": results,
            "evaluationMs": round((time.perf_counter() - started) * 1000, 4),
        }

    def ask(self, i, e, vector):
        if i in self.ends and (
            time.monotonic() >= self.ends[i][0] or time.time() >= self.ends[i][1]
        ):  # the server ends the whole session as well; neither waits for the other
            self.suspended[i] = "permission_ended"
        if i in self.suspended:
            return models.opinion("abstained", reason=self.suspended[i])
        begun = time.perf_counter()
        try:
            result = e.evaluate(vector)
        except (ArithmeticError, LookupError, TypeError, ValueError) as exc:
            known = isinstance(exc, models.ShadowModelError)
            result = models.opinion("error", reason=str(exc) if known else "evaluation_failed")
        slow = (time.perf_counter() - begun) * 1000 > SLOW_MS
        failed = result["state"] == "error"
        self.strikes[i] = self.strikes[i] + 1 if failed or slow else 0
        if self.strikes[i] >= STRIKES:
            self.suspended[i] = "suspended_after_errors" if failed else "suspended_too_slow"
        return result

    def packets(self, body):
        for pair in self.windows.run(records(body)):
            yield self.judge(pair)
        w = self.windows
        if (
            w.slots + sum(len(h.parts) for o in w.open.values() for h in o.hosts.values())
            > MAX_OPEN
        ):
            self.wide += 1
            yield from self.gap(1)

    def gap(self, lost):
        """Something was not seen: what is open cannot be trusted, and history starts again."""
        self.windows.report_loss(max(1, lost))
        yield from self.finish()
        self.windows, self.segment = self.make(), self.segment + 1
        for e in self.evaluators:
            getattr(e, "restart", lambda: None)()  # nor may a score lean on what came before

    def finish(self):
        for pair in self.windows.finish_pairs():
            yield self.judge(pair)


def read(stream, size):
    data = stream.read(size)
    if len(data) != size:
        raise EOFError
    return data


def serve(stdin, stdout, pins=None, folder=ROOT / "shadow-models", evaluators=None):
    """``pins`` and ``evaluators`` exist for tests, which call this function; the program below
    passes neither."""

    def say(**line):
        stdout.write(json.dumps(line, allow_nan=False, separators=(",", ":")).encode() + b"\n")
        stdout.flush()

    analysis, given = None, bytearray()
    try:
        while True:
            kind, size = HEAD.unpack(read(stdin, HEAD.size))
            if size > MAX_MESSAGE:
                raise ValueError("message_too_large")
            body = read(stdin, size)
            if kind == b"M" and analysis is None:  # a part of the research model, before the start
                given += body
                if len(given) > models.MAX_MODEL_BYTES:
                    raise ValueError("model_too_large")
                say(ack="M")
                continue
            if kind == b"S":
                from research.ai.features2 import FEATURES, SCHEMA, SCHEMA_SHA256

                asked = json.loads(body)
                research = asked.get("research")
                usable, rows = models.evaluators(
                    folder,
                    schema_sha256=SCHEMA_SHA256,
                    features=FEATURES,
                    pins=pins,
                    research=None if research is None else (research["pin"], bytes(given)),
                )
                given.clear()
                if evaluators is not None:
                    usable, rows = evaluators, [models.describe(e) for e in evaluators]
                analysis = Analysis(asked["scope"], usable)
                if research is not None and rows[-1]["state"] == "ready":
                    left = float(research["seconds"])
                    analysis.ends[len(usable) - 1] = time.monotonic() + left, time.time() + left
                say(
                    ready={
                        "schema": SCHEMA,
                        "schemaSha256": SCHEMA_SHA256,
                        "features": len(FEATURES),
                        "evaluators": rows,
                    }
                )
                continue
            started, count = time.perf_counter(), 0
            if kind == b"P":
                found = analysis.packets(body)
            elif kind == b"G":
                found = analysis.gap(int.from_bytes(body, "little"))
            elif kind == b"F":
                found = analysis.finish()
            else:
                raise KeyError(kind)
            for row in found:
                say(window=row)
                count += 1
            wide, analysis.wide = analysis.wide, 0
            say(
                ack=kind.decode(),
                windows=count,
                ms=round((time.perf_counter() - started) * 1000, 3),
                **({"wide": wide} if wide else {}),
            )
            if kind == b"F":
                return 0
    except EOFError:
        return 0  # the server closed the pipe: nothing to say to anyone
    except (
        Exception
    ) as exc:  # any fault ends only this process; the code goes out, never a message or a path
        say(error=type(exc).__name__)
        return 1


if __name__ == "__main__":
    raise SystemExit(serve(sys.stdin.buffer, sys.stdout.buffer))
