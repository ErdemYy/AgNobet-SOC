# AgNobet Zeek policy — version agnobet-zeek-config-v1.
# Offline PCAP analysis only. Loaded in addition to Zeek's default base scripts.

# JSON logs, epoch timestamps (float seconds, UTC).
redef LogAscii::use_json = T;

# Community ID on conn.log so Zeek flows can be matched with Suricata flows.
@load policy/protocols/conn/community-id-logging

# Monitored address space for local/remote classification.
redef Site::local_nets += { 10.0.0.0/8, 172.16.0.0/12, 192.168.0.0/16, [fc00::]/7 };
