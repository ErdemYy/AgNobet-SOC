"""Self-hosted OFL fonts ship only with their license texts, and the package step enforces it. Offline only."""

import hashlib
import json
import re
import shutil
from pathlib import Path

import pytest

from build import FONT_LICENSES, check_font_licenses

WEB = Path(__file__).resolve().parents[2] / "apps" / "web"
FONTS = WEB / "src" / "app" / "fonts"
PUBLIC = WEB / "public"
LICENSES = PUBLIC / "licenses" / "fonts"


def manifest():
    return json.loads((LICENSES / "fonts-manifest.json").read_text(encoding="utf-8"))


def test_every_bundled_font_is_listed_with_its_hash_and_an_ofl_license():
    entries = {e["file"]: e for e in manifest()}
    files = sorted(FONTS.glob("*.woff2"))
    assert files and sorted(entries) == [f.name for f in files]
    for f in files:
        entry = entries[f.name]
        assert entry["sha256"] == hashlib.sha256(f.read_bytes()).hexdigest()
        assert entry["license"] == "OFL-1.1"
        text = (WEB / entry["licenseFile"]).read_text(encoding="utf-8")
        assert text.startswith(entry["copyright"])        # the font's own copyright notice heads its license
        assert "SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007" in text


def test_css_references_only_the_listed_local_fonts_and_no_remote_font_host():
    css = (WEB / "src" / "app" / "fonts.css").read_text(encoding="utf-8")
    referenced = set(re.findall(r'url\("\./fonts/([^"]+)"\)', css))
    assert referenced == {e["file"] for e in manifest()}
    layout = (WEB / "src" / "app" / "layout.tsx").read_text(encoding="utf-8")
    assert "next/font/google" not in layout and "googleapis" not in css and "gstatic" not in css


def test_packaging_refuses_a_public_folder_without_font_licenses(tmp_path):
    staged = tmp_path / "public"
    shutil.copytree(PUBLIC / "licenses", staged / "licenses")
    check_font_licenses(staged)                                       # the real folder passes
    (staged / "licenses" / "fonts" / FONT_LICENSES[1]).unlink()
    with pytest.raises(ValueError, match="Outfit-OFL.txt"):
        check_font_licenses(staged)
    (staged / "licenses" / "fonts" / FONT_LICENSES[1]).write_text("All rights reserved", encoding="utf-8")
    with pytest.raises(ValueError, match="not OFL 1.1"):
        check_font_licenses(staged)
    shutil.rmtree(staged / "licenses")
    with pytest.raises(ValueError, match="manifest missing"):
        check_font_licenses(staged)
