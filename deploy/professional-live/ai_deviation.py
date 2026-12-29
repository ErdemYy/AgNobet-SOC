"""MASTER-07. How far a computer's traffic is from its own usual level: one feature contract, two
strict parameter files and their scores.

The question is about change, not about attacks. A score says how unusual a 10 s window is beside
the windows a model was fitted on; it is no probability, no verdict and no threat. Training
(``research/ai/deviation.py``) and inference use ``row`` below, so both see the same numbers in the
same order.

Nothing here can run code from a file: a model is numbers in JSON, read by ``read_table`` with
bounds on size, depth, types and structure. Nothing here loads a file by itself either; the product
does that only for a pin in ``ai_shadow_models.PINNED_MODELS``, which is empty."""

import hashlib
import json
import math
import struct

TASK = "own_behaviour_deviation"
SCORE_TYPE = "deviation_score"
ISOLATION_SCHEMA = "agnobet-isolation-table-v1"
ROBUST_SCHEMA = "agnobet-robust-table-v1"
CONTRACT = "agnobet-deviation-input-v1"
# Model input, in this order: v2 feature -> how it is scaled. ``log1p`` for counts and rates, whose
# range spans decades; shares stay as they are. Left out on purpose: the z values (a model of the
# usual level already is their subject), contact regularity (its memory has no fixed length) and
# everything that only follows another column.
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
    ("attempt_targets_10m", "log1p"),
    ("attempts_answered_share_1m", "as_is"),
    ("log_packets_1m_vs_10m", "as_is"),
)
NAMES = tuple(name for name, _ in INPUTS)
HISTORY_SECONDS = 600  # the longest past any input looks at; training parts are kept this far apart
# Three kinds of "no value", never mixed. Quiet: the thing did not happen, which is itself normal
# behaviour and reaches the model as a missing value. The other two end in an abstention.
QUIET = {
    "new_flow_share": ("no_tcp_or_udp_flow",),
    "tcp_reset_packet_share": ("no_tcp",),
    "attempts_answered_share_1m": ("no_connection_attempt",),
}
HISTORY = ("baseline_warmup", "history_too_short", "flow_warmup", "previous_window_not_observed")
# Marks of a window whose content cannot be trusted; the shadow path refuses the same ones first.
UNUSABLE = ("sensor_loss", "timestamp_regression", "state_capacity", "partial_window")
CONTRACT_SHA256 = hashlib.sha256(
    json.dumps(
        [CONTRACT, INPUTS, HISTORY_SECONDS, QUIET, HISTORY, UNUSABLE], separators=(",", ":")
    ).encode()
).hexdigest()

MAX_TREES, MAX_DEPTH, MAX_TREE_NODES, MAX_SUBSAMPLE = 500, 32, 8_191, 4_096
EULER_GAMMA = 0.5772156649015329
COLUMNS = ("f", "t", "l", "r", "m", "n")


class DeviationError(ValueError):
    pass


def row(named, missing, flags):
    """``(values, None)`` in contract order, or ``(None, reason)`` when the window cannot be judged.

    NaN marks an expected silence. A gap in the history or in the observation is never turned into
    a number."""
    for flag in UNUSABLE:
        if flag in flags:
            return None, flag
    values = []
    for name, scale in INPUTS:
        if name not in named:
            return None, "input_missing"
        value = named[name]
        if value is None:
            why = missing.get(name)
            if why in QUIET.get(name, ()):
                values.append(math.nan)
                continue
            return None, "history_too_short" if why in HISTORY else why or "input_missing"
        if type(value) not in (int, float) or not math.isfinite(value):
            return None, "input_not_finite"
        if scale == "log1p":
            if value < 0:
                return None, "input_out_of_range"
            value = math.log1p(value)
        values.append(float(value))
    return values, None


def path_constant(n):
    """Mean path length of an unsuccessful search in a tree of ``n`` samples (Liu et al. 2008)."""
    if n <= 1:
        return 0.0
    return 1.0 if n == 2 else 2.0 * (math.log(n - 1.0) + EULER_GAMMA) - 2.0 * (n - 1.0) / n


def need(ok, code="model_format_invalid"):
    if not ok:
        raise DeviationError(code)


def number(value):
    need(type(value) in (int, float) and math.isfinite(value))
    return float(value)


class _Table:
    """What both files share: identity, the feature schema, the input contract and a threshold."""

    kind, score_type = "model", SCORE_TYPE
    # The input contract; ``ai_trial_models`` puts its own in this place.
    names, contract_sha256, row = NAMES, CONTRACT_SHA256, staticmethod(row)

    def __init__(self, data, *, schema, schema_sha256):
        need(type(data) is dict and data.get("schema") == schema)
        need(data.get("featureSchemaSha256") == schema_sha256, "feature_schema_mismatch")
        need(data.get("contractSha256") == self.contract_sha256, "input_contract_mismatch")
        need(data.get("features") == list(self.names), "input_order_mismatch")
        need(data.get("task") == TASK and data.get("scoreType") == SCORE_TYPE)
        need(all(type(data.get(k)) is str and data[k] for k in ("id", "version")))
        self.id, self.version, self.task = data["id"], data["version"], data["task"]
        self.threshold = number(data.get("threshold"))

    def score(self, values):
        raise NotImplementedError

    def judge(self, named, missing, flags):
        """(state, reason, score). The names of the states are those of the shadow path."""
        values, why = self.row(named, missing, flags)
        if values is None:
            return "abstained", why, None
        score = self.score(values)
        if score is None:
            return "abstained", "too_few_usable_inputs", None
        if not math.isfinite(score):
            raise DeviationError("score_not_finite")
        over = score > self.threshold
        return (
            "candidate" if over else "clear",
            "deviation_over_threshold" if over else "deviation_under_threshold",
            score,
        )


