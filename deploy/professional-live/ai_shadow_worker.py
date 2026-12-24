"""AI-03. Shadow analysis in its own process: masked header fields in, opinions about 10 s windows
out.

Standard input carries length-prefixed messages (S start, P packets, G gap, F finish), standard
output one JSON line for each answer. The process has no address, no payload, no file of the profile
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

    def judge(self, pair):
        _, vector = pair
        started = time.perf_counter()
        results = []
        for e in self.evaluators:
            try:
                result = e.evaluate(vector)
            except (ArithmeticError, LookupError, TypeError, ValueError) as exc:
                result = models.opinion(
                    "error",
                    reason=str(exc)
                    if isinstance(exc, models.ShadowModelError)
                    else "evaluation_failed",
                )
            results.append(
                {"id": e.id, "version": e.version, "kind": e.kind, "scoreType": e.score_type}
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

    def packets(self, body):
        for pair in self.windows.run(records(body)):
            yield self.judge(pair)

    def gap(self, lost):
        """Something was not seen: what is open cannot be trusted, and history starts again."""
        self.windows.report_loss(max(1, lost))
        yield from self.finish()
        self.windows, self.segment = self.make(), self.segment + 1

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

    analysis = None
    try:
        while True:
            kind, size = HEAD.unpack(read(stdin, HEAD.size))
            if size > MAX_MESSAGE:
                raise ValueError("message_too_large")
            body = read(stdin, size)
            if kind == b"S":
                from research.ai.features2 import FEATURES, SCHEMA, SCHEMA_SHA256

                usable, rows = models.evaluators(
                    folder, schema_sha256=SCHEMA_SHA256, features=FEATURES, pins=pins
                )
                if evaluators is not None:
                    usable, rows = evaluators, [models.describe(e) for e in evaluators]
                analysis = Analysis(json.loads(body)["scope"], usable)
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
            say(
                ack=kind.decode(),
                windows=count,
                ms=round((time.perf_counter() - started) * 1000, 3),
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
