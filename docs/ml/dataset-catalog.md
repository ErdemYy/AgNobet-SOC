# ML dataset catalog (Phase 3B)

Nothing in this catalog is committed to Git. Raw and prepared data live in
the git-ignored `data/ml/` and are re-creatable with `agnobet-ml fetch` /
`prepare`; every file is pinned by SHA-256 in a manifest.

## Acquired: UNSW-NB15

| Item | Value |
|---|---|
| Publisher | UNSW Canberra Cyber (N. Moustafa, J. Slay) |
| Official page | https://research.unsw.edu.au/projects/unsw-nb15-dataset |
| Download | the publisher's anonymous SharePoint share linked from that page (`datasets.UNSW_SHARE`); downloader allowlists `unsw-my.sharepoint.com`, HTTPS, refuses off-host redirects, 400 MB per-file cap, atomic writes, size check |
| Licence / terms | "Free use of the UNSW-NB15 dataset for academic research purposes is hereby granted in perpetuity"; commercial use requires the authors' agreement; the five papers listed on the page must be cited. **Not redistributed** by this repository. |
| Capture | IXIA PerfectStorm testbed, 22–23 Jan 2015 and 17–18 Feb 2015; synthetic benign traffic + 9 attack families |
| Acquired | 2026-11-15 (manifest `data/ml/raw/unsw-nb15/manifest.json`) |

### Files and checksums

| File | Bytes | SHA-256 |
|---|---:|---|
| UNSW-NB15_1.csv | 168 979 718 | `7d851bbeabd27894ce39c8e78835c73341fc946652fb7743b9eff193b55eb511` |
| UNSW-NB15_2.csv | 165 221 021 | `6130ad02873cc6069ae695cf2844f2e8c2e9a9a1b7532dd82ab8f202757cacf8` |
| UNSW-NB15_3.csv | 154 588 103 | `ae990a96c3dfcd425ce2801aadb1727a34d5e0ae6d8215dbcdae60dedfaef640` |
| UNSW-NB15_4.csv | 97 588 754 | `cdf563692d51d405541dd659ddcdad9fa01f001f05fe9fc4b67f00ca12fbc96a` |
| NUSW-NB15_features.csv | 4 044 | `c55f19cceebb6360dc50f44f8a5f246ccefbcf8a6c604ac1ad46e643869cafce` |
| UNSW-NB15_LIST_EVENTS.csv | 4 639 | `5b40f8128e2c87e691157c76debde04c328b0eb66bab97f1e7e17625f84497f2` |
| Bro `conn.log`, 43 hourly files | 261 280 018 total | per file in `raw/unsw-nb15/bro/manifest.json` |

Bro hours **not** downloaded (listed in the manifest): 22-1-2015 hour 3 (no
`conn.log` in the share) and 22-1-2015 hour 11 (202 MB single-hour burst,
excluded to bound download/memory/training time on a shared workstation).

### Prepared datasets (`agnobet-ml prepare csv|bro`)

| Source | Rows | Attack | Benign | Note |
|---|---:|---:|---:|---|
| `csv` | 2 540 047 | 321 283 | 2 218 764 | all four CSV files |
| `bro` | 919 321 | 31 072 | 888 249 | Bro rows joined 1:1 to CSV labels on 5-tuple + start second; 1 940 204 Bro rows, 919 324 matched (47 %); unmatched rows have no label and are excluded |

Per split (protocol `capture-holdout-v2`, see the
[evaluation protocol](evaluation-protocol.md)):

| Source | Split | Rows | Attack | Attack share |
|---|---|---:|---:|---:|
| csv | train | 1 109 661 | 241 859 | 21.8 % |
| csv | valid | 251 598 | 50 211 | 20.0 % |
| csv | calib | 91 585 | 6 998 | 7.6 % |
| csv | test (January) | 1 087 203 | 22 215 | 2.0 % |
| bro | train | 359 507 | 20 366 | 5.7 % |
| bro | valid | 83 949 | 4 931 | 5.9 % |
| bro | calib | 43 093 | 2 345 | 5.4 % |
| bro | test (January) | 432 772 | 3 430 | 0.8 % |

Attack categories in the `bro` test split: Exploits 1131, Fuzzers 1218,
Reconnaissance 610, Generic 195, DoS 170, Shellcode 83, Backdoor 14, Worms 9
(Analysis: none matched in January). Data quality recorded in the manifests:
duplicate rows within splits, test rows whose feature vector also occurs in
train (bro: 133 637 / 432 772 — mostly identical short benign flows), 205
(bro) / 510 (csv) feature vectors with conflicting labels, zero rows rejected
for invalid time/label or missing required features.

## Evaluated and not acquired

| Dataset | Reason |
|---|---|
| CSE-CIC-IDS2018 | CICFlowMeter features (inter-arrival times, per-packet length statistics, flag counts, active/idle times) are not observable from Zeek `conn`; no runtime parity possible without a new sensor-side extractor. |
| CICIoT2023 | DPKT per-packet window features; same parity problem; IoT-specific traffic. |
| UNSW-NB15 PCAPs (~100 GB) | Would allow measuring Zeek 9 vs 2015 Bro parity on identical traffic; too large for this workstation and phase — documented limitation. |

## Synthetic data

* `apps/ml/tests/synth.py` — deterministic flow-shaped data with 5 % label
  noise; used only to exercise the real training/registry/inference code in
  tests. Says nothing about detection performance.
* `anomaly.benchmark` — synthetic host windows with injected scan / bulk /
  failure anomalies; mechanism comparison only.
* Lab PCAPs (`agnobet_correlator.scenario`) — origin `lab_simulation`,
  `is_synthetic = true`; used for the real-engine chain test.
