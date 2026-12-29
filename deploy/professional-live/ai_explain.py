"""MASTER-14C. Which measurements moved a model's score away from the usual level.

One question for every model: beside this computer's (or the training traffic's) usual level, how
much of the score comes from each input? The answer is arithmetic on the model's own numbers:

* trees (LightGBM, Isolation Forest): exact Shapley values against one reference window, the usual
  level itself. They add up to ``raw score - raw score of the usual level``. For the boosted trees
  that is in log-odds, for the forest in path length, where shorter means more unusual.
* reconstruction (autoencoder, linear): the squared miss of each input. Their mean is the score.
* median and spread: the distances that the score is the mean of.

It describes the model, not the network. It is no cause, no probability and no verdict, and an input
that had no value is never given one."""

import math
import struct
from math import factorial

import ai_trial_models as models

MOST = 3
# From when on a measured value counts as different. One usual spread; where the usual level never
# moved (spread 0) a tenth for a share and one whole unit for a count, so that noise is not told.
CLEAR, CLEAR_SHARE, CLEAR_COUNT = 1.0, 0.1, 1.0
# (own inputs, reference inputs) on the way to a leaf -> the leaf's weight for each own input
_WEIGHT = {
    (a, b): factorial(a - 1) * factorial(b) / factorial(a + b)
    for a in range(1, 40)
    for b in range(0, 40 - a)
}


def _single(values):
    """The trees were grown on 32-bit inputs and compare them so."""
    return struct.unpack(f"{len(values)}f", struct.pack(f"{len(values)}f", *values))


def tree_shares(trees, values, reference):
    """Exact Shapley values of a sum of trees, for one window against one reference window. Only
    branches that at least one mix of the two can reach are walked."""
    out = [0.0] * len(values)
    for f, t, left, right, missing, value in trees:

        def way(i, x, left=left, right=right, missing=missing, t=t):
            return left[i] if (missing[i] if x != x else x <= t[i]) else right[i]

        stack = [(0, (), ())]
        while stack:
            i, own, other = stack.pop()
            k = f[i]
            if k < 0:
                a, b = len(own), len(other)
                if a:
                    part = value[i] * _WEIGHT[a, b]
                    for j in own:
                        out[j] += part
                if b:
                    part = value[i] * _WEIGHT[b, a]
                    for j in other:
                        out[j] -= part
                continue
            mine, usual = way(i, values[k]), way(i, reference[k])
            if mine == usual or k in own:
                stack.append((mine, own, other))
            elif k in other:
                stack.append((usual, own, other))
            else:
                stack.append((mine, (*own, k), other))
                stack.append((usual, own, (*other, k)))
    return out


def reference(table, values):
    """The usual level in contract order. An input without a usual level keeps its own value, so it
    neither gets nor hides a share."""
    return [
        table.usual[name][0] if name in table.usual else value
        for name, value in zip(models.NAMES, values, strict=True)
    ]


def parts(table, values):
    """One number for each input in contract order: what it added to the score (negative: what it
    took away), in the model's own unit."""
    family = table.family
    if family in ("lightgbm", "isolation_forest"):
        trees = table.table.trees if family == "lightgbm" else table.trees
        own, usual = values, reference(table, values)
        if family == "isolation_forest" or table.table.float32:
            own, usual = _single(own), _single(usual)
        found = tree_shares(trees, own, usual)
        # A short path is what makes a window unusual in the forest.
        return [-v for v in found] if family == "isolation_forest" else found
    told = table.misses(values) if hasattr(table, "misses") else table.parts(values)[: table.top]
    by = {name: amount for amount, name in told}
    return [by.get(name, 0.0) for name in models.NAMES]


def differs(name, value, usual, distance):
    """Whether a value in its own unit is clearly away from its usual level."""
    if value is None or usual is None:
        return False
    if distance is not None:
        return distance >= CLEAR
    least = CLEAR_SHARE if "_share" in name else CLEAR_COUNT
    return abs(value - usual) >= least - 1e-9


