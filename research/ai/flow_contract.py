"""MASTER-06. What a finished-flow table can say about AgNobet's packet features, and what not.

A flow record is written when the flow ends. Its totals (packets, bytes, answers) are therefore not
known while the first 10 s window is open; only its first packet is. ``PARITY`` gives every product
feature (v1: 37, v2: 43 of which 42 selected; 46 names in all) one level:

EXACT         same definition at the same moment. No feature of the AIT table reaches it.
APPROXIMATE   the same idea from flow starts; the known differences are named.
UNAVAILABLE   the needed observation is not in the table.
LEAKAGE_RISK  only a whole-flow total exists, which would carry the future into the window.

So the product path answers INCOMPATIBLE. The research path has its own schema, made of flow starts
only; its results are FLOW_RESEARCH_ONLY and are never compared with a packet model.
"""

import hashlib
import json
from collections.abc import Collection
from typing import Any

from research.ai.features import FEATURES as V1
from research.ai.features import SPECS, WINDOW_SECONDS
from research.ai.features2 import ADDED, SELECTED

LEVELS = ("EXACT", "APPROXIMATE", "UNAVAILABLE", "LEAKAGE_RISK")
SCOPE = "FLOW_RESEARCH_ONLY"
_TOTAL = "whole-flow total, written when the flow ends"
_PACKETS = "time of each packet inside a flow"
_ANSWER = "answer counts of the whole flow; no field gives the time of the SYN-ACK or RST"
_START = "first packet of the flow (tstat first / c_first_abs)"
_PEERS = "peers with a packet in this window; flows opened earlier are not seen in a start"
_DIFFERENT = (
    "a flow is tstat's, not a SYN seen by our decoder; probes are merged; re-used ports differ"
)
# feature: (level, the raw field it would need or use, why)
_RULES: dict[str, tuple[str, str, str]] = {
    "packets_per_second": ("LEAKAGE_RISK", "c_pkts_all, s_pkts_all", _TOTAL),
    "ip_bytes_per_second": ("LEAKAGE_RISK", "c_bytes_all, s_bytes_all", _TOTAL),
    "mean_ip_packet_bytes": ("LEAKAGE_RISK", "c_bytes_all / c_pkts_all", _TOTAL + "; payload only"),
    "peak_second_packet_share": ("UNAVAILABLE", _PACKETS, "not in the table"),
    "inbound_packet_share": ("LEAKAGE_RISK", "c_pkts_all, s_pkts_all", _TOTAL),
    "inbound_byte_share": ("LEAKAGE_RISK", "c_bytes_all, s_bytes_all", _TOTAL),
    "tcp_packet_share": ("LEAKAGE_RISK", "packet totals per protocol", _TOTAL),
    "udp_packet_share": ("LEAKAGE_RISK", "packet totals per protocol", _TOTAL),
    "icmp_packet_share": ("UNAVAILABLE", "ICMP packets", "the table holds TCP and UDP only"),
    "iat_mean_ms": ("UNAVAILABLE", _PACKETS, "not in the table"),
    "iat_cv": ("UNAVAILABLE", _PACKETS, "not in the table"),
    "iat_max_ms": ("UNAVAILABLE", _PACKETS, "not in the table"),
    "active_flows": ("LEAKAGE_RISK", "first and last", "last is known when the flow has ended"),
    "packets_per_flow": ("LEAKAGE_RISK", "c_pkts_all, s_pkts_all", _TOTAL),
    "new_flow_share": ("LEAKAGE_RISK", "first and last", "the share needs the active flows"),
    "flow_age_mean_s": ("LEAKAGE_RISK", "durat", _TOTAL),
    "flow_age_max_s": ("LEAKAGE_RISK", "durat", _TOTAL),
    "tcp_attempts_out": ("APPROXIMATE", _START, _DIFFERENT),
    "tcp_attempts_in": ("APPROXIMATE", _START, _DIFFERENT),
    "syn_repeat_share": ("LEAKAGE_RISK", "c_syn_cnt", _TOTAL + "; the repeats have no time"),
    "tcp_reset_packet_share": ("LEAKAGE_RISK", "c_rst_cnt, s_rst_cnt", _TOTAL + "; 0 or 1 only"),
    "attempts_out_refused_share": ("LEAKAGE_RISK", "s_rst_cnt", _ANSWER),
    "attempts_out_unanswered_share": ("LEAKAGE_RISK", "s_pkts_all, s_syn_cnt", _ANSWER),
    "attempts_in_refused_share": ("LEAKAGE_RISK", "s_rst_cnt", _ANSWER),
    "attempts_in_unanswered_share": ("LEAKAGE_RISK", "s_pkts_all, s_syn_cnt", _ANSWER),
    "remote_hosts": ("UNAVAILABLE", _PACKETS, _PEERS),
    "remote_hosts_contacted": ("APPROXIMATE", _START, _DIFFERENT),
    "remote_ports_contacted": ("APPROXIMATE", _START, _DIFFERENT),
    "local_ports_targeted": ("APPROXIMATE", _START, _DIFFERENT),
    "top_remote_packet_share": ("LEAKAGE_RISK", "packet totals per peer", _TOTAL),
    "remote_host_entropy_bits": ("LEAKAGE_RISK", "packet totals per peer", _TOTAL),
    "log_packets_vs_previous": ("LEAKAGE_RISK", "packet totals", _TOTAL),
    "log_bytes_vs_previous": ("LEAKAGE_RISK", "byte totals", _TOTAL),
    "z_packets": ("LEAKAGE_RISK", "packet totals", _TOTAL),
    "z_bytes": ("LEAKAGE_RISK", "byte totals", _TOTAL),
    "z_remote_hosts": ("UNAVAILABLE", _PACKETS, _PEERS),
    "z_tcp_attempts": ("APPROXIMATE", _START, _DIFFERENT),
    "contact_interval_cv_min": ("UNAVAILABLE", _PACKETS, "a contact is speech after 2 s silence"),
    "targets_per_port_max": ("APPROXIMATE", _START, _DIFFERENT),
    "attempt_targets_1m": ("APPROXIMATE", _START, _DIFFERENT),
    "attempt_targets_10m": ("APPROXIMATE", _START, _DIFFERENT),
    "new_target_share": ("APPROXIMATE", _START, _DIFFERENT),
    "attempts_answered_share_1m": ("LEAKAGE_RISK", "s_syn_cnt", _ANSWER),
    "one_way_peer_share": ("LEAKAGE_RISK", "c_pkts_all, s_pkts_all", _TOTAL),
    "long_flow_share": ("LEAKAGE_RISK", "durat", _TOTAL),
    "log_packets_1m_vs_10m": ("LEAKAGE_RISK", "packet totals", _TOTAL),
}
_HISTORY = {
    "log_packets_vs_previous": "10 s + the window before", "log_bytes_vs_previous":
    "10 s + the window before", "contact_interval_cv_min": "up to 1 h of contacts",
    "attempt_targets_1m": "1 min", "attempts_answered_share_1m": "1 min",
    "attempt_targets_10m": "10 min", "new_target_share": "10 s against 10 min",
    "log_packets_1m_vs_10m": "1 min against 10 min", "long_flow_share": "flow age, cut at 60 s",
}  # fmt: skip


