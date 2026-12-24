"""Answers of the Windows server for ML reads that have nothing to count.

No operational model runs here, so there is no inference, anomaly or drift: an honest empty page. Threat
intelligence is different: this edition has no such database at all, so those routes answer 404
``not_in_this_edition`` (server.do_GET) and never a list of zeros.
"""

PAGE = {"items": [], "total": 0, "offset": 0, "limit": 50, "next_cursor": None}
RESPONSES = {
    "/ml/drift": {"items": [], "overall": "insufficient_data"},
    "/ml/inferences": PAGE,
    "/ml/anomalies": PAGE,
}