def tell(table, seen, most=MOST):
    """The inputs that raised the score most, over the windows the score stands for.

    ``seen`` holds (values, parts) of each of those windows. ``share`` is the part of the whole rise
    above the usual level; what lowered the score is left out. ``distance`` counts usual spreads and
    is None where the usual level never moved; ``clear``: the difference is large enough to tell."""
    if not seen:
        return []
    raised = [max(0.0, math.fsum(p[i] for _, p in seen)) for i in range(len(models.INPUTS))]
    whole = math.fsum(raised)
    if not whole > 0 or not math.isfinite(whole):
        return []
    out = []
    order = sorted(range(len(raised)), key=lambda i: (-raised[i], i))
    for i in order[:most]:
        if raised[i] <= 0:
            break
        name, scale = models.INPUTS[i]
        there = [v[i] for v, _ in seen if v[i] == v[i]]
        own = math.expm1 if scale == "log1p" else float
        middle, spread = table.usual.get(name, (None, 0.0))
        level = math.fsum(there) / len(there) if there else None
        away = None
        if level is not None and middle is not None and spread > 0:
            away = round(abs(level - middle) / spread, 2)
        value = None if level is None else round(own(level), 4)
        usual = None if middle is None else round(own(middle), 4)
        out.append(
            {
                "name": name,
                "share": round(raised[i] / whole, 3),
                "value": value,
                "usual": usual,
                "distance": away,
                "clear": differs(name, value, usual, away),
            }
        )
    return out


# ---------------------------------------------------------------------- MASTER-14D: by behaviour
# Many inputs measure one thing in several ways, and a tree gives the credit to whichever of them it
# happened to split on. So the inputs are also told together, as six behaviours. The groups follow
# from what the inputs measure; they were written before any share of a group had been looked at.
BEHAVIOURS = (
    ("volume", ("packets_per_second", "ip_bytes_per_second", "peak_second_packet_share",
                "mean_ip_packet_bytes")),
    ("direction", ("inbound_packet_share", "inbound_byte_share")),
    ("targets", ("remote_hosts", "remote_ports_contacted", "remote_host_entropy_bits",
                 "attempt_targets_1m", "top_remote_packet_share")),
    ("connections", ("active_flows", "new_flow_share", "tcp_attempts_out", "long_flow_share")),
    ("answers", ("attempts_answered_share_1m", "attempts_out_unanswered_share",
                 "attempts_out_refused_share", "syn_repeat_share", "one_way_peer_share",
                 "tcp_reset_packet_share")),
    ("protocol", ("udp_packet_share",)),
)  # fmt: skip
MOST_BEHAVIOURS = 2


def behaviours(table, seen, most=MOST_BEHAVIOURS):
    """The behaviours that raised the score most, each with the inputs that stand for it.

    Shapley shares add up, so a behaviour's share is the sum of its inputs' own: what raised and
    what lowered the score inside it is set off, and one that lowered it on the whole is left out.
    ``inputs`` are in the form of ``tell``, strongest first, their ``share`` still a part of the
    whole rise by input. A sentence may be made from those that are ``clear`` and from no other."""
    if not seen:
        return []
    at = {name: i for i, name in enumerate(models.NAMES)}
    amount = [math.fsum(p[i] for _, p in seen) for i in range(len(models.INPUTS))]
    sums = {name: math.fsum(amount[at[i]] for i in inputs) for name, inputs in BEHAVIOURS}
    whole = math.fsum(v for v in sums.values() if v > 0)
    if not whole > 0 or not math.isfinite(whole):
        return []
    told = {c["name"]: c for c in tell(table, seen, most=len(models.INPUTS))}
    order = {name: i for i, (name, _) in enumerate(BEHAVIOURS)}
    groups = dict(BEHAVIOURS)
    out = []
    for name in sorted(sums, key=lambda n: (-sums[n], order[n]))[:most]:
        if sums[name] <= 0:
            break
        inside = sorted((told[i] for i in groups[name] if i in told),
                        key=lambda c: (-c["share"], c["name"]))  # fmt: skip
        out.append({"id": name, "share": round(sums[name] / whole, 3), "inputs": inside,
                    "clear": any(c["clear"] for c in inside)})  # fmt: skip
    return out