def _direction(name: str) -> str:
    if name.endswith("_out") or "_out_" in name or "contacted" in name or "target" in name:
        return "in" if name == "local_ports_targeted" else "out"
    return "in" if "_in_" in name or name.endswith("_in") or "inbound" in name else "both"


def parity() -> list[dict[str, Any]]:
    """One row per product feature, in schema order."""
    units = {s.name: s.unit for s in SPECS} | ADDED
    out = []
    for name in (*V1, *ADDED):
        level, field, why = _RULES[name]
        window = "2 to 10 min of own past" if name.startswith("z_") else _HISTORY.get(name, "10 s")
        out.append({
            "name": name,
            "v1Order": V1.index(name) + 1 if name in V1 else None,
            "v2SelectedOrder": SELECTED.index(name) + 1 if name in SELECTED else None,
            "type": "float or missing", "unit": units[name], "direction": _direction(name),
            "window": window,
            "knownInProduct": "window end + 3 s",
            "knownInFlowTable": "flow start" if level == "APPROXIMATE" else
            ("flow end" if level == "LEAKAGE_RISK" else "never"),
            "flowField": field, "missing": "NaN with a reason, never 0",
            "level": level, "why": why,
        })  # fmt: skip
    return out


def product_path(names: Collection[str] = SELECTED) -> dict[str, Any]:
    """May a flow table feed the packet model? Only if every feature it needs is EXACT."""
    short = {n: _RULES[n][0] if n in _RULES else "UNKNOWN_FEATURE" for n in names}
    wrong = {n: level for n, level in short.items() if level != "EXACT"}
    return {
        "status": "COMPATIBLE" if names and not wrong else "INCOMPATIBLE",
        "notExact": wrong,
        "reason": f"{len(wrong)} of {len(short)} features are not observed as the product does",
    }


