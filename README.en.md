<p align="center"><img src="docs/assets/cover-en.png" alt="AğNöbet: a local network observer that shows the reason for every alert" width="100%"></p>

<p align="center"><a href="README.md">Türkçe</a> · <b>English</b></p>

AğNöbet reads the **packet headers** of a network you are allowed to watch, finds suspicious behaviour and shows **why**: which condition, which limit, which measurement, and what is not known. It runs on your computer, sends no data to a cloud and blocks nothing on its own. A person decides.

> **2.0.0-rc.5 is a release candidate.** It is not approved for production and the package is not signed. Detection quality has not been measured on independently labelled data, so there is no success rate here.

## Contents

[Screens](#screens) · [What it sees and what it does not](#what-it-sees-and-what-it-does-not) · [Quick start](#quick-start) · [How it works](#how-it-works) · [Machine learning](#machine-learning-tried-and-rejected) · [Privacy and security](#privacy-and-security) · [Development](#development) · [Limits](#limits)

## Screens

The data in these pictures is made up; none of it comes from a real network.

| | |
|---|---|
| ![Command Centre](docs/assets/gallery/03-komuta-en.png) **Command Centre.** Is it running, is there something to look at, are the rules healthy? | ![Live traffic](docs/assets/gallery/04-canli-en.png) **Live traffic.** A second that was not measured stays empty; it is not drawn as zero. |
| ![Alert detail](docs/assets/gallery/07-alarm-en.png) **Alert detail.** Condition, limit and measured value side by side. | ![13 threat classes](docs/assets/gallery/10-kapsam-en.png) **13 threat classes.** Which one is looked for directly, which has only an indicator, which is not supported. |
| ![Recorded sensors](docs/assets/gallery/08-sensorler-en.png) **Sensors.** Suricata and Zeek work on recorded files only; the live gate is closed. | ![AI Analyst](docs/assets/gallery/09-ai-en.png) **AI Analyst.** Which models were tried, and why were they rejected? |

<details><summary>Sign-in, introduction, phone and tablet size</summary>

| | |
|---|---|
| ![Sign-in](docs/assets/gallery/01-giris-en.png) Sign-in | ![Introduction](docs/assets/gallery/02-tanitim-en.png) First sign-in introduction |
| ![Phone](docs/assets/gallery/11-mobil-en.png) Phone size (emulated) | ![Tablet](docs/assets/gallery/12-tablet-en.png) Tablet size (emulated) |

</details>

## What it sees and what it does not

Of 13 threat classes, **1** is looked for directly, **7** have a partial indicator, **2** are research and **3** are not supported. The application shows the same table.

| State | Classes | Meaning |
|---|---|---|
| Supported | Fast TCP port scan | The rule looks for this behaviour directly. It does not state a detection rate |
| Partial indicator | DoS, DDoS, authentication abuse, DNS tunnelling, DGA, C2 beaconing, data exfiltration | A trace of the behaviour is visible; it cannot be named for certain |
| Research | Lateral movement, unusual behaviour | Offline experiment only |
| Not supported | Botnet, ARP spoofing, suspected MITM | The required measurement does not exist |

Details and evidence (Turkish): [coverage matrix](docs/v2/DETECTION_COVERAGE_MATRIX_FINAL.md). The application sees only the traffic **this computer sees**, not other devices on the same router.

## Quick start

### Windows application

You need Windows 11 (64-bit) and at least 3.5 GB of free memory at start. Live monitoring also needs [Npcap](https://npcap.com) and [Wireshark](https://www.wireshark.org), which are not in the package. Docker and the internet are not needed.

1. Download the ZIP file and `SHA256SUMS` from [Releases](https://github.com/ErdemYy/AgNobet-SOC/releases).
2. Compare the digest: `Get-FileHash .\Agnobet-2.0.0-rc.5-Windows.zip`
3. Extract the ZIP to a permanent folder and open `Agnobet-Professional-SOC.cmd`. The package is unsigned, so Windows shows an unknown publisher.
4. On first start the window prints the `admin` and `analyst` passwords **once**. Save them.
5. Sign in on the page that opens. Monitoring starts switched off; you authorise your own network and start it.

For a desktop icon run `.\Agnobet-Professional-SOC.cmd --install-shortcut`. More: [user guide](docs/WINDOWS_KULLANIM_TR_EN.md).

**To follow it from a tablet**, install `AgNobet-Tablet-v2.0.0-rc.5.apk` from the release page. The tablet shows the same pages over your own private network, **read-only**. [Steps](docs/WINDOWS_KULLANIM_TR_EN.md#agnobet--windows-guide).

### Docker main system

This is a separate installation and is **not connected** to the Windows application. It uses PostgreSQL and Redis and processes authorised records already decoded by Suricata and Zeek. The configuration is an example, not approved for production: [`deploy/production-example`](deploy/production-example).

### Coming from 1.6.0

- **Windows application:** unpack into a new folder and keep the old one. Before the first start, close the old version and copy its profile folder `%LOCALAPPDATA%\AgNobet\ProfessionalLive`. The `.cmd` file uses the same profile: accounts and alerts carry over, and 1.6.0 can still read them if you go back.
- **Docker main system:** take a backup first. Three new migrations (`0010`–`0012`) run with `alembic -c apps/api/alembic.ini upgrade head`. They only add tables, columns and one index.

## How it works

```mermaid
flowchart LR
  A["Capture<br/>first 128 bytes"] --> B["Masking<br/>address → label"] --> C["Window<br/>10 or 60 s"] --> D{"Is the<br/>measurement sound?"}
  D -- no --> X["Abstains<br/>and says why"]
  D -- yes --> E["8 rules"] --> F["Alert<br/>merged within 300 s"] --> G["Incident"] --> H["Analyst decides"]
```

- **A signal is not an attack.** A rule finds an indication; a person confirms it.
- **What was not measured is not hidden.** Zero, empty and unknown look different.
- **Data sources do not mix.** Live network, laboratory, recording and research are labelled separately.

| Part | Content |
|---|---|
| `apps/web` | Next.js interface (Turkish and English) |
| `deploy/professional-live` | Windows application: launcher, capture, eight rules, alerts |
| `apps/{api,ingest,detector,correlator,intel,ml}` | Docker main system |
| `research/{ai,detection,coverage,validation}` | Offline experiments; not in the package |
| `docs/v2`, `docs/evidence` | Design, reports and the records behind the numbers (mostly Turkish) |

## Machine learning: tried and rejected

No model runs in the product; every live alert comes from an open rule. Random Forest and LightGBM were trained on published recordings. On slow scans they found **more** windows than a plain count, but they also flagged normal devices: 933 and 114 episodes. The limit written before training was 0, so both were rejected. No personal traffic was used. These are development results, not success rates: [model decision](docs/v2/MODEL_DECISION_FINAL.md) (Turkish).

## Privacy and security

- At most the first 128 bytes of a packet are read; raw packets are not written to disk.
- Addresses become masked labels. The key of the label changes at every start.
- The server listens on `127.0.0.1` only. An optional tablet bridge is read-only, is off at every start and opens only on a private network, with HTTPS and a pairing code.
- There are admin and analyst roles, CSRF and origin checks.
- Nothing is blocked automatically.

Use it only on your own network or with written permission. To report a vulnerability: [SECURITY.md](SECURITY.md).

## Development

You need Python 3.12, [uv](https://docs.astral.sh/uv/), Node 24+ and pnpm 12.

```bash
uv sync --all-packages --frozen
pnpm install --frozen-lockfile

pnpm typecheck && pnpm lint && pnpm test                         # web
cd deploy/professional-live && python -m pytest . -o addopts="--import-mode=prepend"   # Windows application
uv run pytest -m "not engines"                                   # main system (needs PostgreSQL and Redis)
```

Tests that ran, were skipped or are blocked are listed separately: [test matrix](docs/v2/TEST_MATRIX_FINAL.md). Rules for contributions: [CONTRIBUTING.md](CONTRIBUTING.md). Changes: [CHANGELOG.md](CHANGELOG.md).

## Limits

- No validation with independent labels; precision and recall are not reported.
- One possible false alarm is open: heavy TCP traffic to port 53 (B14).
- No 24-hour observation on a physical network. Phone and tablet sizes were only emulated.
- The content of encrypted traffic is not visible; only timing, volume and connection patterns are used.

## Contribution and licence

This is an education and research project. Most of the code, tests and documents were produced with AI coding assistants, as the commits state. The code is under the [MIT](LICENSE) licence. Third-party assets keep their own licences: [NOTICE](NOTICE). The licence texts of the components in the Windows package ship inside it.
