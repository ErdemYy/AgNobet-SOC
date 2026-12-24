r"""Desktop shortcut "AğNöbet 2.0" for the Windows SOC.

It opens Agnobet-Professional-SOC.cmd of one versioned package with one named profile. Npcap is
AdminOnly, so the shortcut carries the "Run as administrator" flag; Windows still shows its own UAC
prompt on every start. Only the current user's Desktop is written (its real place, also when
OneDrive moved it); nothing else on the system changes.

The link starts ``cmd.exe`` itself and not the ``.cmd`` file. Windows opens a ``.cmd`` as administrator
with ``cmd.exe /C "%1" %*``; with a quoted profile after it, cmd removes the first and the last quote
and the window closes at once. ``/s`` with one extra pair of quotes keeps the command as written.

* ``AgNobet SOC.lnk`` (the V1 shortcut) is a different file and is never touched.
* A link of this name that points to something other than an AgNobet package is refused.
* A replaced shortcut is first copied to ``%LOCALAPPDATA%\AgNobet\shortcut-backup``; ``restore``
  puts it back. The copy never goes into the profile: the application must create that folder
  itself, with its protected permissions.
* The finished file is read back through Windows and compared before it counts as installed.
"""

import json
import os
import re
import subprocess
from datetime import datetime
from pathlib import Path

NAME = "AğNöbet 2.0.lnk"
LAUNCHER = "Agnobet-Professional-SOC.cmd"
# Both below %LOCALAPPDATA%; the V1 profile stays as it is.
PROFILE = Path("AgNobet") / "AgNobet-2.0"
BACKUPS = Path("AgNobet") / "shortcut-backup"
# LinkFlags bit RunAsUser in the .lnk header (MS-SHLLINK 2.1.1)
RUNAS_BYTE, RUNAS_FLAG = 0x15, 0x20

COMMON = r"""
$ErrorActionPreference = 'Stop'
[Console]::OutputEncoding = [Text.Encoding]::UTF8
$folder = $env:AGNOBET_LNK_FOLDER
if (-not $folder) { $folder = [Environment]::GetFolderPath('DesktopDirectory') }
$path = Join-Path $folder $env:AGNOBET_LNK_NAME
# WScript.Shell passes the link's own file name through the ANSI code page: use a plain copy.
$name = 'agnobet-' + [guid]::NewGuid().ToString('N') + '.lnk'
$plain = Join-Path ([IO.Path]::GetTempPath()) $name
"""
READ = (
    COMMON
    + r"""
if (-not (Test-Path -LiteralPath $path)) {
  @{path = $path; exists = $false} | ConvertTo-Json -Compress; exit 0
}
Copy-Item -LiteralPath $path -Destination $plain
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($plain)
Remove-Item -LiteralPath $plain
@{path = $path; exists = $true; target = $s.TargetPath; arguments = $s.Arguments
  directory = $s.WorkingDirectory
  icon = $s.IconLocation; description = $s.Description} | ConvertTo-Json -Compress
"""
)
WRITE = (
    COMMON
    + r"""
$s = (New-Object -ComObject WScript.Shell).CreateShortcut($plain)
$s.TargetPath = $env:AGNOBET_LNK_TARGET
$s.Arguments = $env:AGNOBET_LNK_ARGUMENTS
$s.WorkingDirectory = $env:AGNOBET_LNK_DIR
$s.IconLocation = $env:AGNOBET_LNK_ICON + ",0"
$s.Description = 'AgNobet 2.0 - yerel ag izleme / local network monitoring'
$s.Save()
@{path = $path; plain = $plain} | ConvertTo-Json -Compress
"""
)


def command(target: Path, profile: Path) -> tuple[Path, str]:
    """The program and the arguments of the link."""
    if "%" in f"{target}{profile}":  # cmd.exe would expand it
        raise ValueError("a path with a percent sign cannot be passed on")
    shell = Path(os.environ["SYSTEMROOT"]) / "System32" / "cmd.exe"
    return shell, f'/d /s /c ""{target}" --desktop --profile "{profile}""'