# ------------------------------------------------------------------------------- the research path
SCHEMA = "agnobet-flow-start-v1"
SPREAD_MINUTES = 10
FEATURES = {  # name: unit. Everything is known when the last start of the window has been seen.
    "tcp_starts_out": "count",
    "udp_starts_out": "count",
    "tcp_starts_in": "count",
    "udp_starts_in": "count",
    "targets": "count",
    "target_ports": "count",
    "targets_per_port_max": "count",
    "ports_per_target_max": "count",
    "attempt_targets_1m": "count",
    "attempt_targets_10m": "count",
    "attempt_ports_10m": "count",
    "new_target_share": "share",
    "target_entropy_bits": "bit",
    "peak_second_start_share": "share",
    "start_gap_mean_ms": "ms",
    "start_gap_cv": "ratio",
    "log_starts_1m_vs_10m": "ln ratio",
}
ORDER = tuple(FEATURES)
SCHEMA_SHA256 = hashlib.sha256(
    json.dumps([SCHEMA, list(FEATURES.items()), WINDOW_SECONDS, SPREAD_MINUTES],
               separators=(",", ":")).encode()
).hexdigest()  # fmt: skip

# The publisher's label file, word by word (label_info.txt, md5 e32c0e08d15725999df0c6a0c02aff47).
POSITIVE = "horizontal_host_discovery"
BENIGN = (
    "browsing/update", "benign_share", "broken flow - benign", "mail", "monitoring",
    "HTTP(S) intra", "HTTP(S) DMZ", "HTTP", "HTTPS", "DNS", "SSH", "proxy", "mDNSv6", "mDNS",
    "bootp", "NTP", "systemd-resolver (local)", "benign DNS", "OpenVPN", "QUIC", "STUN VoIP",
    "NetBIOS", "GoogleDNS",
)  # fmt: skip
# Listed as benign, but the text itself or its peer (the attacker's host) contradicts that.
DOUBTFUL = {
    "update/command on unassigned port": "goes to the attacker's host at the end of the attack",
    "benign DNS - attacker requesting updates": "traffic of the attacker's host",
}
OTHER = (
    "service_scan", "online_cracking", "host_discover_dmz", "wpscan", "dirb_scan",
    "upload_rce_shell", "check_user_id", "check_netstat_t", "read_resolv", "check_network_config",
    "check_ps_a", "check_release", "read_group", "read_passwd", "check_date", "list_web_dir",
    "check_wp_config", "dump_wp_users", "read_profile", "dns_brute_force_start", "list_www",
    "check_who", "clear", "check_last", "check_id", "vpn_connect", "check_whoami", "check_uname_r",
    "check_meminfo", "check_uname_a", "check_df", "check_netstat_nat", "list_home",
    "check_netstat_l", "check_cpuinfo", "check_uptime", "check_pwd", "list_l", "data exfiltration",
)  # fmt: skip
LABELS: dict[str, str] = (
    dict.fromkeys(BENIGN, "benign")
    | dict.fromkeys(DOUBTFUL, "unknown")
    | dict.fromkeys(OTHER, "other_malicious")
    | {"host_discover_local": POSITIVE}
)


def label_class(label: str) -> str:
    """An unlisted label is unknown, never benign."""
    return LABELS.get(label, "unknown")


def window_role(outgoing: Collection[str], incoming: Collection[str]) -> str:
    """scan | benign | other | abstain:* for one device and window, from classes of its flows."""
    seen = {*outgoing, *incoming}
    if not seen:
        return "abstain:no_flow"
    if "unknown" in seen:
        return "abstain:unknown_label"
    if POSITIVE in outgoing:
        return "abstain:mixed_activity" if "other_malicious" in seen else "scan"
    return "benign" if seen == {"benign"} else "other"
