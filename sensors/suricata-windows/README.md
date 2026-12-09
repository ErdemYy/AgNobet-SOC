# AgNobet Windows offline Suricata profile (`agnobet-suricata-windows-offline-v1`)

Configuration for the **native Windows Suricata 8.0.8** engine, used only for offline PCAP analysis
(`suricata.exe -r <pcap>`) through `deploy/professional-live/native_suricata.py`. It is separate from the
Docker profile in `../suricata/`, which stays pinned to the 4M (19 259 packet) acceptance reference.

| File | SHA-256 | Origin |
|---|---|---|
| `agnobet-windows-offline.yaml` | `42689462fa88a408bd1336dc6f90bfb701064c8c8150918dde3329ce5c957241` | derived from the MSI `suricata.yaml` (`dc3c44ed…`) by `build_profile.py` |
| `classification.config` | `54c5b94ba7cb7e1371c1c967dd8c3b95960938eaed6cecb8788195c19622cbd6` | unmodified copy from the 8.0.8 MSI |
| `reference.config` | `5b911ec14b8138eb7c5d6d28d51ab1bf154571a94a420c8860ebd72bb6410772` | unmodified copy from the 8.0.8 MSI |
| `threshold.config` | `bed55a0e5e31f01ba98edc33be445f1a6d5011baaf5f89e7112b29a8ea6585a9` | empty (comment only): no thresholds or suppressions |
| `validation/vars-coverage.rules` | `a7634aaa9c5b01a48e241d9ea78b54f0fda2d9c4d56631576491fba75a64941a` | validation only: one never-matching rule per stock variable |

The detection rules are `../suricata/rules/agnobet-fixture.rules` (`502d69d6…`), the same pinned file the Docker
profile uses.

Changes against the stock 8.0.8 config (everything else, including all 15 address-groups and 12 port-groups,
decoders, app-layer parsers, flow and stream settings, is kept as shipped):

1. `HOME_NET` = `[10.0.0.0/8,172.16.0.0/12,192.168.0.0/16,fc00::/7]` (the Docker profile's value).
2. `stats.enabled: no` (offline runs configure no stats logger).
3. `outputs`: only `eve-log` (`eve.json`, community-id, alert/flow/dns/http/tls/ssh/anomaly).
4. `rule-files: []`: rules come only from the explicit `-S` file.
5. `classification-file`, `reference-config-file`, `threshold-file`: relative names. Suricata resolves them from
   the **working directory**, so the engine must run with this directory as its cwd (the adapter does).

Rebuild (only after a verified Suricata upgrade), then update the pins in `native_suricata.PROFILE_PINS`, this table
and the tests:

```
python -I sensors/suricata-windows/build_profile.py
```

`native_suricata.py` refuses to start the engine when any pinned file differs.
