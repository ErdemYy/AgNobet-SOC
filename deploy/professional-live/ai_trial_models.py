"""MASTER-13. The models one may try on a stored recording: one input contract, five table kinds.

The contract is that of the second deviation experiment (``research/ai/deviation2.py``): 22 inputs,
none of which looks back ten minutes, and a score that is the mean of the last minute. Training, the
command line, the shadow replay and the application all take rows, scores and minute means from
here, so one recording gives one set of numbers everywhere; a test keeps the contract equal to the
experiment's.

A table is numbers in JSON behind a strict reader. None of them is pinned for the live path."""

import hashlib
import json
import math
from collections import deque
from typing import ClassVar

import ai_deviation as base
from ai_shadow_models import MODEL_SCHEMA, ShadowModelError, TreeTable

CONTRACT = "agnobet-deviation-input-v2"
INPUTS = (
    ("packets_per_second", "log1p"),
    ("ip_bytes_per_second", "log1p"),
    ("peak_second_packet_share", "as_is"),
    ("inbound_packet_share", "as_is"),
    ("inbound_byte_share", "as_is"),
    ("udp_packet_share", "as_is"),
    ("active_flows", "log1p"),
    ("new_flow_share", "as_is"),
    ("tcp_attempts_out", "log1p"),
    ("tcp_reset_packet_share", "as_is"),
    ("remote_hosts", "log1p"),
    ("remote_ports_contacted", "log1p"),
    ("remote_host_entropy_bits", "as_is"),
    ("attempts_answered_share_1m", "as_is"),
    ("attempts_out_unanswered_share", "as_is"),
    ("attempts_out_refused_share", "as_is"),
    ("syn_repeat_share", "as_is"),
    ("one_way_peer_share", "as_is"),
    ("attempt_targets_1m", "log1p"),
    ("long_flow_share", "as_is"),
    ("mean_ip_packet_bytes", "log1p"),
    ("top_remote_packet_share", "as_is"),
)
NAMES = tuple(name for name, _ in INPUTS)
# Silence that is ordinary behaviour; any other missing value makes the window unusable.
QUIET = base.QUIET | {
    "attempts_out_unanswered_share": ("no_connection_attempt",),
    "attempts_out_refused_share": ("no_connection_attempt",),
    "syn_repeat_share": ("no_syn",),
    "long_flow_share": ("no_tcp_or_udp_flow",),
}
KEEP_SECONDS, KEEP_LEAST = 60, 3  # a score is the mean of a minute with at least three windows
CONTRACT_SHA256 = hashlib.sha256(
    json.dumps(
        [CONTRACT, INPUTS, QUIET, base.UNUSABLE, KEEP_SECONDS, KEEP_LEAST], separators=(",", ":")
    ).encode()
).hexdigest()
RECONSTRUCTION_SCHEMA = "agnobet-reconstruction-table-v1"
SCHEMAS = {
    "robust": base.ROBUST_SCHEMA,
    "linear_reconstruction": RECONSTRUCTION_SCHEMA,
    "isolation_forest": base.ISOLATION_SCHEMA,
    "autoencoder": RECONSTRUCTION_SCHEMA,
    "lightgbm": MODEL_SCHEMA,
}
SUSPICION = "laid_over_malware_likeness"  # what the supervised model was asked; never "attack"
MAX_LAYERS, MAX_WIDTH = 6, 256
DeviationError = base.DeviationError
need, number = base.need, base.number


def row(named, missing, flags):
    """``(values, None)`` in contract order, or ``(None, reason)``. A gap never becomes a number."""
    for flag in base.UNUSABLE:
        if flag in flags:
            return None, flag
    values = []
    for name, scale in INPUTS:
        value = named.get(name)
        if value is None:
            why = missing.get(name)
            if why not in QUIET.get(name, ()):
                return None, why or "input_missing"
            values.append(math.nan)
            continue
        if type(value) not in (int, float) or not math.isfinite(value):
            return None, "input_not_finite"
        if scale == "log1p":
            if value < 0:
                return None, "input_out_of_range"
            value = math.log1p(value)
        values.append(float(value))
    return values, None


class Minute:
    """The mean of the scores of the last minute; nothing while fewer than three are usable."""

    def __init__(self):
        self.kept = deque()

    def add(self, at, score):
        self.kept.append((at, score))
        while self.kept[0][0] <= at - KEEP_SECONDS:
            self.kept.popleft()
        if len(self.kept) < KEEP_LEAST:
            return None
        return math.fsum(s for _, s in self.kept) / len(self.kept)

    def clear(self):
        self.kept.clear()


class _Recent:
    """Puts this contract in the place of the first one."""

    names, contract_sha256, row = NAMES, CONTRACT_SHA256, staticmethod(row)


class Isolation(_Recent, base.IsolationTable):
    family = "isolation_forest"


class Robust(_Recent, base.RobustTable):
    family = "robust"