class IsolationTable(_Table):
    """An isolation forest as plain numbers. Score 0..1, higher is more unusual.

    Not a vote of classes: a window scores by how few splits separate it from the training sample.
    Each leaf keeps how many training rows it holds, because a leaf that was not split further
    stands for a longer path."""

    def __init__(self, data, *, schema_sha256):
        super().__init__(data, schema=ISOLATION_SCHEMA, schema_sha256=schema_sha256)
        need(0 <= self.threshold <= 1)
        size, trees = data.get("subsample"), data.get("trees")
        need(type(size) is int and 2 <= size <= MAX_SUBSAMPLE)
        need(type(trees) is list and 0 < len(trees) <= MAX_TREES)
        self.subsample = size
        self.trees = [self._tree(t) for t in trees]
        self.scale = path_constant(size) * len(trees)

    def _tree(self, tree):
        need(type(tree) is dict and set(tree) == set(COLUMNS))
        columns = [tree[k] for k in COLUMNS]
        count = len(columns[0]) if type(columns[0]) is list else 0
        need(0 < count <= MAX_TREE_NODES)
        need(all(type(c) is list and len(c) == count for c in columns))
        depth, value = [None] * count, [0.0] * count
        depth[0], held = 0, 0
        for i, (f, t, left, right, missing, size) in enumerate(zip(*columns, strict=True)):
            need(all(type(v) is int for v in (f, left, right, missing, size)))
            need(depth[i] is not None and depth[i] <= MAX_DEPTH, "model_structure_invalid")
            need(number(t) is not None and missing in (0, 1))
            if f < 0:
                need(size >= 1, "model_structure_invalid")
                value[i] = depth[i] + path_constant(size)
                held += size
                continue
            need(f < len(self.names) and size == 0)
            # Children lie behind their parent and have one parent each: no loop, no shared branch.
            for child in (left, right):
                need(i < child < count and depth[child] is None, "model_structure_invalid")
                depth[child] = depth[i] + 1
        need(held == self.subsample, "model_structure_invalid")
        f, t, left, right, missing, _ = map(tuple, columns)
        return f, t, left, right, missing, tuple(value)

    def score(self, values):
        need(len(values) == len(self.names), "input_length_mismatch")
        # The trees were grown on 32-bit inputs and compare them so.
        values = struct.unpack(f"{len(values)}f", struct.pack(f"{len(values)}f", *values))
        need(not any(map(math.isinf, values)), "input_out_of_range")
        total = 0.0
        for f, t, left, right, missing, value in self.trees:
            i = 0
            while (k := f[i]) >= 0:
                x = values[k]
                i = left[i] if (missing[i] if x != x else x <= t[i]) else right[i]
            total += value[i]
        return 2.0 ** (-total / self.scale)


class RobustTable(_Table):
    """The plain reference: mean of the ``top`` largest distances from the training median, each in
    units of that feature's own spread. Unbounded above; 0 is exactly the usual level."""

    def __init__(self, data, *, schema_sha256):
        super().__init__(data, schema=ROBUST_SCHEMA, schema_sha256=schema_sha256)
        self.top, self.least = data.get("top"), data.get("minPresent")
        need(all(type(v) is int for v in (self.top, self.least)))
        need(1 <= self.top <= self.least <= len(self.names))
        centre = data.get("centre")
        need(type(centre) is dict and set(centre) <= set(self.names))
        need(len(centre) >= self.least)
        self.centre = []
        for i, name in enumerate(self.names):
            pair = centre.get(name)
            if pair is None:
                continue  # constant in training: it has no scale, and none is invented
            need(type(pair) is list and len(pair) == 2)
            middle, spread = map(number, pair)
            need(spread > 0)
            self.centre.append((i, middle, spread))

    def parts(self, values):
        need(len(values) == len(self.names), "input_length_mismatch")
        return sorted(
            ((abs(x - m) / s, self.names[i]) for i, m, s in self.centre if (x := values[i]) == x),
            reverse=True,
        )

    def score(self, values):
        found = self.parts(values)
        if len(found) < self.least:
            return None
        return sum(v for v, _ in found[: self.top]) / self.top


TABLES = {ISOLATION_SCHEMA: IsolationTable, ROBUST_SCHEMA: RobustTable}


def read_table(raw, *, schema_sha256):
    """A strict reader for the bytes of one file. Every doubt is a refusal with a code."""
    try:
        data = json.loads(raw, parse_constant=_no_constant)
    except (ValueError, RecursionError) as exc:
        raise DeviationError("model_format_invalid") from exc
    kind = TABLES.get(data.get("schema") if type(data) is dict else None)
    need(kind is not None, "model_format_invalid")
    return kind(data, schema_sha256=schema_sha256)


def _no_constant(name):
    raise ValueError(name)  # NaN and Infinity are not JSON; the default reader lets them pass