def launcher(link: dict) -> Path | None:
    """The package start file that a link opens; None when it opens something else."""
    target = Path(link["target"])
    if target.name.lower() == "cmd.exe":
        inner = re.match(r'/d /s /c ""([^"]+)" --desktop ', link["arguments"])
        target = Path(inner[1]) if inner else target
    return target if target.name == LAUNCHER else None


def set_run_as_admin(data: bytes) -> bytes:
    if len(data) < 0x4C or data[:4] != b"\x4c\x00\x00\x00":
        raise ValueError("not a shell link file")
    out = bytearray(data)
    out[RUNAS_BYTE] |= RUNAS_FLAG
    return bytes(out)


def _shell(script, runner, **values):
    result = runner(
        ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script],
        env=os.environ | {k: str(v) for k, v in values.items()},
        capture_output=True,
        encoding="utf-8",
        timeout=60,
        check=True,
    )
    return json.loads(result.stdout.strip().splitlines()[-1])


def read(folder: Path | None = None, runner=subprocess.run) -> dict:
    """The shortcut as Windows itself reads it."""
    return _shell(READ, runner, AGNOBET_LNK_NAME=NAME, AGNOBET_LNK_FOLDER=folder or "")


def default_profile() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / PROFILE


def backup_folder() -> Path:
    return Path(os.environ["LOCALAPPDATA"]) / BACKUPS


def install(
    package_root: Path,
    profile: Path | None = None,
    *,
    folder: Path | None = None,
    backups: Path | None = None,
    runner=subprocess.run,
) -> Path:
    root = Path(package_root).absolute()
    profile = Path(profile or default_profile()).absolute()
    target, icon = root / LAUNCHER, root / "app" / "agnobet.ico"
    for part, path in (("launcher", target), ("icon", icon)):
        if not path.is_file():
            raise ValueError(f"{part} not found: {path}")
    shell, arguments = command(target, profile)
    before = read(folder, runner)
    if before["exists"]:
        if launcher(before) is None:
            raise ValueError(f"another program owns {before['path']}; it was left as it is")
        kept = Path(backups or backup_folder())
        kept.mkdir(parents=True, exist_ok=True)
        stamp = datetime.now().strftime("%Y%m%d-%H%M%S-%f")
        (kept / f"{stamp}.lnk").write_bytes(Path(before["path"]).read_bytes())
    made = _shell(
        WRITE,
        runner,
        AGNOBET_LNK_NAME=NAME,
        AGNOBET_LNK_FOLDER=folder or "",
        AGNOBET_LNK_TARGET=shell,
        AGNOBET_LNK_DIR=root,
        AGNOBET_LNK_ICON=icon,
        AGNOBET_LNK_ARGUMENTS=arguments,
    )
    link, plain = Path(made["path"]), Path(made["plain"])
    ready = link.with_suffix(".tmp")
    try:
        ready.write_bytes(set_run_as_admin(plain.read_bytes()))
        os.replace(ready, link)
    finally:
        plain.unlink(missing_ok=True)
        ready.unlink(missing_ok=True)
    after = read(folder, runner)
    wanted = {"arguments": arguments, "directory": str(root)}
    if Path(after["target"]) != shell or wanted.items() - after.items():
        raise ValueError(f"Windows reads the shortcut differently from what was written: {after}")
    return link


def restore(
    *, folder: Path | None = None, backups: Path | None = None, runner=subprocess.run
) -> Path:
    """Put the newest saved shortcut back. A second call goes one further back."""
    saved = sorted(Path(backups or backup_folder()).glob("*.lnk"))
    if not saved:
        raise ValueError("no saved shortcut")
    link = Path(read(folder, runner)["path"])
    link.write_bytes(saved[-1].read_bytes())
    saved[-1].unlink()
    return link