class Reconstruction(_Recent, base._Table):
    """A small network that has to repeat its input through a narrow middle; the score is the mean
    squared miss over the inputs that were there. With the identity as activation it is the plain
    linear reference (principal components)."""

    ACTIVATIONS: ClassVar = {"tanh": math.tanh, "identity": float}

    def __init__(self, data, *, schema_sha256):
        super().__init__(data, schema=RECONSTRUCTION_SCHEMA, schema_sha256=schema_sha256)
        self.family = data.get("family")
        need(self.family in ("autoencoder", "linear_reconstruction"))
        need(data.get("activation") in self.ACTIVATIONS)
        self.activation = self.ACTIVATIONS[data["activation"]]
        need(self.threshold >= 0)
        width = len(self.names)
        self.middle, self.spread = (self._line(data.get(k), width) for k in ("mean", "scale"))
        need(all(s > 0 for s in self.spread))
        layers = data.get("layers")
        need(type(layers) is list and 2 <= len(layers) <= MAX_LAYERS)
        self.layers = []
        narrow = before = width
        for layer in layers:
            need(type(layer) is dict and set(layer) == {"w", "b"})
            rows = layer["w"]  # one row for each output
            need(type(rows) is list and 0 < len(rows) <= MAX_WIDTH)
            weights = [self._line(r, before) for r in rows]
            self.layers.append((weights, self._line(layer["b"], len(rows))))
            before = len(rows)
            narrow = min(narrow, before)
        need(before == width and narrow < width, "model_structure_invalid")

    @staticmethod
    def _line(values, size):
        need(type(values) is list and len(values) == size)
        return tuple(number(v) for v in values)

    def misses(self, values):
        """(squared miss, input name) of the inputs that were there. A silent input enters as its
        training mean and is not judged."""
        need(len(values) == len(self.names), "input_length_mismatch")
        x = [
            (v - m) / s if v == v else 0.0
            for v, m, s in zip(values, self.middle, self.spread, strict=True)
        ]
        out = x
        for i, (weights, bias) in enumerate(self.layers):
            out = [
                math.fsum(w * v for w, v in zip(r, out, strict=True)) + b
                for r, b in zip(weights, bias, strict=True)
            ]
            if i < len(self.layers) - 1:
                out = [self.activation(v) for v in out]
        return [
            ((a - b) ** 2, name)
            for a, b, v, name in zip(x, out, values, self.names, strict=True)
            if v == v
        ]

    def score(self, values):
        found = self.misses(values)
        return math.fsum(m for m, _ in found) / len(found) if found else None


class Boosted:
    """LightGBM trees behind the reader of the shadow path, on this contract's rows."""

    family, score_type = "lightgbm", "uncalibrated_probability"
    names, row = NAMES, staticmethod(row)

    def __init__(self, data, *, schema_sha256):
        need(data.get("contractSha256") == CONTRACT_SHA256, "input_contract_mismatch")
        need(data.get("features") == list(NAMES), "input_order_mismatch")
        need(data.get("task") == SUSPICION)
        try:
            self.table = TreeTable(data, schema_sha256=schema_sha256, features=NAMES)
        except ShadowModelError as exc:
            raise DeviationError(str(exc)) from exc
        self.id, self.version, self.task = self.table.id, self.table.version, self.table.task
        self.threshold = self.table.threshold

    def score(self, values):
        need(len(values) == len(NAMES), "input_length_mismatch")
        return self.table.score(values)


KINDS = {
    base.ISOLATION_SCHEMA: Isolation,
    base.ROBUST_SCHEMA: Robust,
    RECONSTRUCTION_SCHEMA: Reconstruction,
    MODEL_SCHEMA: Boosted,
}


def read(raw, *, schema_sha256):
    """The bytes of one file as a scorer. Every doubt is a refusal with a code."""
    try:
        data = json.loads(raw, parse_constant=base._no_constant)
    except (ValueError, RecursionError) as exc:
        raise DeviationError("model_format_invalid") from exc
    kind = KINDS.get(data.get("schema") if type(data) is dict else None)
    need(kind is not None)
    table = kind(data, schema_sha256=schema_sha256)
    # The usual level of the training traffic: explains a mark, never makes one.
    usual = data.get("usual")
    need(type(usual) is dict and set(usual) <= set(NAMES))
    table.usual = {}
    for name, pair in usual.items():
        need(type(pair) is list and len(pair) == 2)
        table.usual[name] = (number(pair[0]), number(pair[1]))
    return table


def drivers(table, values, most=3):
    """The inputs furthest from the usual level, as (name, value, usual level, distance in units of
    the usual spread). Values are given back in their own unit. Measured, not a cause."""
    found = []
    for (name, scale), value in zip(INPUTS, values, strict=True):
        if value != value or name not in table.usual:
            continue
        middle, spread = table.usual[name]
        if spread <= 0:
            continue
        own = math.expm1 if scale == "log1p" else float
        found.append((abs(value - middle) / spread, name, own(value), own(middle)))
    found.sort(reverse=True)
    return [
        {"name": n, "value": round(v, 4), "usual": round(m, 4), "distance": round(d, 2)}
        for d, n, v, m in found[:most]
    ]
