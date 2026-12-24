"""The desktop shortcut: real .lnk files written and read by Windows, never on the desktop."""

import os
import subprocess

import pytest
import shortcut


@pytest.fixture
def place(tmp_path):
    root = tmp_path / "Kurulum yolu ğüşiöç" / "2.0.0-rc.5"
    (root / "app").mkdir(parents=True)
    (root / shortcut.LAUNCHER).write_text("@echo off\r\n", encoding="ascii")
    (root / "app" / "agnobet.ico").write_bytes(b"icon")
    desk = tmp_path / "Masaüstü"
    desk.mkdir()
    return {
        "root": root,
        "desk": desk,
        "profile": tmp_path / "Kişisel profil",
        "backups": tmp_path / "backups",
    }


def install(place, root=None):
    return shortcut.install(
        root or place["root"], place["profile"], folder=place["desk"], backups=place["backups"]
    )


def test_windows_reads_back_target_profile_and_icon(place):
    link = install(place)
    seen = shortcut.read(place["desk"])
    assert link == place["desk"] / "AğNöbet 2.0.lnk"
    assert shortcut.launcher(seen) == place["root"] / shortcut.LAUNCHER
    assert seen["directory"] == str(place["root"])
    assert seen["arguments"].endswith(f'" --desktop --profile "{place["profile"]}""')
    assert seen["icon"] == f"{place['root'] / 'app' / 'agnobet.ico'},0"
    assert link.read_bytes()[shortcut.RUNAS_BYTE] & shortcut.RUNAS_FLAG
    assert [p.name for p in place["desk"].iterdir()] == [link.name], (
        "nothing else is left on the desktop"
    )
    assert not place["profile"].exists(), "only the application may create the profile"


def test_the_command_of_the_link_really_reaches_the_launcher(place):
    """Windows builds this line from the link. The first version closed its window at once."""
    place["profile"].mkdir()
    (place["profile"] / "mark").touch()
    script = '@if "%~1"=="--desktop" if "%~2"=="--profile" if exist "%~3\\mark" exit /b 7\r\n'
    (place["root"] / shortcut.LAUNCHER).write_text(script, encoding="ascii")
    install(place)
    seen = shortcut.read(place["desk"])
    line = f'"{seen["target"]}" {seen["arguments"]}'
    assert subprocess.run(line, timeout=30, check=False).returncode == 7  # noqa: S603


def test_an_older_link_of_this_package_is_recognised_and_a_percent_sign_is_refused(place):
    old = {"target": str(place["root"] / shortcut.LAUNCHER), "arguments": "--desktop"}
    assert shortcut.launcher(old) == place["root"] / shortcut.LAUNCHER
    assert shortcut.launcher({"target": r"C:\Windows\System32\cmd.exe", "arguments": "/k"}) is None
    with pytest.raises(ValueError, match="percent sign"):
        shortcut.install(place["root"], place["profile"] / "%TEMP%", folder=place["desk"])


def test_an_update_can_be_taken_back(place):
    install(place)
    newer = place["root"].parent / "2.0.0"
    (newer / "app").mkdir(parents=True)
    for name in (shortcut.LAUNCHER, "app/agnobet.ico"):
        (newer / name).write_bytes((place["root"] / name).read_bytes())
    install(place, newer)
    assert shortcut.read(place["desk"])["directory"] == str(newer)
    shortcut.restore(folder=place["desk"], backups=place["backups"])
    assert shortcut.read(place["desk"])["directory"] == str(place["root"])
    with pytest.raises(ValueError, match="no saved shortcut"):
        shortcut.restore(folder=place["desk"], backups=place["backups"])


def test_a_foreign_shortcut_with_the_same_name_is_left_alone(place):
    other = place["root"] / "other.cmd"
    other.write_text("@echo off\r\n", encoding="ascii")
    script = (
        "$s = (New-Object -ComObject WScript.Shell).CreateShortcut($env:P);"
        " $s.TargetPath = $env:T; $s.Save()"
    )

    plain = place["desk"] / "plain.lnk"
    command = ["powershell.exe", "-NoProfile", "-NonInteractive", "-Command", script]
    names = os.environ | {"P": str(plain), "T": str(other)}
    subprocess.run(command, check=True, timeout=60, env=names)  # noqa: S603
    link = plain.rename(place["desk"] / shortcut.NAME)
    before = link.read_bytes()
    with pytest.raises(ValueError, match="another program owns"):
        install(place)
    assert link.read_bytes() == before
    assert not place["backups"].exists()


def test_an_incomplete_package_is_refused_before_anything_is_written(place):
    (place["root"] / "app" / "agnobet.ico").unlink()
    with pytest.raises(ValueError, match="icon not found"):
        install(place)
    assert not list(place["desk"].iterdir())
