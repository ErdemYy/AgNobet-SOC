"""The tablet application's own connection class against the real link, on this computer's loopback.

``Link.java`` and ``Words.java`` use nothing of Android, so the classes that run on the tablet are
the ones tested here.
The screens around it (``MainActivity.java``) need a device and are not covered. Skipped without a
JDK."""

import shutil
import subprocess
from pathlib import Path

import pytest
import tablet_link as tl
from test_tablet_link import HERE, secret, world  # noqa: F401 - ``world`` is a fixture

APP = Path(__file__).resolve().parents[2] / "apps/tablet-android"
CODE = APP / "src/com/agnobet/tablet"
SOURCES = (CODE / "Link.java", CODE / "Words.java")
JAVAC, JAVA = shutil.which("javac"), shutil.which("java")
pytestmark = pytest.mark.skipif(not (JAVAC and JAVA), reason="needs a JDK")
PROBE = """
package com.agnobet.tablet;
public class Probe {
    static String or(String s) { return s.equals("-") ? null : s; }
    public static void main(String[] a) throws Exception {
        if (a[0].equals("decode")) {
            for (int i = 1; i < a.length; i++) {
                Link.Code c = Link.decode(a[i]);
                System.out.println(c == null ? "wrong" : c.address + " " + c.secret);
            }
        } else if (a[0].equals("grouped")) {
            System.out.println(Link.grouped(Link.digits(a[1])));
        } else if (a[0].equals("words")) {
            java.io.PrintStream out = new java.io.PrintStream(System.out, true, "UTF-8");
            for (java.lang.reflect.Field f : Words.class.getDeclaredFields()) {
                out.println(f.getName() + "|" + f.get(Words.of(a[1])));
            }
        } else {
            Link link = new Link(a[1], Integer.parseInt(a[2]), or(a[3]));
            Link.Reply reply = a[0].equals("pair") ? link.pair(a[4]) : link.look(or(a[4]));
            System.out.println(reply);
            System.out.println(link.certificate);
            System.out.println(link.cookie);
        }
    }
}
"""


@pytest.fixture(scope="module")
def app(tmp_path_factory):
    folder = tmp_path_factory.mktemp("tablet-app")
    probe = folder / "Probe.java"
    probe.write_text(PROBE, encoding="utf-8")
    command = [JAVAC, "-encoding", "UTF-8", "--release", "11", "-d", folder, *SOURCES, probe]
    subprocess.run(command, check=True)  # noqa: S603

    def ask(*arguments):
        run = subprocess.run(  # noqa: S603
            [JAVA, "-cp", folder, "com.agnobet.tablet.Probe", *map(str, arguments)],
            capture_output=True, encoding="utf-8", check=True, timeout=60,
        )  # fmt: skip
        return run.stdout.splitlines()

    return ask


def cookie_of(answer):
    return answer[2].split(";")[0]


def test_it_reads_the_code_the_pc_makes(app):
    examples = {
        tl.setup_code(address, number): f"{address} {number}"
        for address, number in (
            ("100.64.0.0", "00000000"),
            ("100.100.100.100", "12345678"),
            ("100.127.255.254", "99999999"),
        )
    }
    assert app("decode", *examples) == list(examples.values())
    good = tl.setup_code("100.100.100.100", "12345678")
    assert app("grouped", good + "x") == ["2384 9961 2345 6783"]
    assert app("decode", app("grouped", good)[0]) == ["100.100.100.100 12345678"]
    outside = "4194304" + "00000000"  # the first address after the Tailscale range
    slips = [
        good[:-1],
        good + "0",
        good[:5] + "0" + good[6:],
        "",
        outside + tl._check_digit(outside),
    ]
    assert app("decode", *slips) == ["wrong"] * len(slips)


def test_adding_then_opening_as_the_tablet_does(app, world):  # noqa: F811
    port_code = secret(world.link.add("u-1"))
    port = world.link.port
    wrong = f"{(int(port_code) + 1) % 10**8:08d}"
    assert app("pair", HERE, port, "-", wrong)[0] == "CODE_WRONG"
    answer = app("pair", HERE, port, "-", port_code)
    assert answer[0] == "READY"
    pin = answer[1]
    assert pin == world.link.fingerprint.replace(":", "").lower()
    assert app("look", HERE, port, pin, cookie_of(answer))[0] == "READY"
    assert app("look", HERE, port, pin, "-")[0] == "NOT_PAIRED"

    # Another certificate at the same address: refused before the cookie is sent.
    count = len(world.seen)
    assert app("look", HERE, port, "0" * 64, cookie_of(answer))[0] == "OTHER_COMPUTER"
    assert app("pair", HERE, port, "0" * 64, port_code)[0] == "OTHER_COMPUTER"
    assert len(world.seen) == count

    world.link.owners.clear()
    world.tailscale.mine = False
    assert app("look", HERE, port, pin, cookie_of(answer))[0] == "OTHER_ACCOUNT"


def test_it_waits_while_the_pc_is_off_or_starting_and_goes_on_by_itself(app, world):  # noqa: F811
    port_code = secret(world.link.add("u-1"))
    port = world.link.port
    _, pin, _ = answer = app("pair", HERE, port, "-", port_code)
    web, world.link.web_port = world.link.web_port, 9  # nothing answers there: still starting
    assert app("look", HERE, port, pin, cookie_of(answer))[0] == "WAIT"
    world.link.close()
    assert app("look", HERE, port, pin, cookie_of(answer))[0] == "WAIT"

    world.link = world.build()  # AgNobet was opened again
    world.link.port, world.link.web_port = port, web
    world.link.begin()
    for _ in range(20):
        if (reply := app("look", HERE, port, pin, cookie_of(answer))[0]) != "WAIT":
            break
    assert reply == "READY"
    world.link.remove()
    world.link.add("u-1")
    assert app("look", HERE, port, pin, cookie_of(answer))[0] == "NOT_PAIRED"


def test_it_speaks_the_language_of_the_tablet_without_codes(app):
    turkish, english, other = (
        dict(line.split("|", 1) for line in app("words", language))
        for language in ("tr", "en", "de")
    )
    assert turkish.keys() == english.keys()
    assert len(turkish) > 20
    assert other == english
    used = (CODE / "MainActivity.java").read_text(encoding="utf-8")
    for key in turkish:
        assert turkish[key].strip()
        assert english[key].strip()
        assert turkish[key] != english[key]
        assert "_" not in turkish[key] + english[key]
        assert "null" not in turkish[key] + english[key]
        assert f"words.{key}" in used


def test_the_screens_keep_what_a_break_must_not_take():
    """The screens need a device; this only holds on to the answers to what a review found."""
    code = (CODE / "MainActivity.java").read_text(encoding="utf-8")
    assert "onRenderProcessGone" in code  # else the application ends when Android frees memory
    assert "mine != pairing" in code  # adding goes on while Tailscale is in front
    assert "onSaveInstanceState" in code
    assert "cover();" in code
    manifest = (APP / "AndroidManifest.xml").read_text(encoding="utf-8")
    permissions = [line for line in manifest.splitlines() if "<uses-permission" in line]
    assert len(permissions) == 2  # the network, and whether a VPN is on: nothing more
    assert 'usesCleartextTraffic="false"' in manifest
    assert 'allowBackup="false"' in manifest
