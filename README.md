<p align="center"><img src="docs/assets/cover-en.png" alt="AğNöbet: a local network observer that shows the reason for every alert" width="100%"></p>

<p align="center"><b>English</b> · <a href="README.tr.md">Türkçe</a></p>

<p align="center">
  <a href="https://github.com/ErdemYy/AgNobet-SOC/actions/workflows/ci.yml"><img src="https://github.com/ErdemYy/AgNobet-SOC/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/code-MIT-1fb8a9" alt="Code licence: MIT"></a>
</p>

AğNöbet (Turkish for *network watch*) reads the **packet headers** of a network you are allowed to watch, finds suspicious behaviour and shows **why**: which condition, which limit, which measurement, and what is not known. It runs on one Windows computer, sends nothing to a cloud, sends no scan packets and blocks nothing. A person decides.

**The problem it addresses.** Most security tools say *that* something is wrong. A home user or a student is left with a red label and no reason. AğNöbet puts the measured value next to its limit, names harmless causes that look the same, and says plainly what it could not see.

> **2.0.0-rc.17 is a release candidate, not a production release.** The package is unsigned. The only independently labelled check covers a single virtual machine, which is too little for a detection rate, so this page states none.

![Home screen while the built-in safe test runs](docs/assets/gallery/03-home-en.png)

## Contents

