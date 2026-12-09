"""Preflight for chronological, grouped evaluation of aligned PCAP features."""

from collections import Counter
import hashlib
import math
import struct

from pcap_features import FEATURES

PHASES = ("train", "validation", "calibration", "test")


def audit_splits(rows, *, max_rows):
    """Consume (phase, group ID, CompletedFlow, LabelRow) tuples after alignment."""
    if type(max_rows) is not int or max_rows <= 0:
        raise ValueError("positive split audit row budget required")
    groups, vectors, labels = {}, {}, set()
    starts, ends = {}, {}
    support = {phase: Counter() for phase in PHASES}
    for i, (phase, group, flow, label) in enumerate(rows, 1):
        if i > max_rows:
            raise ValueError("split audit row budget exceeded")
        if phase not in support or not group or flow.values is None or label.capture_id != flow.capture_id:
            raise ValueError("invalid split row")
        if label.direction != flow.direction or len(flow.values) != len(FEATURES):
            raise ValueError("invalid split feature lineage")
        if groups.setdefault(group, phase) != phase:
            raise ValueError("capture group crosses splits")
        label_key = (label.capture_id, label.row_id)
        if label_key in labels:
            raise ValueError("publisher label row reused")
        labels.add(label_key)
        # Hash the actual float32 model representation, including native missing values.
        if any(v is not None and (type(v) not in (float, int) or not math.isfinite(v) or v < 0)
               for v in flow.values):
            raise ValueError("invalid split feature value")
        vector = struct.pack("<" + "f" * len(FEATURES), *(math.nan if v is None else v for v in flow.values))
        digest = hashlib.sha256(vector).digest()
        if vectors.setdefault(digest, phase) != phase:
            raise ValueError("feature vector crosses splits")
        starts[phase] = min(starts.get(phase, flow.start_us), flow.start_us)
        ends[phase] = max(ends.get(phase, flow.end_us), flow.end_us)
        support[phase][label.label] += 1

    classes = set(support["train"])
    if len(classes) < 2 or any(set(support[phase]) != classes for phase in PHASES):
        raise ValueError("splits lack independent support for every training class")
    for previous, phase in zip(PHASES, PHASES[1:]):
        if ends[previous] >= starts[phase]:
            raise ValueError("capture time overlaps or reverses split order")
    return {
        "rows": len(labels), "groups": len(groups), "unique_model_vectors": len(vectors),
        "class_support": {phase: dict(support[phase]) for phase in PHASES},
        "boundaries_us": {phase: [starts[phase], ends[phase]] for phase in PHASES},
    }
