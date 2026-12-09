"""Strict alignment for normalized, source-verified publisher label rows."""

from dataclasses import dataclass

from pcap_features import MICROSECONDS, CompletedFlow


@dataclass(frozen=True, slots=True)
class LabelRow:
    capture_id: str
    row_id: str
    direction: tuple
    start_us: int
    end_us: int
    label: str

    def __post_init__(self):
        if not self.row_id or not self.capture_id or not self.label.strip():
            raise ValueError("label identity required")
        if self.start_us < 0 or self.start_us > self.end_us:
            raise ValueError("invalid label interval")


def align_label(flow: CompletedFlow, candidates, *, tolerance_us: int):
    """Return (row, status). The caller must stream all overlapping rows for the tuple."""
    if type(tolerance_us) is not int or not 0 <= tolerance_us <= MICROSECONDS:
        raise ValueError("label timestamp tolerance outside contract")
    if flow.values is None:
        return None, "feature_abstention"

    protocol, origin, responder = flow.direction
    reverse = (protocol, responder, origin)
    candidate = None
    observed_label = None
    overlaps = 0
    conflict = False
    for row in candidates:
        if row.capture_id != flow.capture_id or row.direction not in (flow.direction, reverse):
            continue
        if row.end_us < flow.start_us - tolerance_us or row.start_us > flow.end_us + tolerance_us:
            continue
        overlaps += 1
        conflict |= observed_label is not None and row.label != observed_label
        observed_label = row.label
        candidate = row
    if conflict:
        return None, "label_conflict"
    if overlaps > 1:
        return None, "ambiguous_overlap"
    if candidate is None:
        return None, "unmatched_tuple_or_interval"
    if candidate.direction != flow.direction:
        return None, "direction_mismatch"
    if (abs(candidate.start_us - flow.start_us) > tolerance_us
            or abs(candidate.end_us - flow.end_us) > tolerance_us):
        return None, "interval_boundary_mismatch"
    return candidate, "matched"