[Features](#features) · [Screens](#screens) · [Architecture](#architecture) · [Packet pipeline](#packet-pipeline) · [Detection engines](#detection-engines) · [Eight detectors](#the-eight-behavioural-detectors) · [Models](#machine-learning-models) · [Live experiment](#experimental-live-analysis) · [Devices](#devices-and-the-network-map) · [Windows](#windows-application) · [Tablet](#android-tablet) · [Technologies](#technologies) · [Data](#datasets-and-research) · [Install](#installation) · [Folders](#repository-layout) · [Tests](#tests-and-validation) · [Limits](#known-limits) · [Roadmap](#roadmap) · [Licence](#licence-and-credits)

## Features

- **Explained alerts.** Each alert lists its conditions, limits and measured values, a harmless explanation and a next step.
- **Eight open rules** over 10 and 60 second windows. They are the only source of live alerts.
- **Three models side by side** on the same recording: Isolation Forest, LightGBM and an autoencoder. They show scores and never raise an alert.
- **A device map without scanning.** It is drawn from what this computer already knows, and says when the total is unknown.
- **Honest gaps.** A value that was not measured stays empty; it is never drawn as zero.
- **Turkish and English**, on the PC and on a paired Android tablet.

## Screens

All pictures are from the packaged application. The traffic and the devices are **constructed for the pictures**; none of it comes from a real network.

| | |
|---|---|
| ![Live traffic](docs/assets/gallery/04-live-traffic-en.png)<br>**Live traffic.** Speed, protocols and the busiest masked addresses. | ![Network map](docs/assets/gallery/05-network-map-en.png)<br>**Network map.** Lines are traffic between this computer and a device. |
| ![Recorded analysis](docs/assets/gallery/07-recorded-analysis-en.png)<br>**Recorded analysis.** Three real models score an artificial mixture while it plays. | ![Three models live](docs/assets/gallery/06-three-models-en.png)<br>**Experimental live analysis.** Scores and thresholds on one time axis. |
| ![Alert centre](docs/assets/gallery/08-alert-centre-en.png)<br>**Alert centre.** Which rule, which evidence, which limit. | ![Threat coverage](docs/assets/gallery/09-threat-coverage-en.png)<br>**13 threat classes.** What is looked for, and where the application is blind. |

<details><summary>Sign-in, introduction, detector health and tablet</summary>

| | |
|---|---|
| ![Sign-in](docs/assets/gallery/01-sign-in-en.png)<br>Sign-in | ![Introduction](docs/assets/gallery/02-introduction-en.png)<br>First sign-in introduction |
| ![Detector health](docs/assets/gallery/10-detector-health-en.png)<br>Which rules work, and how good is their data? | ![Tablet home](docs/assets/gallery/11-tablet-home-en.png)<br>Tablet size |

</details>

## Architecture

The Windows application is what the releases contain. It needs no Docker, no database and no internet connection.

```mermaid
flowchart LR
  subgraph PC["One Windows computer"]
    N["Npcap + dumpcap<br/>first 128 bytes"] --> P["Python server<br/>127.0.0.1:47632"]
    P --> R["Eight rules<br/>alerts, incidents"]
    P -.->|bounded queue| M["Three models<br/>separate process"]
    P --> J[("Profile folder<br/>JSON files")]
    P <--> W["Next.js pages<br/>127.0.0.1:47631"]
  end
  W --> B["Browser"]
  P <-->|"HTTPS over the owner's<br/>Tailscale network"| T["Paired Android tablet"]
```

A second, separate edition runs in Docker for several sensors. It processes files already decoded by Suricata and Zeek and is an example configuration, not connected to the Windows application.

```mermaid
flowchart LR
  S["Suricata / Zeek<br/>recorded files"] --> I["ingest"] --> Q[("Redis")] --> D["detector,<br/>correlator"] --> V[("PostgreSQL")] --> A["FastAPI"] --> U["Next.js"]
```

The full comparison: [editions](docs/v2/EDITIONS_CAPABILITY_TABLE.md) (Turkish).

## Packet pipeline

```mermaid
flowchart LR
  A["Consent for one<br/>network and time"] --> B["Capture<br/>headers only"] --> C["Parse<br/>address, port, flags"] --> D["Rule windows<br/>10 or 60 s"] --> E{"Is the data<br/>good enough?"}
  E -- no --> X["Abstain<br/>and say why"]
  E -- yes --> F["Signal"] --> G["Alert<br/>merged within 300 s"] --> H["Analyst decides"]
```

Capture starts only after a time-limited statement that you may watch this network. Addresses are replaced by keyed labels before they are stored or shown; the key changes at every start. Raw packets are not written to disk.

## Detection engines

| Engine | What it does here | Live alerts |
|---|---|---|
| AğNöbet rules | Counts behaviour in time windows | **Yes, the only source** |
| Suricata 8.0.8 | Reads recorded files; ships with one harmless test rule | No |
| Zeek 9.0.2 | Turns recorded files into connection logs | No |
| Three models | Score the same windows as an experiment | No |

These parts do not vote together. A model score or a Suricata result never changes a rule's decision.

## The eight behavioural detectors

| Detector | Window | Looks for |
|---|---|---|
| Port scan | 10 s | At least 20 ports or 20 hosts, few answers |
| Repeated sign-in attempts | 60 s | At least 10 connections to SSH, RDP, FTP or Telnet |
| Regular connections | history | At least 8 connections at nearly equal intervals of 10 s to 1 h |
| Unusual DNS questions | 60 s | Long random-looking names, or many names that do not exist |
| Large outbound transfer | 60 s | At least 8 MiB out, 20 times more than in |
| Dense single source | 10 s | At least 2,000 packets and 100 SYN packets without ACK |
| Dense UDP or ICMP | 10 s | Unrequested packets at a high rate, hardly any answers |
| Many sources, one target | 10 s | At least 3,000 unrequested packets from 20 or more sources |

Together they touch 8 of 13 threat classes: **1** is looked for directly (fast TCP port scan) and **7** have a partial indicator. **2** classes are research and **3** are not supported (botnet, ARP spoofing, man in the middle). The application shows the same table.

## Machine learning models

| Model | Learned from | Idea |
|---|---|---|
| Isolation Forest | Normal traffic of one office computer | Unusual points are separated by few random cuts |
| LightGBM | Five office computers and labelled malicious traffic | Many small trees, each correcting the last |
| Autoencoder | The same normal traffic | What it cannot rebuild is unusual |

All three read the same 22 numbers per 10 second window. On **120 artificial mixtures** (malicious recordings added to clean ones) the eight rules noticed 72; the models noticed 96 to 108, depending on model and random seed. They also marked clean traffic far too often. None met the acceptance conditions written down before the experiment, so **none is approved** and none may raise an alert. These are development results, not a detection rate: [model cards](docs/v2/MASTER_13_MODEL_KARTLARI.md), [independent recordings](docs/v2/MASTER_14D_MODEL_COMPARISON.md) (Turkish).

> **The files of these three models and the sample recordings are not in the repository or in the release package.** Without them the recorded and live model pages say so; monitoring and the eight rules work normally. The package holds only two older models for uploaded connection logs, trained on UNSW-NB15 (free for academic research; commercial use needs its authors' agreement). They take no part in live monitoring.

## Experimental live analysis

For a lesson the three models may score the running session for 15 or 30 minutes. A copy of the packet summary goes through a bounded queue to a separate process, so the rules never wait. When the queue is full, windows are dropped and counted. The permission is fixed in the code and ends on 7 January 2027; it is not extended by the application.

## Devices and the network map

Devices come from three passive sources: traffic of this computer, the neighbour cache that Windows already keeps, and a client list that you may export from your router. No address is probed. "17 devices observed" and "the total is unknown" can both be true; a total appears only with a current and complete router list. The optional device memory stores names and first/last seen times without addresses, separately for each network.

## Windows application

- Built-in Python and Node.js; nothing is installed system-wide. Npcap is installed by you.
- Its own processes share a memory limit of 1,152 MB. When the computer runs low, the experimental models end first and monitoring goes on; if it gets worse the application closes safely and says why.
- Admin and analyst roles, scrypt password hashes, CSRF and origin checks, an audit log.

## Android tablet

The tablet application (2.0.0-rc.15, still current) opens the pages of the PC. Pair it once with a code. It reaches the PC over your own Tailscale network with HTTPS and only answers a tablet of the same account. It does no analysis itself.

## Technologies

Python 3.12 · TypeScript · Next.js 16 · React 19 · Npcap and dumpcap · Suricata · Zeek (WSL 2) · scikit-learn · LightGBM · NumPy · Java (Android) · Tailscale · PostgreSQL 17, Redis 8, FastAPI and Docker (server edition) · pytest, Vitest, Playwright, Ruff, mypy, ESLint, GitHub Actions

## Datasets and research

Training and tests used parts of **CICIDS2017** (normal office traffic) and **IoT-23** (malicious recordings); **CTU-SME-11** was used once as an independent check. UNSW-NB15 trained the two older connection-log models. The datasets are not redistributed here; their own terms apply. Experiment plans were written before the runs, and rejected models stay in the record. Start with [the data report](docs/v2/MASTER_14B_VERI_RAPORU.md) and [the replay experiment](docs/v2/MASTER_14D_REPLAY.md) (Turkish).

## Installation

**You need** Windows 11 (64-bit) and about 3.5 GB of free memory at start. Live monitoring also needs [Npcap](https://npcap.com) and [Wireshark](https://www.wireshark.org) (for `dumpcap`), and administrator rights.

1. Download the ZIP and `SHA256SUMS` from [Releases](https://github.com/ErdemYy/AgNobet-SOC/releases).
2. Compare the digest: `Get-FileHash .\Agnobet-2.0.0-rc.17-Windows.zip`
3. Extract it to a permanent folder and open `Agnobet-Professional-SOC.cmd`. The package is unsigned, so Windows shows an unknown publisher.
4. On the first start the window prints the `admin` and `analyst` passwords **once**. Save them.
5. Sign in on the page that opens. Monitoring is off until you authorise your own network. To look around first, use the built-in safe test: its traffic never leaves the computer.

Desktop icon: `.\Agnobet-Professional-SOC.cmd --install-shortcut`. More: [user guide](docs/WINDOWS_KULLANIM_TR_EN.md) (Turkish and English). Going back to an older version: keep its folder; both use the same profile.

**From source**

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile
pnpm typecheck && pnpm lint && pnpm test
cd deploy/professional-live && python -m pytest . -o addopts="--import-mode=prepend"
```

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24+ and pnpm 12. The Docker edition is described in [`deploy/production-example`](deploy/production-example).

## Repository layout

| Folder | Content |
|---|---|
| `apps/web` | The pages (Next.js, Turkish and English) |
| `deploy/professional-live` | Windows application: launcher, capture, eight rules, alerts, devices, tablet link |
| `apps/tablet-android` | Tablet application (Java) |
| `apps/{api,ingest,detector,correlator,intel,ml}` | Docker edition |
| `research/{ai,detection,coverage,validation}` | Offline experiments |
| `docs/v2`, `docs/evidence` | Design, reports and the records behind the numbers (mostly Turkish) |

## Tests and validation

| What | Result |
|---|---|
| Windows server tests | 1,607 passed, 24 skipped (rc.16) |
| Web tests | 1,344 passed (rc.16) |
| Browser checks on Windows | 63 of 63 (rc.16) |
| Eight rules on 34 stored inputs | Same decisions as the version before: 2,119 signals, 207 alerts |
| Recorded models in the finished rc.17 package | Same numbers as the research code |

rc.17 changes two alert texts, one version label and formatting; the related tests were run again, and [CI](https://github.com/ErdemYy/AgNobet-SOC/actions) runs on every push. These checks show that the software does what it is written to do. They do **not** show how many real attacks it would find.

## Known limits

- It sees only the traffic of the computer it runs on, not what other devices say to each other.
- Encrypted content is not visible; only timing, volume and connection patterns are used.
- The rules were checked against independent labels on one recording only (CTU-SME-11, one virtual machine): an alert came during, or within a minute after, 2 of its 22 attack periods. No general precision or recall is claimed.
- One dense TCP 53 observation (B14) could not be explained and stays *unresolved*.
- Windows are closed by packet time: on a silent network a decision waits for the next packet.
- No run of many hours has been measured. The package is not signed.

## Roadmap

1. Measure the rules on more traffic labelled by someone else.
2. Learn the normal of one computer over weeks before a model is considered again.
3. Place a sensor where more of the network is visible.

## Licence and credits

This is an education and research project by Erdem Yiğitsoy. Most of the code, tests and documents were produced with AI coding assistants, as the commits state. The code is under the [MIT](LICENSE) licence. Third-party assets keep their own licences: [NOTICE](NOTICE); the licence texts of the components in the Windows package ship inside it. Dataset credits: CICIDS2017 (Canadian Institute for Cybersecurity), IoT-23 and CTU-SME-11 (Stratosphere Laboratory, CTU in Prague).

Use it only on your own network or with written permission. Report a vulnerability: [SECURITY.md](SECURITY.md). Contributions: [CONTRIBUTING.md](CONTRIBUTING.md). Changes: [CHANGELOG.md](CHANGELOG.md).
