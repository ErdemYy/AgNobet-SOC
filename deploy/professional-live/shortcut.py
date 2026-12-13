"""Desktop shortcut for the Windows SOC: opens Agnobet-Professional-SOC.cmd as administrator.

Npcap is AdminOnly, so the shortcut carries the "Run as administrator" flag; Windows still shows its own UAC prompt
on every start. Only the current user's Desktop is written; nothing else on the system changes.
"""

import os
import subprocess
from pathlib import Path

NAME = "AgNobet SOC.lnk"
RUNAS_BYTE, RUNAS_FLAG = 0x15, 0x20  # LinkFlags bit RunAsUser in the .lnk header (MS-SHLLINK 2.1.1)

SCRIPT = r"""
$ErrorActionPreference = 'Stop'
$desktop = [Environment]::GetFolderPath('Desktop')
$path = Join-Path $desktop $env:AGNOBET_LNK_NAME
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($path)
$s.TargetPath = $env:AGNOBET_LNK_TARGET
$s.WorkingDirectory = $env:AGNOBET_LNK_DIR
$s.IconLocation = $env:AGNOBET_LNK_ICON + ",0"
$s.Description = 'AgNobet Professional SOC (yerel / local)'
$s.Save()
$path
"""


def set_run_as_admin(data: bytes) -> bytes:
    if len(data) < 0x4C or data[:4] != b"\x4c\x00\x00\x00":
        raise ValueError("not a shell link file")
    out = bytearray(data)
    out[RUNAS_BYTE] |= RUNAS_FLAG
    return bytes(out)


def install(package_root: Path, runner=subprocess.run) -> Path:
    target = Path(package_root) / "Agnobet-Professional-SOC.cmd"
    if not target.is_file():
        raise ValueError(f"launcher not found: {target}")
    icon = Path(package_root) / "app" / "agnobet.ico"  # the web app's orbit mark (scripts/make_shortcut_icon.py)
    if not icon.is_file():
        raise ValueError(f"icon not found: {icon}")
    env = {"AGNOBET_LNK_NAME": NAME, "AGNOBET_LNK_TARGET": str(target), "AGNOBET_LNK_DIR": str(target.parent),
           "AGNOBET_LNK_ICON": str(icon)}
    result = runner(["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", SCRIPT],
                    env=os.environ | env, capture_output=True, text=True, timeout=60, check=True)
    link = Path(result.stdout.strip().splitlines()[-1])
    link.write_bytes(set_run_as_admin(link.read_bytes()))
    return link
