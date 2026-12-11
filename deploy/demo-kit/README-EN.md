# AğNöbet Demo Kit (USB)

This folder is a portable package for the AğNöbet graduation project presentation.

> **Important:**
> - This folder does **not** run the application, Suricata or Zeek from the USB stick.
> - The engines must be installed on the presentation computer.
> - Without them, Demo Studio shows the **previously recorded analysis**, clearly labelled as such.

## Contents

| Folder | Contents |
|---|---|
| `scenarios/` | The 10 scenario definitions (`scenarios.json`) |
| `pcap/` | Recording list (`RECORDINGS.json`), licence and citation; the PCAP files if their inclusion was approved |
| `reports/` | Phase reports and the Demo Studio final report |
| `presentation/` | Turkish presentation guide (Markdown, HTML and PDF when available) |
| `fallback/` | Hash-pinned recorded analysis results |
| `scripts/` | `verify-kit.ps1` (hash check), `check-readiness.ps1` (read-only readiness) |

## Use

1. **Verify the hashes:**
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\verify-kit.ps1
   ```
2. **Check the computer.** This step starts nothing:
   ```powershell
   powershell -ExecutionPolicy Bypass -File scripts\check-readiness.ps1
   ```
3. **Start AğNöbet with a separate presentation profile.**
4. **Open Demo Studio:** Demo Studio → PCAP Analysis Centre → Choose PCAP/PCAPNG. Then pick a recording from `pcap/` on the USB stick.

## About the recordings

- **Synthetic lab recordings:** Produced by deterministic generators in this project and labelled "Synthetic". They are not real captures.
- **CIC-IDS2017 excerpts:**
  - Source: the UNB Canadian Institute for Cybersecurity.
  - Redistribution is permitted with citation (`pcap/CITATION-CICIDS2017.txt`).
  - These excerpts are for the live IDS replay; they are not presented as Suricata/Zeek offline scenarios.
- **UDP/ICMP flood:** The kit holds **no** PCAP for this scenario, only the window evaluation evidence.
